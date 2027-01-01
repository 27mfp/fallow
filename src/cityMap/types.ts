import type { MobKind } from '../entities';
import type { Footprint } from '../world';

// 88 × 88 m at the original scale. Only the factory (25.49 × 32.65 m) and the
// hospital (21.25 × 18.14 m) need more than 1,200 m². The four
// blocks leave room for the remaining POIs, pavements and station.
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

export interface Aabb {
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

// Contiguous sections. Pavements end before the intersection box.
export const CITY_ROADS: readonly CityRoad[] = [
  {
    name: 'Central Avenue (west)', axis: 'x', lanes: 2, sidewalkWidth: SIDEWALK_WIDTH,
    minX: -CITY_HALF, maxX: -ROAD_HALF, minZ: -ROAD_HALF, maxZ: ROAD_HALF,
  },
  {
    name: 'Central Avenue (east)', axis: 'x', lanes: 2, sidewalkWidth: SIDEWALK_WIDTH,
    minX: ROAD_HALF, maxX: CITY_HALF, minZ: -ROAD_HALF, maxZ: ROAD_HALF,
  },
  {
    name: 'Factory Street', axis: 'z', lanes: 2, sidewalkWidth: SIDEWALK_WIDTH,
    minX: -ROAD_HALF, maxX: ROAD_HALF, minZ: -CITY_HALF, maxZ: -ROAD_HALF,
  },
  {
    name: 'Station Street', axis: 'z', lanes: 2, sidewalkWidth: SIDEWALK_WIDTH,
    minX: -ROAD_HALF, maxX: ROAD_HALF, minZ: ROAD_HALF, maxZ: 35,
  },
  {
    name: 'Central Intersection', axis: 'intersection', lanes: 4, sidewalkWidth: 0,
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

export interface CityZonePoint extends CityPoint {
  poiId: string;
  tier: CityTier;
}

export interface CityLootSpawn extends CityZonePoint {
  lootTable: readonly string[];
}

export interface CityEnemySpawn extends CityZonePoint, EnemyPosition {}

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

export interface CityFootprint extends Footprint {
  // Centre of the local box relative to the GLB origin, before applying ry.
  localCenterX?: number;
  localCenterZ?: number;
}
