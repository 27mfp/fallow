import * as THREE from 'three';
import { scene, cam } from './scene';
import { loadModels, instantiate, getModel, type Models } from './assets';
import { ACCESSORY_IDS, ITEM_IDS, ITEMS, type ItemId } from './items';
import { Pickups } from './pickups';
import { CONTAINER_KINDS, Containers, type ContainerKind } from './containers';
import { hasClearPath, type RectCollider } from './collision';
import { STATION_ACTIONS, Stations, type StationPoint, type StationProp } from './stations';
import { createPlayer, createMob, attachWeapon, replacePlayerModel, Gender, PlayerEntity, Mob, MobKind } from './entities';

export const WORLD_HALF = 32;
export const WORLD_LIMIT = WORLD_HALF - 1;
const RAIL_Z = 22;
export const RESPAWN = { x: -26, z: -4.65 };

// Materiais procedurais só para chão/estrada (os edifícios e props vêm do Blender).
const MAT = {
  grass: new THREE.MeshLambertMaterial({ color: 0x5d6b4a }),
  asphalt: new THREE.MeshLambertMaterial({ color: 0x3c3f43 }),
  roadLine: new THREE.MeshBasicMaterial({ color: 0xb8b09a }),
  dirt: new THREE.MeshLambertMaterial({ color: 0x6b5a3f }),
  rail: new THREE.MeshLambertMaterial({ color: 0x4a4d50 }),
  sleeper: new THREE.MeshLambertMaterial({ color: 0x3a3129 }),
};

function box(w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  scene.add(m);
  return m;
}

interface BuildingSpec {
  width: number;
  depth: number;
  thickness: number;
  gap: number;
  centerZ?: number;
  furniture?: readonly string[];
}

// Coberturas independentes do edifício: alpendre e passagem para o silo não
// podem alargar a pegada do telhado principal, tal como as palas do posto e
// da plataforma. Os restantes nós roof*/rooftop* pertencem ao grupo principal.
// A pala da estação abre também o edifício principal porque fica entre o
// jogador e a câmara; o posto e o alpendre mantêm-se independentes.
interface RoofGroupDef {
  prefix: string;
  opensBuilding?: boolean;
}
const EXTERNAL_ROOF_GROUPS: Partial<Record<keyof typeof BUILDING_SPECS, readonly RoofGroupDef[]>> = {
  house_a: [{ prefix: 'roof_house_a_porch' }],
  house_b: [{ prefix: 'roof_house_b_portico' }],
  farm_barn: [{ prefix: 'roof_silo_connector_roof' }],
  gas_station: [{ prefix: 'roof_gas_canopy' }],
  train_station: [{ prefix: 'roof_station_canopy', opensBuilding: true }],
};

const BUILDING_SPECS = {
  house_a: { width: 5.8, depth: 7.4, thickness: 0.24, gap: 0.85,
    furniture: ['interior_bed', 'interior_bench_seat', 'interior_pantry_frame', 'interior_partition', 'interior_table'] },
  house_b: { width: 7.8, depth: 8, thickness: 0.28, gap: 0.85,
    furniture: ['interior_bed', 'interior_bench_seat', 'interior_pantry_frame', 'interior_partition', 'interior_table'] },
  shop_small: { width: 10, depth: 8, thickness: 0.30, gap: 0.85,
    furniture: ['interior_counter_top', 'interior_shelf_a_frame', 'interior_shelf_b_frame', 'interior_goods_frame'] },
  hideout_shack: { width: 4, depth: 5, thickness: 0.20, gap: 0.85,
    furniture: ['interior_bench_seat', 'interior_supplies_frame'] },
  farm_barn: { width: 9.8, depth: 13.8, thickness: 0.28, gap: 3.3,
    furniture: ['interior_hay_bale_0', 'interior_hay_bale_1', 'interior_stall_rail_1'] },
  gas_station: { width: 6, depth: 5, thickness: 0.28, gap: 1.44, centerZ: 3,
    furniture: ['interior_kiosk_counter_top', 'interior_kiosk_shelf', 'interior_snacks_frame'] },
  train_station: { width: 12, depth: 4.8, thickness: 0.28, gap: 2.04, centerZ: 2,
    furniture: ['interior_station_counter_top', 'interior_station_in_bench', 'interior_bench_seat'] },
} satisfies Record<string, BuildingSpec>;

/** Parede a que o móvel se encosta, vista de quem entra pela porta (frente em -Z). */
type Wall = 'fundo' | 'esquerda' | 'direita';
const WALL_ROTATION: Record<Wall, number> = { fundo: 0, esquerda: -Math.PI / 2, direita: Math.PI / 2 };
/** Folga entre as costas do móvel e a parede. */
const WALL_GAP = 0.03;
/** Área livre atrás da porta, em metros. */
const DOOR_CLEARANCE = 1;

/**
 * Móveis com saque de cada edifício: modelo, parede e posição ao longo dela,
 * em coordenadas locais. O mobiliário embutido nos GLB já ocupa o centro.
 * Os móveis altos ficam, onde há espaço, nas paredes opostas à câmara.
 */
const INTERIORS: Record<keyof typeof BUILDING_SPECS, readonly (readonly [ContainerKind, Wall, number])[]> = {
  house_a: [
    ['fridge', 'direita', -3], ['stove', 'direita', -2.15],
    ['kitchen_counter', 'esquerda', -2.6], ['washing_machine', 'esquerda', -1.4], ['dresser_poor', 'direita', 1.1],
  ],
  house_b: [
    ['fridge', 'direita', -3.28], ['stove', 'direita', -2.45],
    ['kitchen_counter', 'esquerda', -2.9], ['tool_cabinet', 'esquerda', -1.55],
    ['washing_machine', 'fundo', -3.25], ['dresser_poor', 'fundo', 3.12],
  ],
  shop_small: [
    ['cash_register_counter', 'esquerda', -2.82], ['safe', 'esquerda', 0.5],
    ['store_fridge', 'direita', 0.5], ['store_fridge', 'direita', -2.85],
    ['store_shelf', 'fundo', 1.2], ['store_shelf', 'fundo', 3],
  ],
  gas_station: [['vending_machine', 'esquerda', 1.36], ['store_fridge', 'esquerda', 2.6], ['tool_cabinet', 'direita', 1.4]],
  hideout_shack: [['tool_cabinet', 'esquerda', -1.1], ['dresser_poor', 'direita', -1.5]],
  farm_barn: [['metal_shelf', 'direita', -1], ['tool_cabinet', 'direita', 0.6], ['gun_rack', 'fundo', 1.2]],
  train_station: [
    ['medical_cabinet', 'esquerda', 0.4], ['vending_machine', 'esquerda', 1.6],
    ['filing_cabinet', 'fundo', 0.3], ['metal_shelf', 'direita', 0.9],
  ],
};

interface RoofGroup {
  nodes: THREE.Object3D[];
  originalVisible: boolean[];
  footprint: RectCollider;
  top: number;
  label: string;
  external: boolean;
  opensBuilding: boolean;
  occluding: boolean;
  hidden: boolean;
}

interface Building extends RectCollider {
  roofs: RoofGroup[];
  furniture: THREE.Object3D[];
  walls: { material: THREE.Material; opacity: number; transparent: boolean; depthWrite: boolean }[];
  floor: number;
  wallTop: number;
  inside: boolean;
  occluding: boolean;
  opened: boolean;
}

export interface CutawayState {
  label: string;
  inside: boolean;
  occluding: boolean;
  roofs: { label: string; nodes: string[]; hidden: boolean }[];
  walls: { opacity: number; transparent: boolean; depthWrite: boolean }[];
  furniture: boolean[];
}

export interface Footprint {
  x: number;
  z: number;
  halfW: number;
  halfD: number;
  ry: number;
  label: string;
  kind: 'building' | 'vehicle' | 'prop';
}

export interface World {
  models: Models;
  player: PlayerEntity;
  mobs: Mob[];
  lamps: { x: number; z: number }[];
  setLamps: (intensity: number) => void;
  nearbyStations: (pos: { x: number; z: number }) => StationPoint[];
  surfaceAt: (x: number, z: number) => 'grass' | 'asphalt' | 'wood' | 'dirt';
  heightAt: (x: number, z: number) => number;
  pickups: Pickups;
  containers: Containers;
  equip: (model: string | null) => void;
  setPlayerGender: (gender: Gender) => void;
  colliders: RectCollider[];
  footprints: Footprint[];
  layoutIssues: string[];
  updateCutaway: (px: number, pz: number) => void;
  cutawayState: () => CutawayState[];
}

// Os modelos têm a frente virada para -Z em glTF.
function faceTo(x: number, z: number, tx: number, tz: number) {
  return Math.atan2(-(tx - x), -(tz - z));
}

const MODELS_USED = [
  // Edifícios
  'house_a', 'house_b', 'shop_small', 'gas_station', 'train_station', 'hideout_shack', 'farm_barn',
  // Veículos
  'car_sedan', 'car_pickup', 'car_van', 'car_wreck', 'train_wagon',
  // Props
  'dead_tree_a', 'dead_tree_b', 'lamp_post', 'fence_segment', 'barrel', 'crate', 'dumpster',
  'bench', 'generator', 'water_collector', 'gpu_rig', 'workbench', 'garden_plot', 'radio',
  'safe', 'chest', 'loot_bag', 'street_sign', 'campfire', 'bed', 'drug_lab',
  'vending_machine', 'fire_hydrant', 'road_barrier', 'cardboard_boxes',
  // Personagens
  'survivor_male', 'survivor_female', 'zombie_a', 'zombie_b', 'zombie_c', 'raider', 'trader',
  // Móveis com saque
  ...CONTAINER_KINDS,
];

export async function buildWorld(
  stations: Stations, savedPickups?: unknown, seedStations = true, seededAccessories?: unknown, savedContainers?: unknown,
): Promise<World> {
  const accessories: readonly ItemId[] = ACCESSORY_IDS;
  const required = ITEM_IDS.filter(id => !accessories.includes(id)).map(id => ITEMS[id].model);
  const models = await loadModels([...new Set([...MODELS_USED, ...required])]);
  await Promise.all(accessories.map(id => loadModels([ITEMS[id].model]).then(
    loaded => loaded.forEach((asset, name) => models.set(name, asset)),
    () => undefined, // O acessório ainda não tem modelo.
  )));
  const colliders: RectCollider[] = [];
  const footprints: Footprint[] = [];
  const containers = new Containers(colliders, savedContainers);
  const interiorIssues: string[] = [];

  // Chão 64×64
  box(64, 0.2, 64, MAT.grass, 0, -0.1, 0);

  // Estrada em cruz com linha central
  box(64, 0.22, 7, MAT.asphalt, 0, 0.02, 0);
  box(7, 0.22, 64, MAT.asphalt, 0, 0.021, 0);
  for (let i = -30; i <= 30; i += 4) {
    if (Math.abs(i) < 4) continue;
    box(2, 0.23, 0.35, MAT.roadLine, i, 0.03, 0);
    box(0.35, 0.23, 2, MAT.roadLine, 0, 0.03, i);
  }
  // Terreiro batido no cruzamento
  box(14, 0.21, 14, MAT.dirt, 0, 0.005, 0);

  // Linha férrea a norte (a cidade fica do outro lado da linha)
  for (let i = -31; i <= 31; i += 1.2) {
    box(0.25, 0.24, 2.6, MAT.sleeper, i, 0.025, RAIL_Z);
  }
  box(64, 0.26, 0.14, MAT.rail, 0, 0.04, RAIL_Z - 0.7);
  box(64, 0.26, 0.14, MAT.rail, 0, 0.04, RAIL_Z + 0.7);

  const buildings: Building[] = [];
  const platforms: (RectCollider & { floor: number })[] = [];
  const stationPoints: StationPoint[] = [];
  const lamps: World['lamps'] = [];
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

  function placeBuilding(name: keyof typeof BUILDING_SPECS, x: number, z: number, ry: number) {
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
    add(-offset, front, doorWall / 2, thickness / 2, 'frente-esq');
    add(offset, front, doorWall / 2, thickness / 2, 'frente-dir');
    add(0, centerZ + (depth - thickness) / 2, width / 2, thickness / 2, 'traseira');
    add(-(width - thickness) / 2, centerZ, thickness / 2, depth / 2, 'lado-esq');
    add((width - thickness) / 2, centerZ, thickness / 2, depth / 2, 'lado-dir');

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
        platforms.push({ ...fromBox(platform, x, z, ry, 'plataforma'), floor: platform.max.y });
      }
      for (const child of node.children) visit(child, isWall);
    }
    visit(group);

    // Cada grupo de cobertura recebe uma pegada orientada calculada a partir
    // dos nós roof*/rooftop* reais do GLB. O grupo principal cobre o edifício;
    // a pala do posto/plataforma é um grupo à parte e só se esconde por baixo.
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
      x, z, ry, 0, front + (thickness + DOOR_CLEARANCE) / 2, gap / 2, DOOR_CLEARANCE / 2, `${name}:entrada`,
    );
    INTERIORS[name].forEach(([kind, wall, along], index) => {
      const piece = instantiate(getModel(models, kind));
      const box = localBox(piece);
      const inset = thickness + WALL_GAP + box.max.z;
      const [lx, lz] = wall === 'fundo' ? [along, centerZ + depth / 2 - inset]
        : [(width / 2 - inset) * (wall === 'esquerda' ? -1 : 1), along];
      const id = `${name}:${kind}-${index}`;
      const spot = transformBounds(x, z, ry, lx, lz, 0, 0, id);
      piece.position.set(spot.x, floor, spot.z);
      piece.rotation.y = ry + WALL_ROTATION[wall];
      piece.visible = false; // Só se vê com o cutaway ativo.
      scene.add(piece);
      pieces.push(piece);
      const collider = fromBox(box, spot.x, spot.z, piece.rotation.y, id);
      for (const other of [...colliders.slice(firstCollider), doorway]) {
        if (rectsOverlap(collider, other)) interiorIssues.push(`${id} sobrepõe-se a ${other.label}`);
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

  // Edifícios à volta do cruzamento (64×64, estrada em cruz, linha a z=22)
  placeBuilding('house_a', -12, -11, Math.PI);
  placeBuilding('house_b', 14, -13, Math.PI);
  placeBuilding('shop_small', 26.5, -13, Math.PI / 2);
  placeBuilding('gas_station', -15, 12.35, 0);
  placeBuilding('hideout_shack', -26, -8, Math.PI);
  placeBuilding('farm_barn', -22.35, -22.6, Math.PI);
  placeBuilding('train_station', 13, 15.2, 0);

  // Veículos
  place('car_sedan', -10, 2.0, Math.PI / 2, { collider: 'full', kind: 'vehicle' });
  place('car_pickup', 10, -2.0, -Math.PI / 2, { collider: 'full', kind: 'vehicle' });
  place('car_van', -2.0, -14, Math.PI, { collider: 'full', kind: 'vehicle' });
  place('car_wreck', 1.2, 11, 0.3, { collider: 'full', kind: 'vehicle' });
  place('train_wagon', 12, RAIL_Z, Math.PI / 2, { collider: 'full', kind: 'vehicle' });

  // Postes de luz ao longo das estradas
  for (const [x, z] of [[-24, 4.3], [10, 4.3], [-10, -4.3], [10, -4.3], [4.3, -9], [-4.3, -9], [4.3, 7], [-4.3, 7], [-24.8, -14.85]]) {
    const post = place('lamp_post', x, z, faceTo(x, z, 0, 0), { collider: 'shrink' });
    const diffuser = post.getObjectByName('diffuser');
    if (diffuser instanceof THREE.Mesh && diffuser.material instanceof THREE.MeshStandardMaterial) {
      diffuser.material = diffuser.material.clone();
      diffuser.material.emissive.setHex(0xffbb72);
      lampMaterials.push(diffuser.material);
    }
    lamps.push({ x, z });
  }

  // Praça e rua
  place('street_sign', 4.9, 4.9, Math.PI / 4, { collider: 'shrink' });
  place('bench', -6.5, 4.9, faceTo(-6.5, 4.9, 0, 0), { collider: 'shrink' });
  place('dumpster', 24, 12, 0.2, { collider: 'full' });
  place('barrel', -22.8, 8, 0.4, { collider: 'shrink' });
  place('crate', -23.3, 9.6, 0.1, { collider: 'shrink' });
  place('crate', 23.6, 17.5, -0.3, { collider: 'shrink', scale: 0.8 });

  place('fire_hydrant', 6.1, 4.5, 0, { collider: 'shrink' });
  place('vending_machine', 20.8, -9.1, -Math.PI / 2);
  place('road_barrier', -1.4, 11.6, 0.3);
  place('cardboard_boxes', -16.25, -22, -0.25, { collider: 'shrink' });

  // Vedação a nascente
  for (let i = 0; i < 6; i++) place('fence_segment', 16 + i * 2, 29, Math.PI / 2, { collider: 'full' });

  // Quintal do hideout (a oeste, entre o celeiro e o abrigo)
  place('generator', -31, -12.3, 0.2, { collider: 'shrink' });
  place('water_collector', -28.8, -12.3, -0.1, { collider: 'shrink' });
  place('gpu_rig', -22.1, -13.45, Math.PI / 2, { collider: 'shrink' });
  place('workbench', -23.8, -12.3, Math.PI / 2, { collider: 'shrink' });
  place('garden_plot', -20.5, -12.3, 0, { collider: 'shrink' });
  place('radio', -18.5, -12.3, 0.4, { collider: false });
  place('safe', -17.4, -12.3, 0, { collider: 'shrink' });
  place('chest', -16.2, -12.3, 0, { collider: 'shrink' });

  place('campfire', -29.8, -10.3, 0.1, { collider: 'shrink' });
  place('bed', -30.2, -7.7, Math.PI / 2);
  place('drug_lab', -27.1, -14.15, 0);

  // Árvores mortas
  const trees: Array<[number, number]> = [
    [-14, -29], [-10, -29], [27, -28], [-29, 27], [28, 28], [8, -28],
    [-8, 29], [30, 5.5], [-30, 5.5], [-5, -29], [30, -5.5], [10, 29],
  ];
  trees.forEach(([x, z], i) =>
    place(i % 2 ? 'dead_tree_a' : 'dead_tree_b', x, z, (x * 1.7 + z * 0.9) % (Math.PI * 2), { collider: 'shrink' }),
  );

  // Personagens: jogador + mobs
  const player = createPlayer(getModel(models, 'survivor_male'));
  scene.add(player.group);

  const mobs: Mob[] = [];
  const spawnMob = (kind: MobKind, x: number, z: number, facing: number, seed: number) => {
    const mob = createMob(kind, getModel(models, kind), x, z, facing, seed);
    scene.add(mob.group);
    mobs.push(mob);
  };
  spawnMob('zombie_a', -7, -6, faceTo(-7, -6, 0, 0), 1);
  spawnMob('zombie_b', 7.5, -7, faceTo(7.5, -7, 0, 0), 2);
  spawnMob('zombie_c', -18, -13, faceTo(-18, -13, 0, 0), 3);
  spawnMob('zombie_a', 17, 6, faceTo(17, 6, 0, 0), 4);
  spawnMob('raider', 25.5, 15, faceTo(25.5, 15, 0, 0), 5);
  spawnMob('trader', 20, -13, faceTo(20, -13, 0, 0), 6);

  const layoutIssues = [...validateLayout(footprints), ...interiorIssues];
  function contains(bounds: RectCollider, x: number, z: number, margin = 0) {
    const dx = x - bounds.x, dz = z - bounds.z;
    const cos = Math.cos(bounds.ry), sin = Math.sin(bounds.ry);
    return Math.abs(dx * cos - dz * sin) <= bounds.halfW + margin &&
      Math.abs(dx * sin + dz * cos) <= bounds.halfD + margin;
  }

  /** Distância até à entrada do retângulo orientado ao longo de um raio horizontal. */
  function rayRectDistance(bounds: RectCollider, ox: number, oz: number, dx: number, dz: number) {
    const cos = Math.cos(bounds.ry), sin = Math.sin(bounds.ry);
    const px = (ox - bounds.x) * cos - (oz - bounds.z) * sin;
    const pz = (ox - bounds.x) * sin + (oz - bounds.z) * cos;
    const vx = dx * cos - dz * sin;
    const vz = dx * sin + dz * cos;
    let near = 0, far = Infinity;
    for (const [p, v, half] of [[px, vx, bounds.halfW], [pz, vz, bounds.halfD]] as const) {
      if (Math.abs(v) < 1e-6) {
        if (Math.abs(p) > half) return Infinity;
        continue;
      }
      const a = (-half - p) / v, b = (half - p) / v;
      near = Math.max(near, Math.min(a, b));
      far = Math.min(far, Math.max(a, b));
      if (near > far) return Infinity;
    }
    return near >= 0 ? near : Infinity;
  }
  const cameraDx = Math.sin(cam.yaw), cameraDz = Math.cos(cam.yaw);
  const cameraSlope = Math.tan(cam.pitch);
  function blocksView(bounds: RectCollider, top: number, px: number, pz: number, baseY: number) {
    const distance = rayRectDistance(bounds, px, pz, cameraDx, cameraDz);
    return distance > 0.05 && distance < Infinity && top > baseY + distance * cameraSlope;
  }
  const floors = [...buildings, ...platforms];
  function heightAt(x: number, z: number) {
    const floor = floors.find(bounds => contains(bounds, x, z))?.floor;
    if (floor) return floor;
    if (Math.abs(z - RAIL_Z) < 1.3) return 0.15;
    if (Math.abs(x) < 3.5 || Math.abs(z) < 3.5) return 0.131;
    if (Math.abs(x) < 7 && Math.abs(z) < 7) return 0.11;
    return 0;
  }
  // O centro de cada estação fica no seu próprio colisor.
  const approach = stationPoints.map(point => ({
    point, obstacles: colliders.filter(collider => collider.label !== point.kind),
  }));
  const pickups = new Pickups(models, colliders, WORLD_LIMIT, heightAt, savedPickups, seedStations, seededAccessories);

  return {
    models, player, mobs, pickups, containers, lamps, heightAt,
    setLamps: intensity => {
      for (const material of lampMaterials) material.emissiveIntensity = intensity;
    },
    nearbyStations: pos => approach
      .filter(({ point, obstacles }) => Math.hypot(pos.x - point.x, pos.z - point.z) < 2.8 && hasClearPath(pos, point, obstacles))
      .map(({ point }) => point)
      .sort((a, b) => Math.hypot(pos.x - a.x, pos.z - a.z) - Math.hypot(pos.x - b.x, pos.z - b.z)),
    surfaceAt(x, z) {
      if (buildings.some(b => contains(b, x, z))) return 'wood';
      if (Math.abs(x) < 3.5 || Math.abs(z) < 3.5) return 'asphalt';
      if (Math.abs(x) < 7 && Math.abs(z) < 7) return 'dirt';
      return 'grass';
    },
    equip: model => attachWeapon(player, model, model ? getModel(models, model) : null),
    setPlayerGender: gender => replacePlayerModel(player, getModel(models, `survivor_${gender}`)),
    colliders,
    footprints,
    layoutIssues,
    updateCutaway(px: number, pz: number) {
      for (const b of buildings) {
        const inside = contains(b, px, pz, 0.04);
        if (inside !== b.inside) {
          b.inside = inside;
          for (const piece of b.furniture) piece.visible = inside;
        }
        // Se o edifício fica entre o jogador e a câmara, a linha de visão sobe
        // com o pitch isométrico: só oculta enquanto a parede/cobertura a cruza.
        // Cada cobertura usa a sua própria pegada (beirais/palas incluídos).
        const eyeY = b.floor + 1;
        const wallBlocks = !inside && blocksView(b, b.wallTop, px, pz, eyeY);
        let anyRoofBlocks = false;
        for (const roof of b.roofs) {
          roof.occluding = !inside && blocksView(roof.footprint, roof.top, px, pz, eyeY);
          if (roof.occluding) anyRoofBlocks = true;
        }
        const occluding = wallBlocks || anyRoofBlocks;
        b.occluding = occluding;
        const opened = inside || occluding || b.roofs.some(roof =>
          roof.opensBuilding && contains(roof.footprint, px, pz, 0.02));
        if (opened !== b.opened) {
          b.opened = opened;
          for (const wall of b.walls) {
            wall.material.opacity = opened ? wall.opacity * 0.18 : wall.opacity;
            wall.material.transparent = opened || wall.transparent;
            wall.material.depthWrite = !opened && wall.depthWrite;
            wall.material.needsUpdate = true;
          }
        }
        for (const roof of b.roofs) {
          // Cada cobertura esconde-se pela sua própria pegada, inclusive beirais
          // e palas. Sob a pala da estação o telhado principal também abre; as
          // coberturas independentes ficam visíveis quando não estão por cima.
          const under = contains(roof.footprint, px, pz, 0.02);
          const hidden = under || (opened && !roof.external) || roof.occluding;
          if (hidden === roof.hidden) continue;
          roof.hidden = hidden;
          roof.nodes.forEach((node, index) => {
            node.visible = hidden ? false : roof.originalVisible[index];
          });
        }
      }
    },
    cutawayState: () => buildings.map(b => ({
      label: b.label,
      inside: b.inside,
      occluding: b.occluding,
      roofs: b.roofs.map(roof => ({
        label: roof.label, nodes: roof.nodes.map(node => node.name), hidden: roof.hidden,
      })),
      walls: b.walls.map(wall => ({
        opacity: wall.material.opacity, transparent: wall.material.transparent, depthWrite: wall.material.depthWrite,
      })),
      furniture: b.furniture.map(piece => piece.visible),
    })),
  };
}

// --- Verificação de layout: sobreposições e limites ---

interface Aabb {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

function toAabb(f: Footprint): Aabb {
  const cos = Math.cos(f.ry), sin = Math.sin(f.ry);
  let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
  for (const [lx, lz] of [[-f.halfW, -f.halfD], [f.halfW, -f.halfD], [-f.halfW, f.halfD], [f.halfW, f.halfD]]) {
    const x = f.x + lx * cos + lz * sin;
    const z = f.z - lx * sin + lz * cos;
    minX = Math.min(minX, x); maxX = Math.max(maxX, x);
    minZ = Math.min(minZ, z); maxZ = Math.max(maxZ, z);
  }
  return { minX, maxX, minZ, maxZ };
}

function overlaps(a: Aabb, b: Aabb, pad = 0.02) {
  return a.minX < b.maxX - pad && a.maxX > b.minX + pad && a.minZ < b.maxZ - pad && a.maxZ > b.minZ + pad;
}

// Eixos separadores dos dois retângulos orientados.
function rectsOverlap(a: RectCollider, b: RectCollider) {
  function reachesAxis(source: RectCollider, other: RectCollider, angle: number, half: number) {
    const dx = other.x - source.x, dz = other.z - source.z;
    const distance = Math.abs(dx * Math.cos(angle) - dz * Math.sin(angle));
    const localAngle = angle - other.ry;
    const reach = other.halfW * Math.abs(Math.cos(localAngle)) + other.halfD * Math.abs(Math.sin(localAngle));
    return distance < half + reach - 0.02;
  }
  return reachesAxis(a, b, a.ry, a.halfW) && reachesAxis(a, b, a.ry + Math.PI / 2, a.halfD) &&
    reachesAxis(b, a, b.ry, b.halfW) && reachesAxis(b, a, b.ry + Math.PI / 2, b.halfD);
}

const ROAD_STRIPS: Array<{ label: string; aabb: Aabb }> = [
  { label: 'estrada E-O', aabb: { minX: -32, maxX: 32, minZ: -3.5, maxZ: 3.5 } },
  { label: 'estrada N-S', aabb: { minX: -3.5, maxX: 3.5, minZ: -32, maxZ: 32 } },
  { label: 'linha férrea', aabb: { minX: -32, maxX: 32, minZ: 20.7, maxZ: 23.3 } },
];

function validateLayout(footprints: Footprint[]): string[] {
  const issues: string[] = [];
  const aabbs = footprints.map(f => ({ f, box: toAabb(f) }));

  for (const { f, box } of aabbs) {
    if (box.minX < -WORLD_HALF || box.maxX > WORLD_HALF || box.minZ < -WORLD_HALF || box.maxZ > WORLD_HALF) {
      issues.push(`${f.label} fora dos limites do mundo`);
    }
    if (f.kind === 'building') {
      for (const strip of ROAD_STRIPS) {
        if (overlaps(box, strip.aabb)) issues.push(`${f.label} sobrepõe-se à ${strip.label}`);
      }
    }
  }

  for (let i = 0; i < aabbs.length; i++) {
    for (let j = i + 1; j < aabbs.length; j++) {
      const a = aabbs[i], b = aabbs[j];
      if (overlaps(a.box, b.box) && rectsOverlap(a.f, b.f)) {
        issues.push(`${a.f.label} sobrepõe-se a ${b.f.label}`);
      }
    }
  }
  return issues;
}
