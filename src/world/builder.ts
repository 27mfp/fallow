import * as THREE from 'three';
import { scene, render } from '../scene';
import { instantiate, getModel, type ModelAsset, type Models } from '../assets';
import { Containers, type ContainerKind } from '../containers';
import { STATION_ACTIONS, STATION_MODEL_PARTS, type Stations, type StationPoint, type StationProp } from '../stations';
import type { Stack } from '../inventory';
import type { KeyTier } from '../raid/loot';
import type { RectCollider } from '../collision';
import {
  BUILDING_SPECS, DOOR_CLEARANCE, EXTERNAL_ROOF_GROUPS, INTERIORS, WALL_GAP, WALL_ROTATION,
} from './data';
import { rectsOverlap } from './layout';
import { mergeStaticGroup, mergeStaticMeshes } from './merge';
import type { Building, BuildingSpec, Footprint, LockedDoor, RoofGroup, RoofGroupDef } from './types';

const INTERIOR_WALL = new THREE.MeshLambertMaterial({ color: 0x675e50 });
const INTERIOR_SKIRTING = new THREE.MeshLambertMaterial({ color: 0x3b3026 });
const INTERIOR_TRIM = new THREE.MeshLambertMaterial({ color: 0x4c4135 });

const containerPulses = new WeakMap<Containers, Map<string, () => void>>();

// Nodes looked up by paintBoard/tintPart or by placeLamps/Stations must stay separate.
const KEEP_BUILDING_PARTS = new Set([
  'roof_shop_small_sign_board', 'roof_shop_small_sign_band',
  'wall_ext_awning_body', 'wall_ext_awning_valance', 'wall_ext_door_leaf',
]);
const KEEP_PROP_PARTS = new Set(['diffuser', 'plinth']);
function keepPropPart(mesh: THREE.Mesh) {
  return KEEP_PROP_PARTS.has(mesh.name) || STATION_MODEL_PARTS.has(mesh.name);
}

function prefersReducedMotion() {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** Plays the unlock pulse for a container if it has one (the locked safes). */
export function pulseContainer(containers: Containers, id: string) {
  containerPulses.get(containers)?.get(id)?.();
}

function signTexture(text: string, accent: number, board = false) {
  const canvas = document.createElement('canvas');
  canvas.width = board ? 1024 : 768;
  canvas.height = board ? 144 : 104;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('2D canvas is not available for the sign');
  const accentCss = `#${accent.toString(16).padStart(6, '0')}`;
  const width = canvas.width;
  const height = canvas.height;
  if (board) {
    ctx.fillStyle = '#d9d1bc';
    ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = accentCss;
    ctx.fillRect(0, height - 26, width, 26);
    ctx.fillRect(0, 0, 20, height);
    ctx.strokeStyle = '#2b2721';
    ctx.lineWidth = 8;
    ctx.strokeRect(4, 4, width - 8, height - 8);
    ctx.fillStyle = '#2b2721';
  } else {
    ctx.fillStyle = '#25211c';
    ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = accentCss;
    ctx.fillRect(0, 0, width, 12);
    ctx.fillRect(0, height - 12, width, 12);
    ctx.fillRect(0, 0, 12, height);
    ctx.fillRect(width - 12, 0, 12, height);
    ctx.fillStyle = '#f3ead4';
  }
  const baseSize = board ? 84 : 72;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `bold ${baseSize}px Arial, sans-serif`;
  const measured = ctx.measureText(text).width;
  const maxWidth = width - 110;
  if (measured > maxWidth) ctx.font = `bold ${Math.floor(baseSize * maxWidth / measured)}px Arial, sans-serif`;
  ctx.fillText(text, width / 2, board ? height * 0.43 : height / 2 + 1);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.magFilter = THREE.LinearFilter;
  texture.minFilter = THREE.LinearFilter;
  return texture;
}

/** Dark frosted door face with soft smudges in the rarity colour. */
function blurredDoorTexture(color: number) {
  const canvas = document.createElement('canvas');
  canvas.width = 64;
  canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('2D canvas is not available for the locked door');
  const r = (color >> 16) & 255, g = (color >> 8) & 255, b = color & 255;
  ctx.fillStyle = '#16131c';
  ctx.fillRect(0, 0, 64, 128);
  const blobs: readonly (readonly [number, number, number, number, number])[] = [
    [32, 30, 42, 30, 0.72], [20, 68, 32, 34, 0.52], [46, 92, 38, 30, 0.46], [32, 114, 34, 22, 0.38],
  ];
  for (const [cx, cy, rx, ry, alpha] of blobs) {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(1, ry / rx);
    const gradient = ctx.createRadialGradient(0, 0, 0, 0, 0, rx);
    gradient.addColorStop(0, `rgba(${r}, ${g}, ${b}, ${alpha})`);
    gradient.addColorStop(0.55, `rgba(${r}, ${g}, ${b}, ${alpha * 0.45})`);
    gradient.addColorStop(1, `rgba(${r}, ${g}, ${b}, 0)`);
    ctx.fillStyle = gradient;
    ctx.fillRect(-rx, -rx, rx * 2, rx * 2);
    ctx.restore();
  }
  // Chunky speckles and seams keep the frosted panel in the pixel style.
  let seed = (color ^ 0x9e3779b9) >>> 0;
  const next = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < 46; i++) {
    const x = Math.floor(next() * 16) * 4;
    const y = Math.floor(next() * 32) * 4;
    ctx.fillStyle = next() > 0.5 ? `rgba(${r}, ${g}, ${b}, 0.22)` : 'rgba(8, 6, 12, 0.34)';
    ctx.fillRect(x, y, 4, 4);
  }
  ctx.fillStyle = 'rgba(8, 6, 12, 0.45)';
  ctx.fillRect(21, 0, 2, 128);
  ctx.fillRect(42, 0, 2, 128);
  const vignette = ctx.createLinearGradient(0, 0, 0, 128);
  vignette.addColorStop(0, 'rgba(6, 5, 10, 0.55)');
  vignette.addColorStop(0.2, 'rgba(6, 5, 10, 0)');
  vignette.addColorStop(0.8, 'rgba(6, 5, 10, 0)');
  vignette.addColorStop(1, 'rgba(6, 5, 10, 0.6)');
  ctx.fillStyle = vignette;
  ctx.fillRect(0, 0, 64, 128);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.magFilter = THREE.NearestFilter;
  texture.minFilter = THREE.NearestFilter;
  return texture;
}

/** Low-poly padlock placed on both faces of a locked door. */
function padlock(color: number, accent: number) {
  const group = new THREE.Group();
  const bodyMat = new THREE.MeshStandardMaterial({
    color, emissive: accent, emissiveIntensity: 0.28, roughness: 0.55, metalness: 0.35,
  });
  const darkMat = new THREE.MeshStandardMaterial({ color: 0x120f17, roughness: 0.8 });
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.17, 0.04), bodyMat);
  group.add(body);
  const postGeo = new THREE.BoxGeometry(0.04, 0.12, 0.04);
  for (const side of [-1, 1]) {
    const post = new THREE.Mesh(postGeo, bodyMat);
    post.position.set(side * 0.07, 0.13, 0);
    group.add(post);
  }
  const top = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.04, 0.04), bodyMat);
  top.position.set(0, 0.19, 0);
  group.add(top);
  const keyhole = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.075, 0.05), darkMat);
  keyhole.position.set(0, -0.005, 0);
  group.add(keyhole);
  return group;
}

/** The HUD renders prompt icons through the model thumbnail pipeline, so "lock" needs a small mesh. */
function ensureLockIcon(models: Models) {
  if (models.has('lock')) return;
  const group = new THREE.Group();
  const metal = new THREE.MeshStandardMaterial({ color: 0xc8d0d2, roughness: 0.4, metalness: 0.55 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x24272b, roughness: 0.8 });
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.5, 0.28), metal);
  body.position.y = 0.25;
  group.add(body);
  const postGeo = new THREE.BoxGeometry(0.12, 0.34, 0.22);
  for (const side of [-1, 1]) {
    const post = new THREE.Mesh(postGeo, metal);
    post.position.set(side * 0.19, 0.66, 0);
    group.add(post);
  }
  const top = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.12, 0.22), metal);
  top.position.set(0, 0.83, 0);
  group.add(top);
  const keyhole = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.18, 0.3), dark);
  keyhole.position.y = 0.26;
  group.add(keyhole);
  const asset: ModelAsset = { scene: group, animations: [] };
  models.set('lock', asset);
}

export function createWorldBuilder(
  models: Models, stations: Stations, savedContainers?: unknown,
  opts: { zone?: 'hub' | 'raid' | 'legacy'; lootOverride?: (id: string, kind: ContainerKind, nth: number) => Stack[] } = {},
) {
  ensureLockIcon(models);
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
      const nonMesh = nodes.filter(node => !(node instanceof THREE.Mesh));
      const keep = nodes.filter(node => node instanceof THREE.Mesh && KEEP_BUILDING_PARTS.has(node.name));
      const mergeable = nodes.filter(node => node instanceof THREE.Mesh && !KEEP_BUILDING_PARTS.has(node.name)) as THREE.Mesh[];
      const merged = mergeStaticMeshes(group, mergeable, names[0]);
      const active = [...nonMesh, ...keep, ...merged.filter(node => !keep.includes(node) && !nonMesh.includes(node))];
      return {
        nodes: active,
        originalVisible: active.map(node => node.visible),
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

    // Merge the remaining building meshes by material: exterior walls (cloned materials)
    // and the static rest. Roof nodes are already grouped and merged above.
    const wallMeshes: THREE.Mesh[] = [];
    const staticMeshes: THREE.Mesh[] = [];
    for (const node of [...group.children]) {
      if (!(node instanceof THREE.Mesh) || node.name.startsWith('roof') || KEEP_BUILDING_PARTS.has(node.name)) continue;
      if (node.name.startsWith('wall_ext_')) wallMeshes.push(node);
      else staticMeshes.push(node);
    }
    mergeStaticMeshes(group, wallMeshes, `${name}:walls`);
    mergeStaticMeshes(group, staticMeshes, `${name}:static`);
    const pieces: THREE.Object3D[] = [];
    const doorway = transformBounds(
      x, z, ry, 0, front + (thickness + DOOR_CLEARANCE) / 2, gap / 2, DOOR_CLEARANCE / 2, `${name}:entrance`,
    );
    if (options.interior !== false) INTERIORS[name].forEach(([kind, wall, along], index) => {
      const piece = instantiate(getModel(models, kind));
      const box = localBox(piece);
      mergeStaticGroup(piece, keepPropPart);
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
      roofs, furniture: pieces, gates: [], walls: [...cloned.values()], floor, wallTop: bounds.max.y,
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
    const addWall = (lx: number, lz: number, halfW: number, halfD: number, label: string) => {
      const spot = localToWorld(lx, lz);
      const assembly = new THREE.Group();
      assembly.name = label;
      assembly.position.set(spot.x, floor, spot.z);
      assembly.rotation.y = ry;
      const wall = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2, 2.5, halfD * 2), INTERIOR_WALL);
      wall.position.y = 1.25;
      assembly.add(wall);
      const skirting = new THREE.Mesh(
        new THREE.BoxGeometry(halfW * 2 + 0.04, 0.18, halfD * 2 + 0.04), INTERIOR_SKIRTING,
      );
      skirting.position.y = 0.09;
      assembly.add(skirting);
      const trim = new THREE.Mesh(
        new THREE.BoxGeometry(halfW * 2 + 0.04, 0.12, halfD * 2 + 0.04), INTERIOR_TRIM,
      );
      trim.position.y = 2.44;
      assembly.add(trim);
      assembly.visible = false;
      scene.add(assembly);
      building.furniture.push(assembly);
      colliders.push(transformBounds(x, z, ry, lx, lz, halfW, halfD, `${name}:${label}`));
      return assembly;
    };
    const gate = (node: THREE.Object3D, ...requires: LockedDoor[]) => {
      if (requires.length) building.gates.push({ node, requires });
    };
    const addDoor = (lx: number, lz: number, halfW: number, halfD: number, tier: KeyTier, label: string, id?: string) => {
      const spot = localToWorld(lx, lz);
      const doorId = id ?? `${name}:${label}`;
      const color = tier === 'green' ? 0x5f8f4e : tier === 'purple' ? 0x7a5aa6 : 0xd4a24c;
      const pivot = new THREE.Group();
      pivot.name = doorId;
      pivot.position.set(spot.x, floor, spot.z);
      pivot.rotation.y = ry;
      pivot.visible = false;
      scene.add(pivot);
      building.furniture.push(pivot);

      // Wooden frame around the opening; it stays in place after the door opens.
      const frameMat = new THREE.MeshStandardMaterial({ color: 0x3a3026, roughness: 0.85 });
      const frameDepth = halfD * 2 + 0.04;
      const jambGeo = new THREE.BoxGeometry(0.1, 2.5, frameDepth);
      for (const side of [-1, 1]) {
        const jamb = new THREE.Mesh(jambGeo, frameMat);
        jamb.position.set(side * (halfW + 0.05), 1.25, 0);
        pivot.add(jamb);
      }
      const lintel = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2 + 0.2, 0.12, frameDepth), frameMat);
      lintel.position.set(0, 2.44, 0);
      pivot.add(lintel);
      const accent = new THREE.MeshStandardMaterial({
        color, emissive: color, emissiveIntensity: 0.55, roughness: 0.6,
      });
      const accentStrip = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2 + 0.04, 0.04, frameDepth + 0.02), accent);
      accentStrip.position.set(0, 2.36, 0);
      pivot.add(accentStrip);
      const threshold = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2, 0.03, frameDepth + 0.06), INTERIOR_SKIRTING);
      threshold.position.set(0, 0.015, 0);
      pivot.add(threshold);

      // Hinged leaf: swings into the room when unlocked.
      const hinge = new THREE.Group();
      hinge.position.x = -halfW;
      pivot.add(hinge);
      const leafMat = new THREE.MeshStandardMaterial({
        color, emissive: color, emissiveIntensity: 0.32, roughness: 0.65,
      });
      const panelMat = new THREE.MeshStandardMaterial({
        color, emissive: color, emissiveIntensity: 0.16, roughness: 0.78,
      });
      const handleMat = new THREE.MeshStandardMaterial({ color: 0xd8c18a, roughness: 0.35, metalness: 0.7 });
      const leaf = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2 - 0.02, 2.32, 0.09), leafMat);
      leaf.position.set(halfW, 1.18, 0);
      hinge.add(leaf);
      const panels: THREE.Mesh[] = [];
      const handles: THREE.Mesh[] = [];
      for (const face of [-1, 1]) {
        for (const [py, ph] of [[0.72, 0.68], [1.64, 0.88]] as const) {
          const panel = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2 - 0.3, ph, 0.02), panelMat);
          panel.position.set(halfW, py, face * 0.055);
          panel.visible = false;
          hinge.add(panel);
          panels.push(panel);
        }
        const handle = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.16, 0.05), handleMat);
        handle.position.set(halfW * 2 - 0.17, 1.06, face * 0.07);
        handle.visible = false;
        hinge.add(handle);
        handles.push(handle);
      }

      // Locked veil: a dark frosted panel with blurred rarity smudges and a padlock.
      const veilGroup = new THREE.Group();
      veilGroup.position.set(halfW, 1.18, 0);
      const veilMat = new THREE.MeshStandardMaterial({
        map: blurredDoorTexture(color), emissive: color, emissiveIntensity: 0.2, roughness: 0.9, metalness: 0.05,
      });
      const veil = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2 - 0.01, 2.33, 0.11), veilMat);
      veilGroup.add(veil);
      const lockColor = new THREE.Color(color).lerp(new THREE.Color(0xf4efe2), 0.55).getHex();
      for (const face of [-1, 1]) {
        const lock = padlock(lockColor, color);
        lock.position.z = face * 0.07;
        if (face < 0) lock.rotation.y = Math.PI;
        veilGroup.add(lock);
      }
      hinge.add(veilGroup);

      const openAngle = Math.PI * 0.52;
      let opened = false;
      const open = (animated = true) => {
        if (opened) return;
        opened = true;
        veilGroup.visible = false;
        for (const panel of panels) panel.visible = true;
        for (const handle of handles) handle.visible = true;
        if (!animated || prefersReducedMotion()) {
          hinge.rotation.y = openAngle;
          return;
        }
        const start = performance.now();
        const duration = 360;
        const tick = (now: number) => {
          const t = Math.min(1, (now - start) / duration);
          const eased = 1 - Math.pow(1 - t, 3);
          hinge.rotation.y = eased * openAngle;
          render();
          if (t < 1) requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
      };

      const collider = transformBounds(x, z, ry, lx, lz, halfW, halfD, `${name}:${doorId}`);
      colliders.push(collider);
      const door: LockedDoor = {
        id: doorId, label, tier, locked: true, x: spot.x, z: spot.z, ry, mesh: pivot, collider, building, open,
      };
      doors.push(door);
      return door;
    };
    const addContainer = (
      kind: ContainerKind, lx: number, lz: number, localRy: number,
      containerOpts: { id?: string; lock?: KeyTier; loot?: Stack[]; requires?: LockedDoor[] } = {},
    ) => {
      const piece = instantiate(getModel(models, kind));
      const box = localBox(piece);
      mergeStaticGroup(piece);
      const spot = localToWorld(lx, lz);
      const id = containerOpts.id ?? `${name}:${kind}-${building.furniture.length}`;
      piece.name = id;
      piece.position.set(spot.x, floor, spot.z);
      piece.rotation.y = ry + localRy;
      piece.visible = false;
      scene.add(piece);
      building.furniture.push(piece);
      gate(piece, ...(containerOpts.requires ?? []));
      colliders.push(fromBox(box, spot.x, spot.z, piece.rotation.y, id));
      containers.add(id, kind, piece, -box.min.z, { lock: containerOpts.lock, loot: containerOpts.loot });
      if (containerOpts.requires?.length) {
        const entry = containers.get(id);
        if (entry) {
          Object.defineProperty(entry, 'hiddenWhen', {
            value: () => containerOpts.requires!.some(door => door.locked),
            configurable: true,
          });
        }
      }
      if (containerOpts.lock) {
        const ringMat = new THREE.MeshBasicMaterial({
          color: 0x9be37a, transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide,
        });
        const ring = new THREE.Mesh(new THREE.RingGeometry(0.34, 0.5, 24), ringMat);
        ring.position.set(0, (box.min.y + box.max.y) / 2, box.min.z - 0.04);
        ring.visible = false;
        piece.add(ring);
        const glow: { material: THREE.MeshStandardMaterial; base: number }[] = [];
        piece.traverse(node => {
          if (!(node instanceof THREE.Mesh) || node === ring) return;
          const tint = (mat: THREE.Material) => {
            if (!(mat instanceof THREE.MeshStandardMaterial)) return mat;
            const clone = mat.clone();
            glow.push({ material: clone, base: clone.emissiveIntensity });
            clone.emissive.setHex(0x8be06a);
            clone.emissiveIntensity = 0;
            return clone;
          };
          node.material = Array.isArray(node.material) ? node.material.map(tint) : tint(node.material);
        });
        let pulses = containerPulses.get(containers);
        if (!pulses) {
          pulses = new Map();
          containerPulses.set(containers, pulses);
        }
        let pulsing = false;
        pulses.set(id, () => {
          if (pulsing) return;
          pulsing = true;
          const reduce = prefersReducedMotion();
          const duration = reduce ? 200 : 620;
          const start = performance.now();
          ring.visible = true;
          const tick = (now: number) => {
            const t = Math.min(1, (now - start) / duration);
            const fade = Math.sin(Math.PI * t);
            ringMat.opacity = fade * 0.85;
            ring.scale.setScalar(0.85 + t * 0.65);
            for (const entry of glow) entry.material.emissiveIntensity = entry.base + fade * 1.4;
            render();
            if (t < 1) {
              requestAnimationFrame(tick);
            } else {
              ring.visible = false;
              ringMat.opacity = 0;
              for (const entry of glow) entry.material.emissiveIntensity = entry.base;
              pulsing = false;
            }
          };
          requestAnimationFrame(tick);
        });
      }
      return id;
    };
    const addSign = (text: string, accent: number, y: number, z: number, width: number, height: number) => {
      const board = new THREE.Mesh(
        new THREE.BoxGeometry(width + 0.14, height + 0.12, 0.04),
        new THREE.MeshStandardMaterial({ color: 0x2c2620, roughness: 0.85 }),
      );
      board.position.set(0, y, z - 0.03);
      group.add(board);
      const face = new THREE.Mesh(
        new THREE.PlaneGeometry(width, height),
        new THREE.MeshBasicMaterial({ map: signTexture(text, accent) }),
      );
      face.position.set(0, y, z - 0.07);
      face.rotation.y = Math.PI;
      group.add(face);
    };
    const paintBoard = (nodeName: string, text: string, accent: number) => {
      const board = group.getObjectByName(nodeName);
      if (!board) return;
      // The board is a roof node, so its face hides together with the roof in the cutaway.
      const face = new THREE.Mesh(
        new THREE.PlaneGeometry(5.12, 0.68),
        new THREE.MeshBasicMaterial({ map: signTexture(text, accent, true) }),
      );
      face.position.set(0, 0, -0.175);
      face.rotation.y = Math.PI;
      board.add(face);
    };
    const tintPart = (nodeName: string, accent: number) => {
      group.traverse(node => {
        if (node.name !== nodeName || !(node instanceof THREE.Mesh)) return;
        const tint = (mat: THREE.Material) => {
          if (!(mat instanceof THREE.MeshStandardMaterial) && !(mat instanceof THREE.MeshLambertMaterial)) return mat;
          const clone = mat.clone();
          clone.color.setHex(accent);
          return clone;
        };
        node.material = Array.isArray(node.material) ? node.material.map(tint) : tint(node.material);
      });
    };
    return {
      building, floor, width, depth, thickness, centerZ, front, localToWorld,
      addWall, addDoor, addContainer, gate, addSign, paintBoard, tintPart, group,
    };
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
    mergeStaticGroup(g, keepPropPart);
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

  /** Checks a prop footprint against bounds and every placed footprint before committing it. */
  function canPlace(
    name: string, x: number, z: number, ry = 0,
    opts: { scale?: number; bounds?: number; margin?: number } = {},
  ) {
    const g = instantiate(getModel(models, name));
    const footprint = fromBox(localBox(g), x, z, ry, name, opts.scale ?? 1);
    const margin = opts.margin ?? 0.08;
    const candidate = {
      ...footprint,
      halfW: footprint.halfW + margin,
      halfD: footprint.halfD + margin,
    };
    const limit = opts.bounds ?? Infinity;
    if (Number.isFinite(limit)) {
      const cos = Math.cos(ry), sin = Math.sin(ry);
      for (const [lx, lz] of [[-footprint.halfW, -footprint.halfD], [footprint.halfW, -footprint.halfD],
        [-footprint.halfW, footprint.halfD], [footprint.halfW, footprint.halfD]] as const) {
        const wx = footprint.x + lx * cos + lz * sin;
        const wz = footprint.z - lx * sin + lz * cos;
        if (Math.abs(wx) > limit || Math.abs(wz) > limit) return false;
      }
    }
    return !footprints.some(other => rectsOverlap(candidate, other));
  }

  return {
    models, colliders, footprints, containers, interiorIssues, buildings, platforms, stationPoints, lamps, lampMaterials,
    doors, placeBuilding, place, addStationPoint, canPlace,
  };
}

export type WorldBuilder = ReturnType<typeof createWorldBuilder>;
