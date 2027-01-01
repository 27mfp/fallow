import * as THREE from 'three';
import { audio } from '../audio';
import type { AtmosphereController } from '../atmosphere';
import { moveWithCollision } from '../collision';
import type { Combat } from '../combat';
import {
  PLAYER_RADIUS, animPhase, playAnim, playUpperLoop, stopUpperAnim, updateAnim, updateMobs, updatePlayerPose,
} from '../entities';
import type { Inventory } from '../inventory';
import { updateCamera } from '../scene';
import type { Hud } from '../ui/hud';
import { RESPAWN, type World } from '../world';
import type { ControlState, PointerState } from './input';
import type { Zone } from '../world';
import {
  CROUCH_NATURAL, CROUCH_SPEED, JOG_NATURAL, JOG_SPEED, JUMP_GRAVITY, JUMP_VELOCITY, LOCOMOTION, RUN_NATURAL,
  RUN_SPEED, SPRINT_MIN_HOLD, STAMINA_EXHAUSTED, STAMINA_RECOVERED, STEP_CONTACTS, WALK_NATURAL, WALK_SPEED,
  moveInput, syncWalkPhase,
} from './locomotion';
import type { Vec2 } from './types';

export interface MotionState {
  crouched: boolean;
  grounded: boolean;
  jumpHeight: number;
  jumpVelocity: number;
  landTimer: number;
  exhausted: boolean;
  lastStepPhase: number | null;
  lastStepClip: string | null;
  stepCount: number;
  currentSpeed: number;
  currentTimeScale: number;
  damageTimer: number;
  graceTimer: number;
  saveTimer: number;
}

export function createMotionState(): MotionState {
  return {
    crouched: false, grounded: true, jumpHeight: 0, jumpVelocity: 0, landTimer: 0, exhausted: false,
    lastStepPhase: null, lastStepClip: null, stepCount: 0, currentSpeed: 0, currentTimeScale: 1,
    damageTimer: 0, graceTimer: 0, saveTimer: 0,
  };
}

export interface SimulationDeps {
  getWorld(): World | null;
  pos: Vec2;
  aim: Vec2;
  inventory: Inventory;
  control: ControlState;
  motion: MotionState;
  combat: Combat;
  atmosphere: AtmosphereController;
  hud: Hud;
  playerShadow: THREE.Mesh;
  shadowMaterial: THREE.MeshBasicMaterial;
  cam: { initialized: boolean; yaw: number };
  pointer: PointerState;
  isPaused(): boolean;
  render(): void;
  persist(): void;
  refresh(): void;
  updateHud(dt: number): void;
  toggleInventory(): boolean | void;
  hoverPickupAt(x: number, y: number): void;
  zone?: () => Zone;
  onDeath?: () => void;
}

export function createSimulation(deps: SimulationDeps) {
  const { pos, aim, inventory, control, motion, combat, atmosphere, hud } = deps;

  function updateAtmosphere(dt: number) {
    const world = deps.getWorld();
    atmosphere.update(dt, { ...pos, y: world?.heightAt(pos.x, pos.z) ?? 0 }, aim);
    const danger = atmosphere.getDangerModifiers();
    audio.setAmbience({ rainIntensity: atmosphere.getState().rainIntensity, isNight: danger.isNight });
    world?.setLamps(atmosphere.getLampGlow());
    return danger;
  }

  function toggleCrouch() {
    const world = deps.getWorld();
    if (!world || !motion.grounded) return;
    motion.crouched = !motion.crouched;
    hud.toast(motion.crouched ? 'Crouched' : 'Standing');
    deps.updateHud(0);
    if (deps.isPaused()) deps.render();
  }

  function jump() {
    const world = deps.getWorld();
    if (!world || !motion.grounded || !inventory.vitals.hp || world.player.attackTimer > 0) return;
    motion.crouched = false;
    motion.grounded = false;
    motion.landTimer = 0;
    motion.jumpHeight = 0;
    motion.jumpVelocity = JUMP_VELOCITY;
    stopUpperAnim(world.player.anim, 0.05);
    playAnim(world.player.anim, 'Jump', { once: true, fade: 0.05 });
    if (deps.isPaused()) deps.render();
  }

  function simulate(dt: number) {
    const world = deps.getWorld();
    if (!world) return;
    const player = world.player;
    const { keys } = control;

    const input = moveInput(keys, deps.cam.yaw);
    if (keys.has('shift')) control.shiftHeldTime += dt;
    if (inventory.vitals.stamina <= STAMINA_EXHAUSTED) motion.exhausted = true;
    else if (inventory.vitals.stamina >= STAMINA_RECOVERED) motion.exhausted = false;
    const wantsSprint = keys.has('shift') && !motion.crouched && control.shiftHeldTime >= SPRINT_MIN_HOLD;
    const sprint = wantsSprint && !motion.exhausted && inventory.vitals.energy > 0;
    // Stamina runs out mid-sprint: drops to a jog until recovered (hysteresis prevents flicker).
    const jog = !motion.crouched && !sprint && (control.jogLatch || motion.exhausted || (wantsSprint && !sprint));
    const maxSpeed = (motion.crouched ? CROUCH_SPEED : sprint ? RUN_SPEED : jog ? JOG_SPEED : WALK_SPEED)
      * inventory.speedMultiplier;
    const ox = pos.x, oz = pos.z;
    moveWithCollision(pos, input.x * maxSpeed * dt, input.z * maxSpeed * dt, PLAYER_RADIUS, world.colliders, world.limit);
    const movedDist = Math.hypot(pos.x - ox, pos.z - oz);
    player.moving = movedDist > 1e-4;
    const actualSpeed = dt > 0 ? movedDist / dt : 0;
    motion.currentSpeed = actualSpeed;
    if (input.x || input.z) {
      aim.x = input.x;
      aim.z = input.z;
    }

    if (!motion.grounded) {
      motion.jumpHeight += motion.jumpVelocity * dt;
      motion.jumpVelocity -= JUMP_GRAVITY * dt;
      if (motion.jumpHeight <= 0 && motion.jumpVelocity < 0) {
        motion.jumpHeight = 0;
        motion.jumpVelocity = 0;
        motion.grounded = true;
        motion.landTimer = player.moving ? 0 : 0.50;
        if (motion.landTimer > 0 && player.anim?.actions.has('JumpLand')) {
          playAnim(player.anim, 'JumpLand', { once: true, fade: 0.05, timeScale: 1.5 });
        }
        audio.playFootstep(world.surfaceAt(pos.x, pos.z), 0.28);
      }
    } else if (motion.landTimer > 0) {
      motion.landTimer = player.moving ? 0 : Math.max(0, motion.landTimer - dt);
    }

    const ground = world.heightAt(pos.x, pos.z);
    player.group.position.set(pos.x, ground + motion.jumpHeight, pos.z);
    if (aim.x || aim.z) player.group.rotation.y = Math.atan2(aim.x, aim.z);
    deps.playerShadow.position.set(pos.x, ground + 0.012, pos.z);
    const shrink = Math.max(0.55, 1 - motion.jumpHeight * 0.45);
    deps.playerShadow.scale.set(shrink, shrink, 1);
    deps.shadowMaterial.opacity = 0.28 * Math.max(0.35, 1 - motion.jumpHeight * 0.7);

    const previousAnim = player.anim?.current ?? '';
    const previousPhase = motion.lastStepPhase;
    let animTimeScale = 1;
    if (player.attackTimer > 0) {
      player.attackTimer = Math.max(0, player.attackTimer - dt);
      if (player.attackTimer === 0) {
        stopUpperAnim(player.anim, 0.12);
        player.attackUpperOnly = false;
        player.attackClip = '';
      }
    }
    const attackingFull = player.attackTimer > 0 && !player.attackUpperOnly;
    const attackingUpper = player.attackTimer > 0 && player.attackUpperOnly;
    // With the pistol equipped (UAL characters), the aiming stance replaces Idle and the moving torso.
    const pistol = !motion.crouched && inventory.equipped === 'pistol' && Boolean(player.anim?.actions.has('PistolIdle'));
    if (!pistol && player.anim?.upper === 'PistolIdle') stopUpperAnim(player.anim, 0.12);
    const lowerOnly = attackingUpper || pistol;

    if (attackingFull) {
      // Standing attack: the full-body clip controls torso and legs.
    } else if (!motion.grounded) {
      if (player.anim?.current !== 'Jump') playAnim(player.anim, 'Jump', { once: true, fade: 0.05 });
    } else if (motion.landTimer > 0 && !attackingUpper) {
      if (player.anim?.current !== 'JumpLand' && player.anim?.actions.has('JumpLand')) {
        playAnim(player.anim, 'JumpLand', { once: true, fade: 0.05, timeScale: 1.5 });
      }
      animTimeScale = 1.5;
    } else if (motion.crouched) {
      if (player.moving) {
        animTimeScale = Math.max(0.5, Math.min(2.2, actualSpeed / CROUCH_NATURAL));
        playAnim(player.anim, 'CrouchWalk', { timeScale: animTimeScale, lowerOnly: attackingUpper });
        if (LOCOMOTION.has(previousAnim) && previousPhase !== null) syncWalkPhase(player.anim, 'CrouchWalk', previousPhase);
      } else {
        playAnim(player.anim, 'CrouchIdle', { lowerOnly: attackingUpper });
      }
    } else if (player.moving && sprint) {
      animTimeScale = Math.max(0.6, Math.min(2.4, actualSpeed / RUN_NATURAL));
      playAnim(player.anim, 'Run', { timeScale: animTimeScale, lowerOnly });
      if (LOCOMOTION.has(previousAnim) && previousPhase !== null) syncWalkPhase(player.anim, 'Run', previousPhase);
    } else if (player.moving && jog) {
      animTimeScale = Math.max(0.6, Math.min(2.2, actualSpeed / JOG_NATURAL));
      playAnim(player.anim, 'Jog', { timeScale: animTimeScale, lowerOnly });
      if (LOCOMOTION.has(previousAnim) && previousPhase !== null) syncWalkPhase(player.anim, 'Jog', previousPhase);
    } else if (player.moving) {
      animTimeScale = Math.max(0.4, Math.min(2.6, actualSpeed / WALK_NATURAL));
      playAnim(player.anim, 'Walk', { timeScale: animTimeScale, lowerOnly });
      if (LOCOMOTION.has(previousAnim) && previousPhase !== null) syncWalkPhase(player.anim, 'Walk', previousPhase);
    } else if (pistol) {
      playAnim(player.anim, 'PistolIdle', { lowerOnly: attackingUpper });
    } else {
      playAnim(player.anim, 'Idle', { lowerOnly: attackingUpper });
    }
    if (pistol && player.moving && !attackingUpper && motion.grounded && motion.landTimer <= 0) {
      playUpperLoop(player.anim, 'PistolIdle', { timeScale: 1 });
    }
    motion.currentTimeScale = animTimeScale;
    updateAnim(player.anim, dt);
    updatePlayerPose(player, dt);

    const stepClip = !motion.grounded || attackingFull || !player.moving ? null
      : motion.crouched ? 'CrouchWalk' : sprint ? 'Run' : jog ? 'Jog' : 'Walk';
    const phase = stepClip ? animPhase(player.anim, stepClip) : null;
    if (phase === null || !stepClip) {
      motion.lastStepPhase = null;
      motion.lastStepClip = null;
    } else {
      if (motion.lastStepClip !== stepClip) {
        motion.lastStepClip = stepClip;
        motion.lastStepPhase = null;
      }
      if (motion.lastStepPhase !== null) {
        const wrapped = phase < motion.lastStepPhase;
        for (const contact of STEP_CONTACTS[stepClip]) {
          const crossed = (motion.lastStepPhase < phase && contact > motion.lastStepPhase && contact <= phase) ||
            (wrapped && (contact > motion.lastStepPhase || contact <= phase));
          if (crossed) {
            motion.stepCount++;
            audio.playFootstep(world.surfaceAt(pos.x, pos.z), motion.crouched ? 0.18 : sprint ? 0.38 : jog ? 0.34 : 0.32);
          }
        }
      }
      motion.lastStepPhase = phase;
    }

    combat.update(dt);
    motion.damageTimer = Math.max(0, motion.damageTimer - dt);
    motion.graceTimer = Math.max(0, motion.graceTimer - dt);
    inventory.tick(dt, sprint && player.moving, !player.attackTimer);
    const danger = updateAtmosphere(dt);
    updateMobs(dt, world.mobs, pos, world.colliders, world.limit, (damage, source) => {
      if (motion.graceTimer > 0 || !inventory.vitals.hp) return;
      inventory.changeVital('hp', -damage * (1 - inventory.armor));
      const dx = source.x - pos.x, dz = source.z - pos.z;
      const length = Math.hypot(dx, dz) || 1;
      const fx = -Math.sin(deps.cam.yaw), fz = -Math.cos(deps.cam.yaw);
      const rx = -fz, rz = fx;
      const angle = Math.atan2((dx * rx + dz * rz) / length, (dx * fx + dz * fz) / length);
      hud.damageFrom(angle);
      audio.playPlayerHurt();
      motion.damageTimer = 0.4;
      motion.graceTimer = 0.45;
      if (inventory.vitals.hp > 0) deps.persist();
    }, danger, variant => audio.playZombieGroan(variant), motion.crouched);
    for (const mob of world.mobs) mob.group.position.y = world.heightAt(mob.pos.x, mob.pos.z);
    if (inventory.vitals.hp <= 0) {
      if (deps.zone?.() === 'raid') {
        inventory.respawn();
        deps.onDeath?.();
        return;
      }
      const { stacks, ammo } = inventory.respawn();
      if (stacks.length || ammo) world.pickups.spawn({ ...pos, stacks, ammo, bag: true }, { fallback: pos });
      Object.assign(pos, RESPAWN);
      motion.crouched = false;
      motion.grounded = true;
      motion.jumpHeight = 0;
      motion.jumpVelocity = 0;
      motion.lastStepPhase = null;
      motion.lastStepClip = null;
      player.group.position.set(pos.x, world.heightAt(pos.x, pos.z), pos.z);
      player.attackTimer = 0;
      deps.cam.initialized = false;
      motion.graceTimer = 2;
      if (hud.isOpen) deps.toggleInventory();
      hud.toast('You are back at the hideout. Recover the bag where you died.');
      deps.refresh();
    }
    deps.updateHud(dt);
    motion.saveTimer += dt;
    if (motion.saveTimer >= 2) deps.persist();
    world.updateCutaway(pos.x, pos.z);
    updateCamera(pos.x, pos.z, dt);
    if (deps.pointer.inside) deps.hoverPickupAt(deps.pointer.x, deps.pointer.y);
  }

  return { simulate, updateAtmosphere, toggleCrouch, jump };
}
