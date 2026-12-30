import * as THREE from 'three';
import { ModelAsset, instantiate } from './assets';
import { RectCollider, moveWithCollision } from './collision';

// --- Animações (clips glTF: Idle, Walk, Attack) ---

export interface AnimSet {
  mixer: THREE.AnimationMixer;
  actions: Map<string, THREE.AnimationAction>;
  current: string;
}

export function createAnimSet(root: THREE.Object3D, clips: THREE.AnimationClip[]): AnimSet | null {
  if (!clips.length) return null;
  const mixer = new THREE.AnimationMixer(root);
  const actions = new Map<string, THREE.AnimationAction>();
  for (const clip of clips) actions.set(clip.name, mixer.clipAction(clip));
  return { mixer, actions, current: '' };
}

export function playAnim(
  set: AnimSet | null,
  name: string,
  opts: { once?: boolean; fade?: number; timeScale?: number } = {},
) {
  if (!set) return;
  const action = set.actions.get(name);
  if (!action) return;
  if (set.current === name && !opts.once) {
    action.setEffectiveTimeScale(opts.timeScale ?? 1);
    return;
  }
  const fade = opts.fade ?? 0.16;
  for (const [n, a] of set.actions) {
    if (n !== name && a.isRunning()) a.fadeOut(fade);
  }
  action.reset();
  action.setEffectiveTimeScale(opts.timeScale ?? 1);
  if (opts.once) {
    action.setLoop(THREE.LoopOnce, 1);
    action.clampWhenFinished = true;
  } else {
    action.setLoop(THREE.LoopRepeat, Infinity);
    action.clampWhenFinished = false;
  }
  action.fadeIn(fade).play();
  set.current = name;
}

export function updateAnim(set: AnimSet | null, dt: number) {
  if (set) set.mixer.update(dt);
}

// --- Personagens e mobs ---

export type MobKind = 'zombie_a' | 'zombie_b' | 'zombie_c' | 'boss' | 'raider' | 'trader' | 'scavenger';

interface MobSpec {
  speed: number;
  aggro: number;
  attackRange: number;
  cooldown: number;
  wander: boolean;
  label: string;
}

const MOB_SPECS: Record<MobKind, MobSpec> = {
  zombie_a: { speed: 1.7, aggro: 9, attackRange: 1.35, cooldown: 1.4, wander: true, label: 'Zombie' },
  zombie_b: { speed: 1.25, aggro: 8, attackRange: 1.5, cooldown: 1.8, wander: true, label: 'Bruto' },
  zombie_c: { speed: 3.0, aggro: 11, attackRange: 1.3, cooldown: 1.1, wander: true, label: 'Corredor' },
  boss: { speed: 1.5, aggro: 12, attackRange: 1.8, cooldown: 1.6, wander: false, label: 'Chefe' },
  raider: { speed: 1.6, aggro: 0, attackRange: 0, cooldown: 0, wander: false, label: 'Saqueador' },
  trader: { speed: 0, aggro: 0, attackRange: 0, cooldown: 0, wander: false, label: 'Mercador' },
  scavenger: { speed: 0, aggro: 0, attackRange: 0, cooldown: 0, wander: false, label: 'Scavenger' },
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
  wanderTarget: { x: number; z: number } | null;
  wanderTimer: number;
  patrol: { a: { x: number; z: number }; b: { x: number; z: number }; toB: boolean } | null;
  moving: boolean;
  mode: 'idle' | 'chase' | 'attack' | 'patrol';
  rng: () => number;
}

export interface PlayerEntity {
  group: THREE.Group;
  anim: AnimSet | null;
  attackTimer: number;
  moving: boolean;
}

export const PLAYER_RADIUS = 0.35;
const MOB_RADIUS = 0.38;
const TURN_SPEED = 10;

function makeRng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export function createPlayer(asset: ModelAsset): PlayerEntity {
  const group = instantiate(asset);
  const anim = createAnimSet(group, asset.animations);
  playAnim(anim, 'Idle');
  return { group, anim, attackTimer: 0, moving: false };
}

export function createMob(
  kind: MobKind,
  asset: ModelAsset,
  x: number,
  z: number,
  facing: number,
  seed: number,
): Mob {
  const spec = MOB_SPECS[kind];
  const group = instantiate(asset);
  group.position.set(x, 0, z);
  group.rotation.y = facing;
  const anim = createAnimSet(group, asset.animations);
  playAnim(anim, 'Idle');
  const mob: Mob = {
    kind, group, pos: { x, z }, home: { x, z }, facing, anim,
    speed: spec.speed, aggro: spec.aggro, attackRange: spec.attackRange,
    cooldownMax: spec.cooldown, cooldown: 0, attackTimer: 0,
    wanderTarget: null, wanderTimer: 0, patrol: null, moving: false,
    mode: spec.wander ? 'idle' : kind === 'raider' ? 'patrol' : 'idle',
    rng: makeRng(seed),
  };
  if (kind === 'raider') {
    mob.patrol = { a: { x, z }, b: { x, z: z + 4.5 }, toB: true };
  }
  return mob;
}

function angleTo(fromX: number, fromZ: number, toX: number, toZ: number) {
  return Math.atan2(toX - fromX, toZ - fromZ);
}

function turnToward(mob: Mob, target: number, dt: number) {
  let delta = target - mob.facing;
  while (delta > Math.PI) delta -= Math.PI * 2;
  while (delta < -Math.PI) delta += Math.PI * 2;
  mob.facing += delta * Math.min(1, dt * TURN_SPEED);
  mob.group.rotation.y = mob.facing;
}

function startAttack(mob: Mob) {
  mob.attackTimer = 0.55;
  mob.cooldown = mob.cooldownMax;
  mob.mode = 'attack';
  playAnim(mob.anim, 'Attack', { once: true, fade: 0.08 });
}

function moveMobToward(
  mob: Mob,
  tx: number,
  tz: number,
  speed: number,
  dt: number,
  colliders: RectCollider[],
  limit: number,
): boolean {
  const dx = tx - mob.pos.x, dz = tz - mob.pos.z;
  const dist = Math.hypot(dx, dz);
  if (dist < 0.05) return true;
  const step = Math.min(dist, speed * dt);
  const ox = mob.pos.x, oz = mob.pos.z;
  moveWithCollision(mob.pos, (dx / dist) * step, (dz / dist) * step, MOB_RADIUS, colliders, limit);
  const moved = Math.hypot(mob.pos.x - ox, mob.pos.z - oz) > 1e-4;
  if (moved) turnToward(mob, angleTo(ox, oz, mob.pos.x, mob.pos.z), dt);
  return !moved && dist < 0.6;
}

export function updateMobs(
  dt: number,
  mobs: Mob[],
  player: { x: number; z: number },
  colliders: RectCollider[],
  limit: number,
) {
  for (const mob of mobs) {
    mob.moving = false;
    mob.cooldown = Math.max(0, mob.cooldown - dt);

    if (mob.attackTimer > 0) {
      mob.attackTimer -= dt;
      if (mob.aggro > 0) turnToward(mob, angleTo(mob.pos.x, mob.pos.z, player.x, player.z), dt);
      mob.group.position.set(mob.pos.x, 0, mob.pos.z);
      updateAnim(mob.anim, dt);
      continue;
    }

    const distPlayer = Math.hypot(player.x - mob.pos.x, player.z - mob.pos.z);

    if (mob.aggro > 0 && distPlayer < mob.aggro) {
      // Perseguição (zombies e chefe)
      mob.wanderTarget = null;
      if (distPlayer < mob.attackRange) {
        turnToward(mob, angleTo(mob.pos.x, mob.pos.z, player.x, player.z), dt);
        if (mob.cooldown <= 0) {
          startAttack(mob);
          mob.group.position.set(mob.pos.x, 0, mob.pos.z);
          updateAnim(mob.anim, dt);
          continue;
        }
      } else {
        mob.mode = 'chase';
        moveMobToward(mob, player.x, player.z, mob.speed, dt, colliders, limit);
        mob.moving = true;
      }
    } else if (mob.patrol) {
      const target = mob.patrol.toB ? mob.patrol.b : mob.patrol.a;
      const done = moveMobToward(mob, target.x, target.z, mob.speed, dt, colliders, limit);
      if (done) mob.patrol.toB = !mob.patrol.toB;
      mob.moving = true;
      mob.mode = 'patrol';
    } else if (mob.aggro > 0 && MOB_SPECS[mob.kind].wander) {
      // Vaguear perto de casa quando o jogador está longe
      mob.mode = 'idle';
      mob.wanderTimer -= dt;
      if (!mob.wanderTarget && mob.wanderTimer <= 0) {
        const ang = mob.rng() * Math.PI * 2;
        const r = 1.5 + mob.rng() * 4;
        mob.wanderTarget = {
          x: Math.max(-limit + 2, Math.min(limit - 2, mob.home.x + Math.sin(ang) * r)),
          z: Math.max(-limit + 2, Math.min(limit - 2, mob.home.z + Math.cos(ang) * r)),
        };
      }
      if (mob.wanderTarget) {
        const done = moveMobToward(mob, mob.wanderTarget.x, mob.wanderTarget.z, mob.speed * 0.55, dt, colliders, limit);
        mob.moving = !done;
        if (done) {
          mob.wanderTarget = null;
          mob.wanderTimer = 1.5 + mob.rng() * 2.5;
        }
      }
    }

    // Animação consoante o estado
    if (!mob.moving) {
      playAnim(mob.anim, 'Idle');
    } else {
      const ts = Math.max(0.6, Math.min(1.6, mob.speed / 2));
      playAnim(mob.anim, 'Walk', { timeScale: ts });
    }

    mob.group.position.set(mob.pos.x, 0, mob.pos.z);
    updateAnim(mob.anim, dt);
  }
}

export function startPlayerAttack(player: PlayerEntity) {
  if (player.attackTimer > 0) return;
  player.attackTimer = 0.45;
  playAnim(player.anim, 'Attack', { once: true, fade: 0.08 });
}
