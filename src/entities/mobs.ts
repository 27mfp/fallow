import * as THREE from 'three';
import { ModelAsset, instantiate } from '../assets';
import { camera } from '../scene';
import { moveWithCollision, type RectCollider } from '../collision';
import { createAnimSet, playAnim } from './animation';
import { MOB_SPECS, MOB_RADIUS, type Mob, type MobKind } from './types';

function makeRng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

const BAR_GEOMETRY = new THREE.PlaneGeometry(1, 1);
const BAR_BG = new THREE.MeshBasicMaterial({ color: 0x24262a });
const BAR_FG = new THREE.MeshBasicMaterial({ color: 0xd27566 });

function createHealthBar(group: THREE.Group, height: number) {
  const bar = new THREE.Group();
  const background = new THREE.Mesh(BAR_GEOMETRY, BAR_BG);
  background.scale.set(0.86, 0.12, 1);
  const fill = new THREE.Mesh(BAR_GEOMETRY, BAR_FG);
  fill.position.z = 0.012;
  fill.scale.set(0.8, 0.065, 1);
  bar.add(background, fill);
  bar.visible = false;
  bar.position.y = height + 0.21;
  group.add(bar);
  return { bar, fill };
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
  const height = new THREE.Box3().setFromObject(group).max.y;
  const { bar, fill } = spec.hp ? createHealthBar(group, height) : { bar: null, fill: null };
  const mob: Mob = {
    kind, group, pos: { x, z }, home: { x, z }, facing, anim,
    speed: spec.speed, aggro: spec.aggro, attackRange: spec.attackRange,
    cooldownMax: spec.cooldown, cooldown: 0, attackTimer: 0, alertTimer: 0,
    wanderTarget: null, wanderTimer: 0, patrol: null, moving: false,
    mode: spec.wander ? 'idle' : kind === 'raider' ? 'patrol' : 'idle',
    rng: makeRng(seed), hp: spec.hp, maxHp: spec.hp,
    dead: false, hitFlashTimer: 0, strikePending: false,
    healthBar: bar, healthFill: fill, hitMaterials: [],
  };
  if (kind === 'raider') {
    mob.patrol = { a: { x, z }, b: { x, z: z + 4.5 }, toB: true };
  }
  return mob;
}

export function hurtMob(
  mob: Mob, damage: number, direction: { x: number; z: number }, knockback: number,
  colliders: RectCollider[], limit: number,
) {
  if (mob.dead || !mob.maxHp) return false;
  mob.hp = Math.max(0, mob.hp - damage);
  if (!mob.hp) {
    mob.dead = true;
    mob.mode = 'dead';
    mob.group.removeFromParent();
    mob.anim?.mixer.stopAllAction();
    for (const { material } of mob.hitMaterials) material.dispose();
    return true;
  }
  if (!mob.hitMaterials.length) {
    const materials = new Map<THREE.Material, THREE.MeshStandardMaterial>();
    mob.group.traverse(object => {
      if (!(object instanceof THREE.Mesh)) return;
      const clone = (material: THREE.Material) => {
        if (!(material instanceof THREE.MeshStandardMaterial)) return material;
        const existing = materials.get(material);
        if (existing) return existing;
        const cloned = material.clone();
        materials.set(material, cloned);
        mob.hitMaterials.push({ material: cloned, emissive: cloned.emissive.clone() });
        return cloned;
      };
      object.material = Array.isArray(object.material) ? object.material.map(clone) : clone(object.material);
    });
  }
  mob.hitFlashTimer = 0.18;
  for (const { material } of mob.hitMaterials) material.emissive.setHex(0x9b2218);
  moveWithCollision(mob.pos, direction.x * knockback, direction.z * knockback, MOB_RADIUS, colliders, limit);
  mob.group.position.set(mob.pos.x, 0, mob.pos.z);
  if (mob.healthBar && mob.healthFill) {
    mob.healthBar.visible = true;
    mob.healthFill.scale.x = 0.8 * mob.hp / mob.maxHp;
    mob.healthFill.position.x = (mob.healthFill.scale.x - 0.8) / 2;
  }
  return false;
}

export function updateHitVisuals(mob: Mob, dt: number) {
  if (mob.hitFlashTimer > 0) {
    mob.hitFlashTimer = Math.max(0, mob.hitFlashTimer - dt);
    if (!mob.hitFlashTimer) {
      for (const { material, emissive } of mob.hitMaterials) material.emissive.copy(emissive);
    }
  }
  if (mob.healthBar?.visible) {
    mob.healthBar.quaternion.copy(mob.group.quaternion).invert().multiply(camera.quaternion);
  }
}
