import type { AnimSet } from '../entities';
import type { Vec2 } from './types';

export const STAMINA_EXHAUSTED = 8;
export const STAMINA_RECOVERED = 25;

// Speeds aligned with the strides measured in the CC0 Quaternius clips:
// ~1.39 m per Walk cycle (32f, 1.04 m/s natural), ~2.55 m for Jog (22f), ~2.65 m for Run (16f)
// and ~1.18 m for CrouchWalk (48f). The timeScale comes from the actual speed so the feet do not slide.
export const WALK_SPEED = 1.4;
export const JOG_SPEED = 2.8;
export const RUN_SPEED = 4.34;
export const CROUCH_SPEED = 0.90;
export const WALK_CYCLE = 1.388;
export const JOG_CYCLE = 2.55;
export const RUN_CYCLE = 2.65;
export const CROUCH_CYCLE = 1.18;
export const WALK_CLIP = 32 / 24;
export const JOG_CLIP = 22 / 24;
export const RUN_CLIP = 16 / 24;
export const CROUCH_CLIP = 48 / 24;
export const WALK_NATURAL = WALK_CYCLE / WALK_CLIP;
export const JOG_NATURAL = JOG_CYCLE / JOG_CLIP;
export const RUN_NATURAL = RUN_CYCLE / RUN_CLIP;
export const CROUCH_NATURAL = CROUCH_CYCLE / CROUCH_CLIP;
export const STEP_CONTACTS: Record<string, readonly number[]> = {
  Walk: [0.125, 0.625], Jog: [0.09, 0.59], Run: [0.06, 0.56], CrouchWalk: [0.08, 0.58],
};
export const LOCOMOTION = new Set(['Walk', 'Jog', 'Run', 'CrouchWalk']);
export const JUMP_VELOCITY = 4.2;
export const JUMP_GRAVITY = 12;
export const SPRINT_MIN_HOLD = 0.25;

/** WASD relative to the fixed camera: W is always "up on screen". */
export function moveInput(keys: ReadonlySet<string>, yaw: number): Vec2 {
  const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
  const rx = -fz, rz = fx;
  let mx = 0, mz = 0;
  if (keys.has('w')) { mx += fx; mz += fz; }
  if (keys.has('s')) { mx -= fx; mz -= fz; }
  if (keys.has('d')) { mx += rx; mz += rz; }
  if (keys.has('a')) { mx -= rx; mz -= rz; }
  const len = Math.hypot(mx, mz);
  return len > 0 ? { x: mx / len, z: mz / len } : { x: 0, z: 0 };
}

export function syncWalkPhase(set: AnimSet | null, name: string, phase: number) {
  const action = (set?.usingLower ? set.lowerActions.get(name) : set?.actions.get(name)) ?? set?.actions.get(name);
  if (!action) return;
  const duration = action.getClip().duration;
  if (duration > 0) action.time = Math.max(0, Math.min(0.9999, phase)) * duration;
}
