import type { MobKind } from './entities';
import type { Footprint } from './world';

// 88 × 88 m à escala original. Só a fábrica (25,49 × 32,65 m) e o
// hospital (21,25 × 18,14 m) precisam de mais de 1 200 m². Os quatro
// quarteirões deixam espaço para os restantes POIs, passeios e estação.
export const CITY_HALF = 44;
export const CITY_LIMIT = CITY_HALF - 1;
export const CITY_RAIL_Z = 39;

export interface CityPoint {
  x: number;
  z: number;
}

export interface CityPlacement extends CityPoint {
  id: string;
  model: string;
  ry: number;
}

interface Aabb {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

export interface CityRoad extends Aabb {
  name: string;
  axis: 'x' | 'z' | 'intersection';
  lanes: 2 | 4;
  sidewalkWidth: number;
}

const SIDEWALK_WIDTH = 1.5;
const ROAD_HALF = 3.5 + SIDEWALK_WIDTH;
const RAIL_HALF_WIDTH = 2;

export const CITY_RAIL: Readonly<Aabb> = {
  minX: -CITY_HALF, maxX: CITY_HALF,
  minZ: CITY_RAIL_Z - RAIL_HALF_WIDTH, maxZ: CITY_RAIL_Z + RAIL_HALF_WIDTH,
};

// Troços contíguos. Os passeios terminam antes da caixa do cruzamento.
export const CITY_ROADS: readonly CityRoad[] = [
  {
    name: 'Avenida Central (poente)', axis: 'x', lanes: 2, sidewalkWidth: SIDEWALK_WIDTH,
    minX: -CITY_HALF, maxX: -ROAD_HALF, minZ: -ROAD_HALF, maxZ: ROAD_HALF,
  },
  {
    name: 'Avenida Central (nascente)', axis: 'x', lanes: 2, sidewalkWidth: SIDEWALK_WIDTH,
    minX: ROAD_HALF, maxX: CITY_HALF, minZ: -ROAD_HALF, maxZ: ROAD_HALF,
  },
  {
    name: 'Rua da Fábrica', axis: 'z', lanes: 2, sidewalkWidth: SIDEWALK_WIDTH,
    minX: -ROAD_HALF, maxX: ROAD_HALF, minZ: -CITY_HALF, maxZ: -ROAD_HALF,
  },
  {
    name: 'Rua da Estação', axis: 'z', lanes: 2, sidewalkWidth: SIDEWALK_WIDTH,
    minX: -ROAD_HALF, maxX: ROAD_HALF, minZ: ROAD_HALF, maxZ: 35,
  },
  {
    name: 'Cruzamento Central', axis: 'intersection', lanes: 4, sidewalkWidth: 0,
    minX: -ROAD_HALF, maxX: ROAD_HALF, minZ: -ROAD_HALF, maxZ: ROAD_HALF,
  },
];

export type CityTier = 1 | 2 | 3 | 4;
export type CityEnemy = Exclude<MobKind, 'trader' | 'scavenger'>;

interface EnemyPosition extends CityPoint {
  kind: CityEnemy;
  ry: number;
}

export interface CityPoi extends CityPlacement {
  name: string;
  tier: CityTier;
  description: string;
  annexes?: readonly CityPlacement[];
  lootTable: readonly string[];
  lootPoints: readonly CityPoint[];
  enemies: readonly EnemyPosition[];
}

// A frente dos GLB aponta para -Z antes da rotação.
export const CITY_POIS: readonly CityPoi[] = [
  {
    id: 'mercado', name: 'Mercado', tier: 1, model: 'shop_small', x: -34, z: 12, ry: 0,
    description: 'Mercearia de bairro com mantimentos nas prateleiras e atrás do balcão.',
    lootTable: ['food_can', 'water_bottle', 'cloth_rags', 'duct_tape'],
    lootPoints: [{ x: -34, z: 11 }, { x: -36, z: 13 }],
    enemies: [
      { kind: 'zombie_a', x: -34, z: 6, ry: 0 },
      { kind: 'zombie_a', x: -28, z: 11, ry: Math.PI / 2 },
    ],
  },
  {
    id: 'farmacia', name: 'Farmácia', tier: 2, model: 'pharmacy', x: 34, z: 13, ry: 0,
    description: 'Farmácia com material de primeiros socorros e reservas de desinfetante.',
    lootTable: ['bandage', 'medkit', 'alcohol_bottle'],
    lootPoints: [{ x: 34, z: 12 }, { x: 34, z: 15 }, { x: 37, z: 15 }],
    enemies: [
      { kind: 'zombie_a', x: 34, z: 6, ry: Math.PI },
      { kind: 'zombie_b', x: 42, z: 12, ry: Math.PI / 2 },
    ],
  },
  {
    id: 'bairro-residencial', name: 'Bairro Residencial', tier: 2,
    model: 'house_a', x: -20, z: 13, ry: 0,
    annexes: [{ id: 'casa-b', model: 'house_b', x: -10.5, z: 13, ry: 0 }],
    description: 'Duas casas com mantimentos, ferramentas e uma chave esquecida.',
    lootTable: ['food_can', 'cloth_rags', 'hammer', 'nails_box', 'wood_planks', 'key'],
    lootPoints: [{ x: -20, z: 13 }, { x: -10.5, z: 12 }, { x: -9.5, z: 15 }],
    enemies: [
      { kind: 'zombie_a', x: -21, z: 7, ry: 0 },
      { kind: 'zombie_c', x: -10.5, z: 20, ry: 0 },
    ],
  },
  {
    id: 'eletronica', name: 'Loja de Eletrónica', tier: 2,
    model: 'electronics_shop', x: 16, z: 13, ry: 0,
    description: 'Loja de informática com placas gráficas e componentes para o esconderijo.',
    lootTable: ['gpu', 'circuit_board', 'wire_spool', 'laptop', 'battery'],
    lootPoints: [{ x: 16, z: 11 }, { x: 17, z: 14 }, { x: 13, z: 15 }],
    enemies: [
      { kind: 'zombie_b', x: 16, z: 6, ry: Math.PI },
      { kind: 'zombie_c', x: 24, z: 15, ry: Math.PI / 2 },
    ],
  },
  {
    id: 'armaria', name: 'Armaria', tier: 3, model: 'gun_shop', x: 14, z: 27, ry: 0,
    description: 'Loja de armas com balcão reforçado e munições em armazém.',
    lootTable: ['pistol', 'shotgun', 'ammo_box', 'gunpowder'],
    lootPoints: [{ x: 14, z: 26 }, { x: 14, z: 29 }, { x: 16, z: 29 }],
    enemies: [
      { kind: 'raider', x: 14, z: 21, ry: Math.PI },
      { kind: 'zombie_b', x: 21, z: 27, ry: Math.PI / 2 },
      { kind: 'zombie_c', x: 8, z: 32, ry: 0 },
    ],
  },
  {
    id: 'hospital', name: 'Hospital', tier: 3, model: 'hospital_block', x: 20, z: -17, ry: Math.PI,
    description: 'Serviço de urgência com reservas médicas e um chefe em frente à entrada.',
    lootTable: ['medkit', 'bandage', 'alcohol_bottle', 'book'],
    lootPoints: [{ x: 20, z: -13 }, { x: 20, z: -17 }, { x: 16, z: -20 }],
    enemies: [
      { kind: 'boss', x: 20, z: -5.75, ry: Math.PI },
      { kind: 'raider', x: 33, z: -15, ry: Math.PI / 2 },
      { kind: 'zombie_b', x: 7.5, z: -15, ry: -Math.PI / 2 },
      { kind: 'zombie_c', x: 26, z: -6, ry: Math.PI },
    ],
  },
  {
    id: 'fabrica', name: 'Fábrica', tier: 3, model: 'factory_warehouse', x: -25, z: -25, ry: Math.PI,
    description: 'Armazém fabril com ferramentas, combustível e peças para reparar o carro.',
    lootTable: ['scrap_parts', 'steel_pipe', 'wrench', 'battery', 'tire', 'fuel_can'],
    lootPoints: [{ x: -25, z: -17 }, { x: -24, z: -25 }, { x: -25, z: -34 }],
    enemies: [
      { kind: 'raider', x: -25, z: -5.75, ry: Math.PI },
      { kind: 'zombie_b', x: -10, z: -24, ry: Math.PI / 2 },
      { kind: 'zombie_c', x: -41, z: -22, ry: -Math.PI / 2 },
    ],
  },
  {
    id: 'centro-comercial', name: 'Centro Comercial', tier: 4,
    model: 'mall_entrance', x: 33, z: -34.5, ry: Math.PI / 2,
    description: 'Entrada de uma dungeon com saque raro e um chefe no átrio.',
    lootTable: ['rifle', 'ammo_box', 'medkit', 'gpu', 'backpack'],
    lootPoints: [{ x: 30, z: -34.5 }, { x: 35, z: -31.5 }, { x: 35, z: -37.5 }],
    enemies: [
      { kind: 'boss', x: 35, z: -34.5, ry: Math.PI / 2 },
      { kind: 'raider', x: 23, z: -34.5, ry: Math.PI / 2 },
      { kind: 'raider', x: 29, z: -41, ry: Math.PI / 2 },
      { kind: 'zombie_c', x: 23, z: -29, ry: -Math.PI / 2 },
    ],
  },
];

export interface CityZonePoint extends CityPoint {
  poiId: string;
  tier: CityTier;
}

export interface CityLootSpawn extends CityZonePoint {
  lootTable: readonly string[];
}

export interface CityEnemySpawn extends CityZonePoint, EnemyPosition {}

export const CITY_LOOT_SPAWNS: readonly CityLootSpawn[] = CITY_POIS.flatMap(poi =>
  poi.lootPoints.map(point => ({ ...point, poiId: poi.id, tier: poi.tier, lootTable: poi.lootTable })),
);

export const CITY_ENEMY_SPAWNS: readonly CityEnemySpawn[] = CITY_POIS.flatMap(poi =>
  poi.enemies.map(enemy => ({ ...enemy, poiId: poi.id, tier: poi.tier })),
);

export const CITY_STATION = {
  id: 'estacao', model: 'train_station', x: -22, z: 29, ry: Math.PI,
} satisfies CityPlacement;

export const CITY_TRAIN = {
  id: 'comboio', model: 'train_wagon', x: -22, z: CITY_RAIL_Z, ry: Math.PI / 2,
} satisfies CityPlacement;

export const CITY_BUILDINGS: readonly CityPlacement[] = [
  ...CITY_POIS.flatMap(poi => [poi, ...(poi.annexes ?? [])]),
  CITY_STATION,
];

export const CITY_VEHICLES: readonly CityPlacement[] = [
  { id: 'sedan', model: 'car_sedan', x: -24, z: 2.2, ry: Math.PI / 2 },
  { id: 'carro-extracao', model: 'car_pickup', x: 35, z: 2.2, ry: -Math.PI / 2 },
  { id: 'carrinha', model: 'car_van', x: -2.2, z: -17, ry: Math.PI },
  { id: 'carro-acidentado', model: 'car_wreck', x: 2, z: 19, ry: 0.1 },
  CITY_TRAIN,
];

export const CITY_PROPS: readonly CityPlacement[] = [
  { id: 'poste-mercado', model: 'lamp_post', x: -41, z: 7, ry: 0 },
  { id: 'poste-bairro', model: 'lamp_post', x: -15, z: 7, ry: 0 },
  { id: 'poste-hospital', model: 'lamp_post', x: 28, z: -6.6, ry: Math.PI },
  { id: 'poste-estacao', model: 'lamp_post', x: -8, z: 32, ry: Math.PI / 2 },
  { id: 'contentor-mercado', model: 'dumpster', x: -34, z: 19, ry: 0 },
  { id: 'contentor-farmacia', model: 'dumpster', x: 35, z: 22, ry: 0 },
  { id: 'banco-estacao', model: 'bench', x: -34, z: 32, ry: Math.PI },
  { id: 'sinal-entroncamento', model: 'street_sign', x: 5.8, z: 5.8, ry: Math.PI / 4 },
  { id: 'sinal-tunel', model: 'street_sign', x: 41, z: 29, ry: -Math.PI / 2 },
  { id: 'barril-fabrica', model: 'barrel', x: -11, z: -13, ry: 0 },
  { id: 'caixote-fabrica', model: 'crate', x: -11, z: -15, ry: 0 },
  { id: 'vedacao-tunel-a', model: 'fence_segment', x: 37.5, z: 31, ry: 0 },
  { id: 'vedacao-tunel-b', model: 'fence_segment', x: 40, z: 31, ry: 0 },
  { id: 'arvore-estacao', model: 'dead_tree_a', x: -39, z: 29, ry: 0 },
  { id: 'arvore-fabrica', model: 'dead_tree_b', x: -40, z: -32, ry: Math.PI / 2 },
];

export type CityExtraction = CityPoint & (
  | {
    kind: 'train';
    stationId: string;
    vehicleId: string;
    intervalSeconds: number;
    windowSeconds: number;
  }
  | { kind: 'car'; vehicleId: string; allOf: readonly string[] }
  | { kind: 'tunnel'; anyOf: readonly string[] }
);

export const CITY_ARRIVAL: Readonly<CityPoint> = { x: -10, z: 35 };

export const CITY_EXTRACTIONS: readonly CityExtraction[] = [
  {
    kind: 'train', x: -22, z: 36.5, stationId: CITY_STATION.id, vehicleId: CITY_TRAIN.id,
    intervalSeconds: 12 * 60, windowSeconds: 90,
  },
  { kind: 'car', x: 35, z: 4.5, vehicleId: 'carro-extracao', allOf: ['battery', 'tire', 'fuel_can'] },
  { kind: 'tunnel', x: 39, z: 29, anyOf: ['key', 'lockpick_set'] },
];

export interface CityFootprint extends Footprint {
  // Centro da caixa local relativamente à origem do GLB, antes de aplicar ry.
  localCenterX?: number;
  localCenterZ?: number;
}

function toAabb(footprint: CityFootprint): Aabb {
  const { x, z, ry, halfW, halfD, localCenterX = 0, localCenterZ = 0 } = footprint;
  const cos = Math.cos(ry), sin = Math.sin(ry);
  const centerX = x + localCenterX * cos + localCenterZ * sin;
  const centerZ = z - localCenterX * sin + localCenterZ * cos;
  const extentX = halfW * Math.abs(cos) + halfD * Math.abs(sin);
  const extentZ = halfW * Math.abs(sin) + halfD * Math.abs(cos);
  return {
    minX: centerX - extentX, maxX: centerX + extentX,
    minZ: centerZ - extentZ, maxZ: centerZ + extentZ,
  };
}

// A mesma tolerância de contacto do layout rural.
const CONTACT_PAD = 0.02;

function overlaps(a: Aabb, b: Aabb) {
  return a.minX < b.maxX - CONTACT_PAD && a.maxX > b.minX + CONTACT_PAD &&
    a.minZ < b.maxZ - CONTACT_PAD && a.maxZ > b.minZ + CONTACT_PAD;
}

function contains(outer: Aabb, inner: Aabb) {
  return inner.minX >= outer.minX && inner.maxX <= outer.maxX &&
    inner.minZ >= outer.minZ && inner.maxZ <= outer.maxZ;
}

const CITY_BOUNDS: Aabb = { minX: -CITY_HALF, maxX: CITY_HALF, minZ: -CITY_HALF, maxZ: CITY_HALF };

function carriageway(road: CityRoad): Aabb {
  const x = road.axis === 'z' ? road.sidewalkWidth : 0;
  const z = road.axis === 'x' ? road.sidewalkWidth : 0;
  return { minX: road.minX + x, maxX: road.maxX - x, minZ: road.minZ + z, maxZ: road.maxZ - z };
}

// Usa o id da instância como label; identifica o vagão que ocupa a linha férrea.
export function validateCityLayout(footprints: readonly CityFootprint[]): string[] {
  const issues: string[] = [];
  const placed = footprints.map(footprint => ({ footprint, box: toAabb(footprint) }));

  for (const { footprint, box } of placed) {
    const { label, kind } = footprint;
    if (!contains(CITY_BOUNDS, box)) issues.push(`${label} fora dos limites da cidade`);

    if (kind === 'vehicle' && label === CITY_TRAIN.id) {
      if (!contains(CITY_RAIL, box)) issues.push(`${label} fora do corredor da linha férrea`);
    } else if (overlaps(box, CITY_RAIL)) {
      issues.push(`${label} sobrepõe-se à linha férrea`);
    }

    for (const road of CITY_ROADS) {
      if (!overlaps(box, road)) continue;
      if (kind === 'vehicle' && road.axis !== 'intersection' && contains(carriageway(road), box)) continue;
      issues.push(`${label} sobrepõe-se a ${road.name}`);
    }
  }

  for (let i = 0; i < placed.length; i++) {
    for (let j = i + 1; j < placed.length; j++) {
      const a = placed[i], b = placed[j];
      if (overlaps(a.box, b.box)) {
        issues.push(`${a.footprint.label} sobrepõe-se a ${b.footprint.label}`);
      }
    }
  }
  return issues;
}
