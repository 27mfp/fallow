import * as THREE from 'three';
import type { Models } from '../assets';
import type { Pickups } from '../pickups';
import type { Containers } from '../containers';
import type { RectCollider } from '../collision';
import type { StationPoint } from '../stations';
import type { Gender, Mob, PlayerEntity } from '../entities';
import type { KeyTier } from '../raid/loot';
import type { RaidLayout } from '../raid/layout';

declare module '../containers' {
  interface Container {
    /** Set for furniture hidden behind a locked door. */
    hiddenWhen?: () => boolean;
  }
}

export const WORLD_HALF = 32;
export const WORLD_LIMIT = WORLD_HALF - 1;
export const RAIL_Z = 22;
export const RESPAWN = { x: -26, z: -4.65 };

export interface BuildingSpec {
  width: number;
  depth: number;
  thickness: number;
  gap: number;
  centerZ?: number;
  furniture?: readonly string[];
}

export interface RoofGroupDef {
  prefix: string;
  opensBuilding?: boolean;
}

export interface RoofGroup {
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

/** Furniture or props that only appear in the cutaway once the listed doors are unlocked. */
export interface FurnitureGate {
  node: THREE.Object3D;
  requires: LockedDoor[];
}

export interface Building extends RectCollider {
  roofs: RoofGroup[];
  furniture: THREE.Object3D[];
  gates: FurnitureGate[];
  walls: { material: THREE.Material; opacity: number; transparent: boolean; depthWrite: boolean }[];
  floor: number;
  wallTop: number;
  inside: boolean;
  occluding: boolean;
  opened: boolean;
}

export type Zone = 'hub' | 'raid' | 'legacy';

export interface LockedDoor {
  id: string;
  label: string;
  tier: KeyTier;
  locked: boolean;
  x: number;
  z: number;
  ry: number;
  mesh: THREE.Object3D;
  collider: RectCollider;
  building: Building;
  /** Opens the door leaf; the frame stays in place. */
  open?: (animated?: boolean) => void;
}

export interface RaidInfo {
  layout: RaidLayout;
  raidNumber: number;
  seed: number;
}

export interface CutawayState {
  label: string;
  inside: boolean;
  occluding: boolean;
  roofs: { label: string; nodes: string[]; hidden: boolean }[];
  walls: { opacity: number; transparent: boolean; depthWrite: boolean }[];
  furniture: boolean[];
  furnitureNames: string[];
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
  stationPoints: StationPoint[];
  surfaceAt: (x: number, z: number) => 'grass' | 'asphalt' | 'wood' | 'dirt';
  heightAt: (x: number, z: number) => number;
  pickups: Pickups;
  containers: Containers;
  equip: (model: string | null) => void;
  setPlayerGender: (gender: Gender) => void;
  colliders: RectCollider[];
  footprints: Footprint[];
  layoutIssues: string[];
  zone: Zone;
  limit: number;
  doors: LockedDoor[];
  raid?: RaidInfo;
  updateCutaway: (px: number, pz: number) => void;
  cutawayState: () => CutawayState[];
}
