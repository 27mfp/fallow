import { randRange, rngFor, shuffle } from './rng';
import type { BuildingRole } from './loot';

export const RAID_HALF = 44;
export const RAID_LIMIT = RAID_HALF - 1;
export const RAID_RAIL_Z = 39;
export const RAID_ARRIVAL = { x: -24, z: 34 };
export const RAID_STATION = { x: -24, z: 30, ry: Math.PI };
export const RAID_CAR = { x: 34, z: 2.2, ry: -Math.PI / 2 };
export const RAID_CAR_EXTRACT = { x: 34, z: 4.4 };
export const RAID_TRAIN_EXTRACT = { x: -24, z: 34.5 };

export type RaidBuildingModel = 'shop_small' | 'house_b';

export interface RaidBuildingPlacement {
  id: string;
  role: BuildingRole;
  model: RaidBuildingModel;
  x: number;
  z: number;
  ry: number;
}

export interface RaidPickupSpot {
  x: number;
  z: number;
  role: BuildingRole;
}

export interface RaidEnemyPlacement {
  kind: 'zombie_a' | 'zombie_b' | 'zombie_c' | 'raider';
  x: number;
  z: number;
}

export type RaidPropKind =
  | 'bench' | 'crate' | 'barrel' | 'fence_segment'
  | 'dead_tree_a' | 'dead_tree_b' | 'street_sign' | 'car_wreck';

export interface RaidPropPlacement {
  kind: RaidPropKind;
  x: number;
  z: number;
  ry: number;
  scale?: number;
}

export interface RaidLayout {
  seed: number;
  buildings: RaidBuildingPlacement[];
  pickups: RaidPickupSpot[];
  enemies: RaidEnemyPlacement[];
  props: RaidPropPlacement[];
  station: typeof RAID_STATION;
  car: typeof RAID_CAR;
  arrival: typeof RAID_ARRIVAL;
  trainExtract: typeof RAID_TRAIN_EXTRACT;
  carExtract: typeof RAID_CAR_EXTRACT;
}

/** Accent color shared by each building's sign, awning or door and the minimap. */
export const ROLE_ACCENTS: Record<BuildingRole, number> = {
  grocery: 0x86a85a,
  pharmacy: 0x5fa9a3,
  hardware: 0xc48646,
  gun_shop: 0xb45a52,
  house: 0x7f9ab5,
};

export const ROLE_SIGN_TEXT: Record<BuildingRole, string> = {
  grocery: 'Grocery',
  pharmacy: 'Pharmacy',
  hardware: 'Hardware',
  gun_shop: 'Gun Shop',
  house: 'House',
};

/** Single-letter shop badges for the minimap; houses are shown by color only. */
export const ROLE_MINIMAP_LETTERS: Partial<Record<BuildingRole, string>> = {
  grocery: 'G',
  pharmacy: 'P',
  hardware: 'H',
  gun_shop: 'W',
};

const SHOP_LOTS: readonly { x: number; z: number; ry: number }[] = [
  { x: -26, z: 10, ry: 0 },
  { x: -26, z: -10, ry: Math.PI },
  { x: 26, z: 10, ry: 0 },
  { x: 26, z: -10, ry: Math.PI },
];

const HOUSE_LOTS: readonly { x: number; z: number; ry: number }[] = [
  { x: -12, z: 19, ry: 0 },
  { x: 12, z: 19, ry: 0 },
  { x: -14, z: -23, ry: Math.PI },
  { x: 14, z: -23, ry: Math.PI },
];

const SHOP_ROLES: readonly BuildingRole[] = ['grocery', 'pharmacy', 'hardware', 'gun_shop'];

const ENEMY_SPOTS: readonly { x: number; z: number; kind: RaidEnemyPlacement['kind'] }[] = [
  { x: 0, z: 8, kind: 'zombie_a' }, { x: 0, z: -8, kind: 'zombie_b' },
  { x: 8, z: 0, kind: 'zombie_a' }, { x: -8, z: 0, kind: 'zombie_c' },
  { x: 0, z: 24, kind: 'zombie_b' }, { x: -12, z: 0, kind: 'zombie_a' },
  { x: 12, z: 0, kind: 'zombie_c' }, { x: 0, z: -27, kind: 'zombie_a' },
  { x: 31, z: 10, kind: 'raider' }, { x: -32, z: -6, kind: 'zombie_b' },
  { x: 20, z: 32, kind: 'zombie_c' }, { x: -8, z: -33, kind: 'zombie_a' },
];

/** Fixed props placed by placeRaidTown; keep new props clear of them. */
const FIXED_OBSTACLES: readonly (readonly [number, number])[] = [
  [14, -6], [-14, 6], [4.8, 8], [5.2, 5.2], [-5.2, 5.4],
  [-12, 4.6], [12, 4.6], [-12, -4.6], [12, -4.6],
  [4.6, 20], [-4.6, -18], [-30, 4.6], [30, -4.6],
];

const PROP_PLAN: readonly { kind: RaidPropKind; count: number; spacing: number; scale?: [number, number] }[] = [
  { kind: 'car_wreck', count: 2, spacing: 9 },
  { kind: 'bench', count: 3, spacing: 3.4 },
  { kind: 'crate', count: 4, spacing: 2.4, scale: [0.8, 1.1] },
  { kind: 'barrel', count: 4, spacing: 2.2 },
  { kind: 'fence_segment', count: 4, spacing: 3.2 },
  { kind: 'dead_tree_a', count: 3, spacing: 3.2, scale: [0.85, 1.1] },
  { kind: 'dead_tree_b', count: 3, spacing: 3.2, scale: [0.85, 1.1] },
  { kind: 'street_sign', count: 2, spacing: 3.2 },
];

function propSpotClear(
  x: number, z: number, buildings: readonly RaidBuildingPlacement[],
  enemies: readonly RaidEnemyPlacement[], pickups: readonly RaidPickupSpot[],
) {
  if (Math.abs(x) > 40.5 || Math.abs(z) > 40.5) return false;
  // Off the cross road and its sidewalks, off the dirt square and off the railway.
  if (Math.abs(x) < 5.9 || Math.abs(z) < 5.9) return false;
  if (z > 36.0) return false;
  // Station, arrival platform and extraction points stay clear.
  if (Math.abs(x - RAID_STATION.x) < 12.5 && Math.abs(z - (RAID_STATION.z + 0.4)) < 8.5) return false;
  if (Math.hypot(x - RAID_ARRIVAL.x, z - RAID_ARRIVAL.z) < 5.5) return false;
  if (Math.hypot(x - 34, z - 3.2) < 7.0) return false;
  for (const b of buildings) {
    const halfW = b.model === 'shop_small' ? 6.0 : 5.2;
    const halfD = b.model === 'shop_small' ? 5.8 : 5.6;
    if (Math.abs(x - b.x) < halfW + 1.5 && Math.abs(z - b.z) < halfD + 1.5) return false;
    const dir = b.ry === 0 ? -1 : 1;
    const frontZ = b.z + dir * (b.model === 'shop_small' ? 6.2 : 6.4);
    if (Math.hypot(x - b.x, z - frontZ) < 3.2) return false;
  }
  for (const enemy of enemies) if (Math.hypot(x - enemy.x, z - enemy.z) < 2.6) return false;
  for (const pickup of pickups) if (Math.hypot(x - pickup.x, z - pickup.z) < 1.5) return false;
  for (const [fx, fz] of FIXED_OBSTACLES) if (Math.hypot(x - fx, z - fz) < 2.6) return false;
  return true;
}

function generateProps(
  rng: () => number, buildings: readonly RaidBuildingPlacement[],
  enemies: readonly RaidEnemyPlacement[], pickups: readonly RaidPickupSpot[],
): RaidPropPlacement[] {
  const candidates: { x: number; z: number }[] = [];
  for (let gx = -39; gx <= 39; gx += 3.4) {
    for (let gz = -39; gz <= 39; gz += 3.4) {
      const x = gx + randRange(rng, -1.1, 1.1);
      const z = gz + randRange(rng, -1.1, 1.1);
      if (propSpotClear(x, z, buildings, enemies, pickups)) candidates.push({ x, z });
    }
  }
  const shuffled = shuffle(rng, candidates);
  const props: RaidPropPlacement[] = [];
  for (const item of PROP_PLAN) {
    let placed = 0;
    for (const spot of shuffled) {
      if (placed >= item.count) break;
      if (props.some(prop => Math.hypot(prop.x - spot.x, prop.z - spot.z) < item.spacing)) continue;
      // Fences read best roughly along the map axes; other props take any angle.
      const ry = item.kind === 'fence_segment'
        ? (rng() < 0.5 ? 0 : Math.PI / 2) + randRange(rng, -0.12, 0.12)
        : randRange(rng, 0, Math.PI * 2);
      const scale = item.scale ? randRange(rng, item.scale[0], item.scale[1]) : undefined;
      props.push({ kind: item.kind, x: spot.x, z: spot.z, ry, ...(scale ? { scale } : {}) });
      placed++;
    }
  }
  return props;
}

/** Deterministic town layout for a save seed; loot is rolled separately per raid. */
export function generateRaidLayout(seed: number): RaidLayout {
  const rng = rngFor(seed, 'layout');
  const shopRoles = shuffle(rng, SHOP_ROLES);
  const buildings: RaidBuildingPlacement[] = [];

  SHOP_LOTS.forEach((lot, index) => {
    const x = lot.x + randRange(rng, -1.2, 1.2);
    const z = lot.z + randRange(rng, -1.2, 1.2);
    buildings.push({ id: `shop_${index}`, role: shopRoles[index], model: 'shop_small', x, z, ry: lot.ry });
  });
  HOUSE_LOTS.forEach((lot, index) => {
    const x = lot.x + randRange(rng, -1.2, 1.2);
    const z = lot.z + randRange(rng, -1.2, 1.2);
    buildings.push({ id: `house_${index}`, role: 'house', model: 'house_b', x, z, ry: lot.ry });
  });

  const pickups: RaidPickupSpot[] = [];
  buildings.forEach((building, index) => {
    const depth = building.model === 'shop_small' ? 8 : 8;
    const front = depth / 2 + 1.5;
    const dir = building.ry === 0 ? -1 : 1;
    pickups.push({
      x: building.x + randRange(rng, -2.2, 2.2),
      z: building.z + dir * front + randRange(rng, -0.4, 0.4),
      role: building.role,
    });
    if (index % 2 === 0) {
      const side = index % 4 === 0 ? 1 : -1;
      pickups.push({
        x: building.x + side * (building.model === 'shop_small' ? 5.8 : 4.7) + randRange(rng, -0.3, 0.3),
        z: building.z + randRange(rng, -2, 2),
        role: building.role,
      });
    }
  });
  // A few roadside pickups.
  for (const [x, z] of [[4.6, 6], [-4.6, -6], [6, -20], [-6, 26], [22, 0], [-22, 0]] as const) {
    pickups.push({ x: x + randRange(rng, -0.4, 0.4), z: z + randRange(rng, -0.4, 0.4), role: 'house' });
  }

  const enemyOrder = shuffle(rng, ENEMY_SPOTS);
  const enemies: RaidEnemyPlacement[] = enemyOrder.slice(0, 9).map(spot => ({
    kind: spot.kind,
    x: spot.x + randRange(rng, -1, 1),
    z: spot.z + randRange(rng, -1, 1),
  }));

  const props = generateProps(rngFor(seed, 'props'), buildings, enemies, pickups);

  return {
    seed,
    buildings,
    pickups,
    enemies,
    props,
    station: RAID_STATION,
    car: RAID_CAR,
    arrival: RAID_ARRIVAL,
    trainExtract: RAID_TRAIN_EXTRACT,
    carExtract: RAID_CAR_EXTRACT,
  };
}
