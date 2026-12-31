import * as THREE from 'three';
import { scene } from './scene';
import { loadModels, instantiate, getModel } from './assets';
import { ITEM_IDS, ITEMS } from './items';
import { Pickups } from './pickups';
import { RectCollider } from './collision';
import { createPlayer, createMob, attachWeapon, PlayerEntity, Mob, MobKind } from './entities';

export const WORLD_HALF = 32;
export const WORLD_LIMIT = WORLD_HALF - 1;
const RAIL_Z = 22;
export const RESPAWN = { x: -26, z: -7.5 };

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

interface Building {
  name: string;
  group: THREE.Group;
  roofs: THREE.Object3D[];
  halfW: number;
  halfD: number;
  x: number;
  z: number;
  ry: number;
  roofHidden: boolean;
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
  player: PlayerEntity;
  mobs: Mob[];
  pickups: Pickups;
  equip: (model: string | null) => void;
  colliders: RectCollider[];
  footprints: Footprint[];
  layoutIssues: string[];
  updateCutaway: (px: number, pz: number) => void;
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
  'safe', 'chest', 'loot_bag', 'street_sign',
  // Personagens
  'survivor', 'zombie_a', 'zombie_b', 'zombie_c', 'raider', 'trader',
];

export async function buildWorld(savedPickups?: unknown): Promise<World> {
  const models = await loadModels([...MODELS_USED, ...ITEM_IDS.map(id => ITEMS[id].model)]);
  const colliders: RectCollider[] = [];
  const footprints: Footprint[] = [];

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

  // Caixa local (sem transformações de posição/rotação) para obter a pegada.
  function localBox(group: THREE.Group, skipRoof: boolean) {
    const box3 = new THREE.Box3();
    group.position.set(0, 0, 0);
    group.rotation.set(0, 0, 0);
    group.scale.setScalar(1);
    group.updateMatrixWorld(true);
    group.traverse(o => {
      if (skipRoof && o.name.startsWith('roof')) return;
      if ((o as THREE.Mesh).isMesh) box3.expandByObject(o);
    });
    return box3;
  }

  function placeBuilding(name: string, x: number, z: number, ry: number) {
    const group = instantiate(getModel(models, name));
    const box3 = localBox(group, true);
    const size = box3.getSize(new THREE.Vector3());
    const roofs: THREE.Object3D[] = [];
    group.traverse(o => {
      if (o.name.startsWith('roof')) roofs.push(o);
    });
    group.position.set(x, 0, z);
    group.rotation.y = ry;
    scene.add(group);

    const b: Building = {
      name, group, roofs,
      halfW: size.x / 2, halfD: size.z / 2,
      x, z, ry, roofHidden: false,
    };
    buildings.push(b);
    footprints.push({ x, z, halfW: b.halfW, halfD: b.halfD, ry, label: name, kind: 'building' });
    addBuildingColliders(b);
  }

  // Paredes em 4 segmentos, com vão de porta no centro da frente (-Z local).
  function addBuildingColliders(b: Building) {
    const t = 0.22;
    const gap = 0.75;
    const cos = Math.cos(b.ry), sin = Math.sin(b.ry);
    const addLocal = (lx: number, lz: number, hw: number, hd: number, label: string) => {
      colliders.push({
        x: b.x + lx * cos + lz * sin,
        z: b.z - lx * sin + lz * cos,
        halfW: hw, halfD: hd, ry: b.ry, label,
      });
    };
    const sideW = b.halfW - gap;
    if (sideW > 0.1) {
      addLocal(-(gap + sideW / 2), -b.halfD + t, sideW / 2, t, `${b.name}:frente-esq`);
      addLocal(gap + sideW / 2, -b.halfD + t, sideW / 2, t, `${b.name}:frente-dir`);
    }
    addLocal(0, b.halfD - t, b.halfW, t, `${b.name}:traseira`);
    addLocal(-(b.halfW - t), 0, t, b.halfD, `${b.name}:lado-esq`);
    addLocal(b.halfW - t, 0, t, b.halfD, `${b.name}:lado-dir`);
  }

  function place(
    name: string,
    x: number,
    z: number,
    ry = 0,
    opts: { collider?: 'full' | 'shrink' | false; kind?: Footprint['kind']; scale?: number } = {},
  ) {
    const g = instantiate(getModel(models, name));
    const box3 = localBox(g, false);
    const size = box3.getSize(new THREE.Vector3());
    const scale = opts.scale ?? 1;
    g.position.set(x, 0, z);
    g.rotation.y = ry;
    g.scale.setScalar(scale);
    scene.add(g);

    const kind = opts.kind ?? 'prop';
    const halfW = (size.x / 2) * scale;
    const halfD = (size.z / 2) * scale;
    if (opts.collider !== false) {
      const k = opts.collider === 'shrink' ? 0.8 : 1;
      colliders.push({ x, z, halfW: halfW * k, halfD: halfD * k, ry, label: name });
    }
    footprints.push({ x, z, halfW, halfD, ry, label: name, kind });
    return g;
  }

  // Edifícios à volta do cruzamento (64×64, estrada em cruz, linha a z=22)
  placeBuilding('house_a', -12, -11, Math.PI);
  placeBuilding('house_b', 14, -13, Math.PI);
  placeBuilding('shop_small', 26.5, -13, Math.PI / 2);
  placeBuilding('gas_station', -15, 11.5, 0);
  placeBuilding('hideout_shack', -26, -8, Math.PI);
  placeBuilding('farm_barn', -23.5, -21, Math.PI);
  placeBuilding('train_station', 13, 15.2, 0);

  // Veículos
  place('car_sedan', -10, 2.0, Math.PI / 2, { collider: 'full', kind: 'vehicle' });
  place('car_pickup', 10, -2.0, -Math.PI / 2, { collider: 'full', kind: 'vehicle' });
  place('car_van', -2.0, -14, Math.PI, { collider: 'full', kind: 'vehicle' });
  place('car_wreck', 1.2, 11, 0.3, { collider: 'full', kind: 'vehicle' });
  place('train_wagon', 12, RAIL_Z, Math.PI / 2, { collider: 'full', kind: 'vehicle' });

  // Postes de luz ao longo das estradas
  for (const [x, z] of [[-24, 4.3], [10, 4.3], [-10, -4.3], [10, -4.3], [4.3, -9], [-4.3, -9], [4.3, 7], [-4.3, 7]]) {
    place('lamp_post', x, z, faceTo(x, z, 0, 0), { collider: 'shrink' });
  }

  // Praça e rua
  place('street_sign', 4.9, 4.9, Math.PI / 4, { collider: 'shrink' });
  place('bench', -6.5, 4.9, faceTo(-6.5, 4.9, 0, 0), { collider: 'shrink' });
  place('dumpster', 24, 12, 0.2, { collider: 'full' });
  place('barrel', -22.8, 8, 0.4, { collider: 'shrink' });
  place('crate', -22.8, 9.6, 0.1, { collider: 'shrink' });
  place('crate', 23.6, 17.5, -0.3, { collider: 'shrink', scale: 0.8 });

  // Vedação a nascente
  for (let i = 0; i < 6; i++) place('fence_segment', 16 + i * 2, 29, Math.PI / 2, { collider: 'full' });

  // Quintal do hideout (a oeste, entre o celeiro e o abrigo)
  place('generator', -31, -12.3, 0.2, { collider: 'shrink' });
  place('water_collector', -28.8, -12.3, -0.1, { collider: 'shrink' });
  place('gpu_rig', -26.3, -12.3, Math.PI / 2, { collider: 'shrink' });
  place('workbench', -23.8, -12.3, Math.PI / 2, { collider: 'shrink' });
  place('garden_plot', -20.5, -12.3, 0, { collider: 'shrink' });
  place('radio', -18.5, -12.3, 0.4, { collider: false });
  place('safe', -17.4, -12.3, 0, { collider: 'shrink' });
  place('chest', -16.2, -12.3, 0, { collider: 'shrink' });

  // Árvores mortas
  const trees: Array<[number, number]> = [
    [-14, -29], [-10, -29], [27, -28], [-29, 27], [28, 28], [8, -28],
    [-8, 29], [30, 5.5], [-30, 5.5], [-5, -29], [30, -5.5], [10, 29],
  ];
  trees.forEach(([x, z], i) =>
    place(i % 2 ? 'dead_tree_a' : 'dead_tree_b', x, z, (x * 1.7 + z * 0.9) % (Math.PI * 2), { collider: 'shrink' }),
  );

  // Personagens: jogador + mobs
  const player = createPlayer(getModel(models, 'survivor'));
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

  const layoutIssues = validateLayout(footprints);
  const pickups = new Pickups(models, colliders, WORLD_LIMIT, (x, z) => {
    if (Math.abs(z - RAIL_Z) < 1.3) return 0.15;
    if (Math.abs(x) < 3.5 || Math.abs(z) < 3.5) return 0.131;
    if (Math.abs(x) < 7 && Math.abs(z) < 7) return 0.11;
    return 0;
  }, savedPickups);

  return {
    player,
    mobs,
    pickups,
    equip: model => attachWeapon(player, model, model ? getModel(models, model) : null),
    colliders,
    footprints,
    layoutIssues,
    updateCutaway(px: number, pz: number) {
      for (const b of buildings) {
        const dx = px - b.x, dz = pz - b.z;
        const cos = Math.cos(b.ry), sin = Math.sin(b.ry);
        const lx = dx * cos - dz * sin;
        const lz = dx * sin + dz * cos;
        const inside = Math.abs(lx) <= b.halfW + 0.25 && Math.abs(lz) <= b.halfD + 0.25;
        if (inside === b.roofHidden) continue;
        b.roofHidden = inside;
        for (const r of b.roofs) r.visible = !inside;
      }
    },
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
      if (a.f.kind === 'prop' && b.f.kind === 'prop') continue;
      if (a.f.kind !== 'building' && b.f.kind !== 'building' && !(a.f.kind === 'vehicle' && b.f.kind === 'vehicle')) continue;
      if (overlaps(a.box, b.box)) {
        issues.push(`${a.f.label} sobrepõe-se a ${b.f.label}`);
      }
    }
  }
  return issues;
}
