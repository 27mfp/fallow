import { hasClearPath, moveWithCollision, type RectCollider } from '../collision';
import type { DangerModifiers } from '../atmosphere';
import { playAnim, updateAnim } from './animation';
import { updateHitVisuals } from './mobs';
import { MOB_SPECS, MOB_RADIUS, TURN_SPEED, type Mob } from './types';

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
  mob.strikePending = true;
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
  onHit: (damage: number, source: { x: number; z: number }) => void,
  danger?: DangerModifiers,
  onGroan?: (variant: 'a' | 'b' | 'c' | 'boss') => void,
  playerCrouched = false,
) {
  for (const mob of mobs) {
    if (mob.dead) continue;
    updateHitVisuals(mob, dt);
    mob.moving = false;
    mob.cooldown = Math.max(0, mob.cooldown - dt);
    mob.alertTimer = Math.max(0, mob.alertTimer - dt);

    if (mob.attackTimer > 0) {
      mob.attackTimer -= dt;
      if (mob.strikePending && mob.attackTimer <= 0.30) {
        mob.strikePending = false;
        if (Math.hypot(player.x - mob.pos.x, player.z - mob.pos.z) <= mob.attackRange &&
            hasClearPath(mob.pos, player, colliders)) onHit(MOB_SPECS[mob.kind].damage, { x: mob.pos.x, z: mob.pos.z });
      }
      if (mob.aggro > 0) turnToward(mob, angleTo(mob.pos.x, mob.pos.z, player.x, player.z), dt);
      mob.group.position.set(mob.pos.x, 0, mob.pos.z);
      updateAnim(mob.anim, dt);
      continue;
    }

    const distPlayer = Math.hypot(player.x - mob.pos.x, player.z - mob.pos.z);
    const variant = mob.kind === 'zombie_a' ? 'a' : mob.kind === 'zombie_b' ? 'b'
      : mob.kind === 'zombie_c' ? 'c' : mob.kind === 'boss' ? 'boss' : null;
    const aggro = mob.aggro * (variant ? danger?.zombieAggroMul ?? 1 : 1) * (variant && playerCrouched ? 0.65 : 1);
    const speed = mob.speed * (variant ? danger?.zombieSpeedMul ?? 1 : 1);

    if (aggro > 0 && (distPlayer < aggro || mob.alertTimer > 0)) {
      // Perseguição (zombies e chefe)
      mob.wanderTarget = null;
      if (distPlayer < mob.attackRange && hasClearPath(mob.pos, player, colliders)) {
        turnToward(mob, angleTo(mob.pos.x, mob.pos.z, player.x, player.z), dt);
        if (mob.cooldown <= 0) {
          if (variant) onGroan?.(variant);
          startAttack(mob);
          mob.group.position.set(mob.pos.x, 0, mob.pos.z);
          updateAnim(mob.anim, dt);
          continue;
        }
      } else {
        if (variant && mob.mode !== 'chase') onGroan?.(variant);
        mob.mode = 'chase';
        moveMobToward(mob, player.x, player.z, speed, dt, colliders, limit);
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
        const done = moveMobToward(mob, mob.wanderTarget.x, mob.wanderTarget.z, speed * 0.55, dt, colliders, limit);
        mob.moving = !done;
        if (done) {
          mob.wanderTarget = null;
          mob.wanderTimer = 1.5 + mob.rng() * 2.5;
        }
      }
    }

    // Animação consoante o estado
    if (!mob.moving) {
      mob.mode = 'idle';
      playAnim(mob.anim, 'Idle');
    } else {
      const ts = Math.max(0.6, Math.min(1.6, speed / 2));
      playAnim(mob.anim, 'Walk', { timeScale: ts });
    }

    mob.group.position.set(mob.pos.x, 0, mob.pos.z);
    updateAnim(mob.anim, dt);
  }
}
