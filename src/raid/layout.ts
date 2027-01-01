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

export interface RaidLayout {
  seed: number;
  buildings: RaidBuildingPlacement[];
  pickups: RaidPickupSpot[];
  enemies: RaidEnemyPlacement[];
  station: typeof RAID_STATION;
  car: typeof RAID_CAR;
  arrival: typeof RAID_ARRIVAL;
  trainExtract: typeof RAID_TRAIN_EXTRACT;
  carExtract: typeof RAID_CAR_EXTRACT;
}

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

  return {
    seed,
    buildings,
    pickups,
    enemies,
    station: RAID_STATION,
    car: RAID_CAR,
    arrival: RAID_ARRIVAL,
    trainExtract: RAID_TRAIN_EXTRACT,
    carExtract: RAID_CAR_EXTRACT,
  };
}
