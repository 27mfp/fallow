import { CITY_RAIL_Z, type CityEnemySpawn, type CityExtraction, type CityLootSpawn, type CityPlacement, type CityPoint, type CityPoi } from './types';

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

export const CITY_ARRIVAL: Readonly<CityPoint> = { x: -10, z: 35 };

export const CITY_EXTRACTIONS: readonly CityExtraction[] = [
  {
    kind: 'train', x: -22, z: 36.5, stationId: CITY_STATION.id, vehicleId: CITY_TRAIN.id,
    intervalSeconds: 12 * 60, windowSeconds: 90,
  },
  { kind: 'car', x: 35, z: 4.5, vehicleId: 'carro-extracao', allOf: ['battery', 'tire', 'fuel_can'] },
  { kind: 'tunnel', x: 39, z: 29, anyOf: ['key', 'lockpick_set'] },
];
