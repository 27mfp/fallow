import type { MobKind } from '../entities';
import type { Footprint } from '../world';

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
  // Centro da caixa local relativamente à origem do GLB, antes de aplicar ry.
  localCenterX?: number;
  localCenterZ?: number;
}
