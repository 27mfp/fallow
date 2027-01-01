import * as THREE from 'three';
import { scene } from '../scene';
import { instantiate, getModel, type Models } from '../assets';
import { Containers, type ContainerKind } from '../containers';
import { STATION_ACTIONS, type Stations, type StationPoint, type StationProp } from '../stations';
import type { Stack } from '../inventory';
import type { KeyTier } from '../raid/loot';
import type { RectCollider } from '../collision';
import {
  BUILDING_SPECS, DOOR_CLEARANCE, EXTERNAL_ROOF_GROUPS, INTERIORS, WALL_GAP, WALL_ROTATION,
} from './data';
import { rectsOverlap } from './layout';
import type { Building, BuildingSpec, Footprint, LockedDoor, RoofGroup, RoofGroupDef } from './types';

export function createWorldBuilder(
  models: Models, stations: Stations, savedContainers?: unknown,
  opts: { zone?: 'hub' | 'raid' | 'legacy'; lootOverride?: (id: string, kind: ContainerKind, nth: number) => Stack[] } = {},
) {
  const colliders: RectCollider[] = [];
  const footprints: Footprint[] = [];
  const doors: LockedDoor[] = [];
  const containers = new Containers(
    colliders, savedContainers,
    opts.lootOverride ?? (opts.zone === 'hub' ? () => [] : undefined),
  );
  const interiorIssues: string[] = [];
  const buildings: Building[] = [];
  const platforms: (RectCollider & { floor: number })[] = [];
  const stationPoints: StationPoint[] = [];
  const lamps: { x: number; z: number }[] = [];
  const lampMaterials: THREE.MeshStandardMaterial[] = [];

  function localBox(group: THREE.Object3D, skipRoof = false) {
    const bounds = new THREE.Box3();
    group.updateMatrixWorld(true);
    function include(node: THREE.Object3D) {
      if (skipRoof && node.name.startsWith('roof')) return;
      if (node instanceof THREE.Mesh) {
        node.geometry.computeBoundingBox();
        bounds.union(node.geometry.boundingBox!.clone().applyMatrix4(node.matrixWorld));
      }
      for (const child of node.children) include(child);
    }
    include(group);
    return bounds;
  }

  function transformBounds(
    x: number, z: number, ry: number, lx: number, lz: number, halfW: number, halfD: number, label: string,
  ): RectCollider {
    return {
      x: x + lx * Math.cos(ry) + lz * Math.sin(ry),
      z: z - lx * Math.sin(ry) + lz * Math.cos(ry),
      halfW, halfD, ry, label,
    };
  }

  function fromBox(bounds: THREE.Box3, x: number, z: number, ry: number, label: string, scale = 1) {
    const center = bounds.getCenter(new THREE.Vector3()).multiplyScalar(scale);
    const size = bounds.getSize(new THREE.Vector3()).multiplyScalar(scale / 2);
    return transformBounds(x, z, ry, center.x, center.z, size.x, size.z, label);
  }

  function placeBuilding(name: keyof typeof BUILDING_SPECS, x: number, z: number, ry: number, options: { interior?: boolean } = {}) {
    const group = instantiate(getModel(models, name));
    const bounds = localBox(group, true);
    const spec: BuildingSpec = BUILDING_SPECS[name];
    const { width, depth, thickness, gap, centerZ = 0, furniture = [] } = spec;
    const firstCollider = colliders.length;
    const add = (lx: number, lz: number, halfW: number, halfD: number, label: string) => {
      colliders.push(transformBounds(x, z, ry, lx, lz, halfW, halfD, `${name}:${label}`));
    };
    const addNode = (node: THREE.Object3D, circle = false) => {
      const collider = fromBox(localBox(node), x, z, ry, `${name}:${node.name}`);
      if (circle) collider.radius = Math.max(collider.halfW, collider.halfD);
      colliders.push(collider);
    };

    const front = centerZ - (depth - thickness) / 2;
    const doorWall = (width - gap) / 2;
    const offset = (gap + doorWall) / 2;
    add(-offset, front, doorWall / 2, thickness / 2, 'front-left');
    add(offset, front, doorWall / 2, thickness / 2, 'front-right');
    add(0, centerZ + (depth - thickness) / 2, width / 2, thickness / 2, 'back');
    add(-(width - thickness) / 2, centerZ, thickness / 2, depth / 2, 'left-side');
    add((width - thickness) / 2, centerZ, thickness / 2, depth / 2, 'right-side');

    const roofNodes: THREE.Object3D[] = [];
    const cloned = new Map<THREE.Material, Building['walls'][number]>();
    function visit(node: THREE.Object3D, exterior = false) {
      if (node.name.startsWith('roof')) roofNodes.push(node);
      const isWall = exterior || node.name.startsWith('wall_ext_');
      if (isWall && node instanceof THREE.Mesh) {
        const prepare = (original: THREE.Material) => {
          if (!cloned.has(original)) {
            const material = original.clone();
            const { opacity, transparent, depthWrite } = material;
            cloned.set(original, { material, opacity, transparent, depthWrite });
          }
          return cloned.get(original)!.material;
        };
        node.material = Array.isArray(node.material) ? node.material.map(prepare) : prepare(node.material);
      }
      if (furniture.includes(node.name)) addNode(node);
      if (name === 'farm_barn' && node.name === 'silo_base') addNode(node, true);
      if (name === 'farm_barn' && node.name === 'silo_connector') addNode(node);
      if (name === 'gas_station' && /^(island_curb|pillar_base|bollard_p)_/.test(node.name)) addNode(node);
      if (name === 'train_station' && node.name === 'platform') {
        const platform = localBox(node);
        platforms.push({ ...fromBox(platform, x, z, ry, 'platform'), floor: platform.max.y });
      }
      for (const child of node.children) visit(child, isWall);
    }
    visit(group);

    // Each roof group gets an oriented footprint calculated from
    // the real roof*/rooftop* nodes in the GLB. The main group covers the building;
    // the station/platform canopy is a separate group and only hides from underneath.
    const externalGroups = EXTERNAL_ROOF_GROUPS[name] ?? [];
    const grouped = new Map<string, { nodes: THREE.Object3D[]; def?: RoofGroupDef }>();
    for (const node of roofNodes) {
      const def = externalGroups.find(group => node.name.startsWith(group.prefix));
      const key = def ? `exterior:${def.prefix}` : 'edificio';
      const entry = grouped.get(key);
      if (entry) entry.nodes.push(node);
      else grouped.set(key, { nodes: [node], def });
    }
    const roofs: RoofGroup[] = [...grouped.values()].map(({ nodes, def }) => {
      const box = new THREE.Box3();
      for (const node of nodes) box.union(localBox(node));
      const center = box.getCenter(new THREE.Vector3());
      const size = box.getSize(new THREE.Vector3());
      const names = nodes.map(node => node.name).sort();
      return {
        nodes,
        originalVisible: nodes.map(node => node.visible),
        footprint: transformBounds(x, z, ry, center.x, center.z, size.x / 2, size.z / 2, `${name}:${names[0]}`),
        top: box.max.y,
        label: names[0],
        external: !!def,
        opensBuilding: def?.opensBuilding === true,
        occluding: false,
        hidden: false,
      };
    });

    const floorNode = group.children.find(node => node.name.startsWith('floor_'));
    const floor = floorNode ? localBox(floorNode).max.y : 0;
    const pieces: THREE.Object3D[] = [];
    const doorway = transformBounds(
      x, z, ry, 0, front + (thickness + DOOR_CLEARANCE) / 2, gap / 2, DOOR_CLEARANCE / 2, `${name}:entrance`,
    );
    if (options.interior !== false) INTERIORS[name].forEach(([kind, wall, along], index) => {
      const piece = instantiate(getModel(models, kind));
      const box = localBox(piece);
      const inset = thickness + WALL_GAP + box.max.z;
      const [lx, lz] = wall === 'fundo' ? [along, centerZ + depth / 2 - inset]
        : [(width / 2 - inset) * (wall === 'esquerda' ? -1 : 1), along];
      const id = `${name}:${kind}-${index}`;
      const spot = transformBounds(x, z, ry, lx, lz, 0, 0, id);
      piece.position.set(spot.x, floor, spot.z);
      piece.rotation.y = ry + WALL_ROTATION[wall];
      piece.visible = false; // Only visible with the cutaway active.
      scene.add(piece);
      pieces.push(piece);
      const collider = fromBox(box, spot.x, spot.z, piece.rotation.y, id);
      for (const other of [...colliders.slice(firstCollider), doorway]) {
        if (rectsOverlap(collider, other)) interiorIssues.push(`${id} overlaps ${other.label}`);
      }
      colliders.push(collider);
      containers.add(id, kind, piece, -box.min.z);
    });
    buildings.push({
      ...transformBounds(x, z, ry, 0, centerZ, width / 2, depth / 2, name),
      roofs, furniture: pieces, walls: [...cloned.values()], floor, wallTop: bounds.max.y,
      inside: false, occluding: false, opened: false,
    });
    footprints.push({ ...fromBox(bounds, x, z, ry, name), kind: 'building' });
    group.position.set(x, 0, z);
    group.rotation.y = ry;
    scene.add(group);
    const building = buildings[buildings.length - 1];
    const localToWorld = (lx: number, lz: number) => {
      const cos = Math.cos(ry), sin = Math.sin(ry);
      return { x: x + lx * cos + lz * sin, z: z - lx * sin + lz * cos };
    };
    const roomMaterial = new THREE.MeshLambertMaterial({ color: 0x4d473c });
    const addWall = (lx: number, lz: number, halfW: number, halfD: number, label: string) => {
      const spot = localToWorld(lx, lz);
      const wall = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2, 2.5, halfD * 2), roomMaterial);
      wall.position.set(spot.x, floor + 1.25, spot.z);
      wall.rotation.y = ry;
      wall.visible = false;
      scene.add(wall);
      building.furniture.push(wall);
      colliders.push(transformBounds(x, z, ry, lx, lz, halfW, halfD, `${name}:${label}`));
    };
    const addDoor = (lx: number, lz: number, halfW: number, halfD: number, tier: KeyTier, label: string, id?: string) => {
      const spot = localToWorld(lx, lz);
      const color = tier === 'green' ? 0x5f8f4e : tier === 'purple' ? 0x7a5aa6 : 0xd4a24c;
      const mesh = new THREE.Mesh(
        new THREE.BoxGeometry(halfW * 2, 2.35, halfD * 2),
        new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.25, roughness: 0.7 }),
      );
      mesh.position.set(spot.x, floor + 1.175, spot.z);
      mesh.rotation.y = ry;
      mesh.visible = false;
      scene.add(mesh);
      building.furniture.push(mesh);
      const doorId = id ?? `${name}:${label}`;
      const collider = transformBounds(x, z, ry, lx, lz, halfW, halfD, `${name}:${doorId}`);
      colliders.push(collider);
      const door: LockedDoor = {
        id: doorId, label, tier, locked: true, x: spot.x, z: spot.z, ry, mesh, collider, building,
      };
      doors.push(door);
      return door;
    };
    const addContainer = (
      kind: ContainerKind, lx: number, lz: number, localRy: number,
      containerOpts: { id?: string; lock?: KeyTier; loot?: Stack[] } = {},
    ) => {
      const piece = instantiate(getModel(models, kind));
      const box = localBox(piece);
      const spot = localToWorld(lx, lz);
      const id = containerOpts.id ?? `${name}:${kind}-${building.furniture.length}`;
      piece.position.set(spot.x, floor, spot.z);
      piece.rotation.y = ry + localRy;
      piece.visible = false;
      scene.add(piece);
      building.furniture.push(piece);
      colliders.push(fromBox(box, spot.x, spot.z, piece.rotation.y, id));
      containers.add(id, kind, piece, -box.min.z, { lock: containerOpts.lock, loot: containerOpts.loot });
      return id;
    };
    return { building, floor, width, depth, thickness, centerZ, front, localToWorld, addWall, addDoor, addContainer };
  }

  function place(
    name: string,
    x: number,
    z: number,
    ry = 0,
    opts: { collider?: 'full' | 'shrink' | false; kind?: Footprint['kind']; scale?: number } = {},
  ) {
    const g = instantiate(getModel(models, name));
    const scale = opts.scale ?? 1;
    const bounds = fromBox(localBox(g), x, z, ry, name, scale);
    const kind = opts.kind ?? 'prop';
    if (opts.collider !== false) {
      const k = opts.collider === 'shrink' ? 0.8 : 1;
      const plinth = name === 'lamp_post' ? g.getObjectByName('plinth') : undefined;
      const base = plinth ? fromBox(localBox(plinth), x, z, ry, name, scale) : bounds;
      colliders.push({ ...base, halfW: base.halfW * k, halfD: base.halfD * k });
    }
    footprints.push({ ...bounds, kind });
    g.position.set(x, 0, z);
    g.rotation.y = ry;
    g.scale.setScalar(scale);
    scene.add(g);
    if (Object.hasOwn(STATION_ACTIONS, name)) {
      const station = name as StationProp;
      stations.bind(station, g);
      stationPoints.push({ kind: station, x, z });
    }
    return g;
  }

  function addStationPoint(kind: StationProp, x: number, z: number) {
    stationPoints.push({ kind, x, z });
  }

  return {
    models, colliders, footprints, containers, interiorIssues, buildings, platforms, stationPoints, lamps, lampMaterials,
    doors, placeBuilding, place, addStationPoint,
  };
}

export type WorldBuilder = ReturnType<typeof createWorldBuilder>;
