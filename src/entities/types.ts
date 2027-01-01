import type * as THREE from 'three';
import type { AnimSet } from './animation';
import type { HandPoseRig } from '../handPose';

export type MobKind = 'zombie_a' | 'zombie_b' | 'zombie_c' | 'boss' | 'raider' | 'trader' | 'scavenger';

interface MobSpec {
  speed: number;
  aggro: number;
  attackRange: number;
  cooldown: number;
  wander: boolean;
  hp: number;
  damage: number;
}

export const MOB_SPECS: Record<MobKind, MobSpec> = {
  zombie_a: { speed: 1.7, aggro: 9, attackRange: 1.35, cooldown: 1.4, wander: true, hp: 60, damage: 16 },
  zombie_b: { speed: 1.25, aggro: 8, attackRange: 1.5, cooldown: 1.8, wander: true, hp: 110, damage: 24 },
  zombie_c: { speed: 3.0, aggro: 11, attackRange: 1.3, cooldown: 1.1, wander: true, hp: 45, damage: 12 },
  boss: { speed: 1.5, aggro: 12, attackRange: 1.8, cooldown: 1.6, wander: false, hp: 250, damage: 34 },
  raider: { speed: 1.6, aggro: 8, attackRange: 5, cooldown: 1.85, wander: false, hp: 90, damage: 18 },
  trader: { speed: 0, aggro: 0, attackRange: 0, cooldown: 0, wander: false, hp: 0, damage: 0 },
  scavenger: { speed: 0, aggro: 0, attackRange: 0, cooldown: 0, wander: false, hp: 0, damage: 0 },
};

export interface Mob {
  kind: MobKind;
  group: THREE.Group;
  pos: { x: number; z: number };
  home: { x: number; z: number };
  facing: number;
  anim: AnimSet | null;
  speed: number;
  aggro: number;
  attackRange: number;
  cooldownMax: number;
  cooldown: number;
  attackTimer: number;
  /** Seconds left to chase the last gunshot noise. */
  alertTimer: number;
  wanderTarget: { x: number; z: number } | null;
  wanderTimer: number;
  patrol: { a: { x: number; z: number }; b: { x: number; z: number }; toB: boolean } | null;
  moving: boolean;
  mode: 'idle' | 'chase' | 'attack' | 'patrol' | 'dead';
  rng: () => number;
  hp: number;
  maxHp: number;
  dead: boolean;
  hitFlashTimer: number;
  strikePending: boolean;
  healthBar: THREE.Group | null;
  healthFill: THREE.Mesh | null;
  hitMaterials: { material: THREE.MeshStandardMaterial; emissive: THREE.Color }[];
}

export type Gender = 'male' | 'female';

export interface PlayerEntity {
  group: THREE.Group;
  grip: THREE.Group;
  muzzle: THREE.Object3D | null;
  anim: AnimSet | null;
  handPose: HandPoseRig | null;
  equippedModel: string | null;
  attackTimer: number;
  attackClip: string;
  attackUpperOnly: boolean;
  moving: boolean;
}

export const PLAYER_RADIUS = 0.35;
export const MOB_RADIUS = 0.38;
export const TURN_SPEED = 10;
