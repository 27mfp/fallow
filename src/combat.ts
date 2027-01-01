import * as THREE from 'three';
import { hasClearPath, rayColliderDistance } from './collision';
import { hurtMob, startPlayerAttack, type Mob } from './entities';
import { type Inventory, type Stack } from './inventory';
import { audio } from './audio';
import type { SkillId } from './skills';
import { ITEMS, type ItemId, type WeaponDef } from './items';
import { scene } from './scene';
import { effectiveRange, gunshotNoise, shotSpread } from './weaponMods';
import { WORLD_LIMIT, type World } from './world';

type Point = { x: number; z: number };
type RangedWeapon = Extract<WeaponDef, { kind: 'ranged' }>;

export const FISTS: WeaponDef = { kind: 'melee', damage: 15, range: 1.5, cooldown: 0.5, arcDeg: 90 };
const TRACER = new THREE.MeshBasicMaterial({ color: 0xffdf8f });
const FLASH = new THREE.MeshBasicMaterial({ color: 0xffbc60 });
const TRACE_GEOMETRY = new THREE.CylinderGeometry(0.018, 0.018, 1, 5);
const FLASH_GEOMETRY = new THREE.OctahedronGeometry(0.115);
const UP = new THREE.Vector3(0, 1, 0);
const ZOMBIE_ALERT_SECONDS = 6;

function isZombie(kind: Mob['kind']) {
  return kind === 'zombie_a' || kind === 'zombie_b' || kind === 'zombie_c' || kind === 'boss';
}

const MOB_LOOT: Partial<Record<Mob['kind'], Stack>> = {
  zombie_a: { id: 'cloth_rags', quantity: 2 },
  zombie_b: { id: 'scrap_parts', quantity: 3 },
  zombie_c: { id: 'bandage', quantity: 1 },
  boss: { id: 'medkit', quantity: 2 },
  raider: { id: 'ammo_box', quantity: 2 },
};

export class Combat {
  private cooldown = 0;
  private effects: { object: THREE.Object3D; time: number }[] = [];
  private pending: { delay: number; run: () => void }[] = [];
  private spreadSeed = 1;

  update(dt: number) {
    this.cooldown = Math.max(0, this.cooldown - dt);
    const due: (() => void)[] = [];
    this.pending = this.pending.filter(shot => {
      shot.delay -= dt;
      if (shot.delay > 0) return true;
      due.push(shot.run);
      return false;
    });
    for (const run of due) run();
    this.effects = this.effects.filter(effect => {
      effect.time -= dt;
      if (effect.time > 0) return true;
      effect.object.removeFromParent();
      return false;
    });
  }

  attack(world: World, inventory: Inventory, pos: Point, aim: Point, toast: (message: string) => void,
    reward: (id: SkillId, xp: number) => void,
  ) {
    if (this.cooldown > 0) return false;
    const equipped = inventory.equipped;
    const weapon = (equipped && ITEMS[equipped].weapon) || FISTS;
    const stamina = weapon.kind === 'ranged' ? 3 : equipped === 'melee_axe' ? 18 : 12;
    if (inventory.vitals.stamina < stamina) {
      toast('Sem stamina para atacar.');
      return false;
    }
    if (weapon.kind === 'ranged' && inventory.ammo < weapon.ammoCost) {
      this.cooldown = 0.2;
      audio.playDryFire();
      toast('Sem balas · [R] Abrir caixa de munições.');
      return false;
    }

    this.cooldown = weapon.cooldown;
    inventory.changeVital('stamina', -stamina);
    world.player.group.position.set(pos.x, world.heightAt(pos.x, pos.z), pos.z);
    const angle = Math.atan2(aim.x, aim.z);
    world.player.group.rotation.y = angle;
    const pistolClip = equipped === 'pistol' && world.player.anim?.actions.has('PistolShoot');
    const attackClip = weapon.kind === 'ranged'
      ? (equipped === 'shotgun' ? 'AttackShotgun' : pistolClip ? 'PistolShoot' : 'AttackShoot')
      : (equipped === 'knife' ? 'AttackStab' : 'Attack');
    const shoulderedClip = attackClip === 'AttackShoot' || attackClip === 'PistolShoot';
    const alreadyShouldered = shoulderedClip
      && world.player.attackTimer > 0
      && world.player.attackClip === attackClip;
    const animDuration = alreadyShouldered ? 0.62
      : attackClip === 'AttackShotgun' ? 1.05
        : attackClip === 'AttackShoot' ? 0.85
          : attackClip === 'PistolShoot' ? 0.62
            : attackClip === 'AttackStab' ? 0.65 : 0.78;
    // Em movimento, aplica o ataque só na camada superior para o personagem não patinar.
    startPlayerAttack(world.player, animDuration, attackClip, {
      upperOnly: world.player.moving,
      startTime: alreadyShouldered ? (attackClip === 'PistolShoot' ? 5 / 24 : 7 / 24) : undefined,
    });

    if (weapon.kind === 'melee') {
      audio.playMeleeSwing(equipped === 'melee_axe' || equipped === 'barbed_bat');
      const origin = { x: pos.x, z: pos.z };
      const direction = { x: aim.x, z: aim.z };
      this.pending.push({
        delay: equipped === 'knife' ? 0.20 : 0.22,
        run: () => {
          const hits = new Map<Mob, number>();
          const minDot = Math.cos(weapon.arcDeg * Math.PI / 360);
          for (const mob of world.mobs) {
            if (!mob.maxHp || mob.dead) continue;
            const x = mob.pos.x - origin.x, z = mob.pos.z - origin.z;
            const distance = Math.hypot(x, z);
            if (distance > weapon.range || x * direction.x + z * direction.z < distance * minDot) continue;
            if (hasClearPath(origin, mob.pos, world.colliders)) hits.set(mob, weapon.damage);
          }
          if (hits.size) {
            audio.playMeleeHit();
            reward('melee', 5 + hits.size * 3);
          } else if (rayColliderDistance(origin, direction, weapon.range, world.colliders) < weapon.range) {
            audio.playMeleeHit(false);
          }
          this.applyHits(world, hits, direction, 0.38, toast, origin);
        },
      });
      return true;
    }

    inventory.ammo -= weapon.ammoCost;
    const origin = { x: pos.x, z: pos.z };
    const direction = { x: aim.x, z: aim.z };
    const firearm = equipped!;
    const mods = inventory.installedMods(firearm);
    const stats = {
      range: effectiveRange(weapon, mods),
      spread: shotSpread(firearm, weapon, mods),
      noise: gunshotNoise(firearm, mods),
    };
    this.pending.push({
      delay: alreadyShouldered ? 0.04 : (equipped === 'shotgun' ? 0.28 : 0.22),
      run: () => this.fireRanged(world, equipped, weapon, origin, direction, angle, toast, reward, stats),
    });
    return true;
  }

  private fireRanged(
    world: World, equipped: ItemId | null, weapon: RangedWeapon, pos: Point, aim: Point, angle: number,
    toast: (message: string) => void, reward: (id: SkillId, xp: number) => void,
    stats: { range: number; spread: number; noise: number },
  ) {
    if (equipped === 'pistol' || equipped === 'rifle' || equipped === 'shotgun') audio.playGunshot(equipped);
    this.alertZombies(world, pos, stats.noise);
    const muzzle = new THREE.Vector3(pos.x, 1, pos.z);
    world.player.muzzle?.getWorldPosition(muzzle);
    const flash = new THREE.Mesh(FLASH_GEOMETRY, FLASH);
    flash.position.copy(muzzle);
    this.addEffect(flash, 0.095);
    const hits = new Map<Mob, number>();
    const pellets = weapon.pellets ?? 1;
    const baseAngle = angle + (this.nextSpread() * 2 - 1) * stats.spread;
    for (let i = 0; i < pellets; i++) {
      const shotAngle = baseAngle + (i - (pellets - 1) / 2) * (pellets > 1 ? stats.spread : 0);
      const direction = { x: Math.sin(shotAngle), z: Math.cos(shotAngle) };
      let distance = rayColliderDistance(pos, direction, stats.range, world.colliders);
      let hit: Mob | null = null;
      for (const target of world.mobs) {
        if (!target.maxHp || target.dead) continue;
        const entry = mobDistance(pos, direction, target);
        if (entry >= distance) continue;
        distance = entry;
        hit = target;
      }
      if (hit) hits.set(hit, (hits.get(hit) ?? 0) + weapon.damage);
      this.trace(muzzle, new THREE.Vector3(pos.x + direction.x * distance, muzzle.y, pos.z + direction.z * distance));
    }
    if (hits.size) reward(equipped === 'pistol' ? 'pistols' : 'rifles', 5 + hits.size * 3);
    this.applyHits(world, hits, aim, 0.14, toast, pos);
  }

  private alertZombies(world: World, pos: Point, radius: number) {
    for (const mob of world.mobs) {
      if (mob.dead || !mob.maxHp || !isZombie(mob.kind)) continue;
      if (Math.hypot(mob.pos.x - pos.x, mob.pos.z - pos.z) > radius) continue;
      mob.alertTimer = Math.max(mob.alertTimer, ZOMBIE_ALERT_SECONDS);
    }
  }

  private nextSpread() {
    this.spreadSeed = (this.spreadSeed * 1664525 + 1013904223) >>> 0;
    return this.spreadSeed / 4294967296;
  }

  private applyHits(
    world: World, hits: Map<Mob, number>, aim: Point, knockback: number,
    toast: (message: string) => void, pos: Point,
  ) {
    for (const [mob, damage] of hits) {
      const dead = hurtMob(mob, damage, aim, knockback, world.colliders, WORLD_LIMIT);
      if (dead) {
        const drop = MOB_LOOT[mob.kind];
        if (drop) world.pickups.spawn({ ...mob.pos, stacks: [{ ...drop }] }, { fallback: pos });
        toast(mob.kind === 'raider' ? 'Saqueador abatido.' : 'Infetado abatido.');
      }
    }
  }

  private addEffect(object: THREE.Object3D, time: number) {
    scene.add(object);
    this.effects.push({ object, time });
  }

  private trace(from: THREE.Vector3, to: THREE.Vector3) {
    const delta = to.clone().sub(from);
    const length = delta.length();
    if (length < 0.08) return;
    if (length > 8) from = to.clone().addScaledVector(delta, -8 / length);
    const trace = new THREE.Mesh(TRACE_GEOMETRY, TRACER);
    trace.position.copy(from).lerp(to, 0.5);
    trace.quaternion.setFromUnitVectors(UP, delta.normalize());
    trace.scale.y = Math.min(length, 8);
    this.addEffect(trace, 0.095);
  }
}

function mobDistance(origin: Point, direction: Point, mob: Mob) {
  const x = mob.pos.x - origin.x, z = mob.pos.z - origin.z;
  const along = x * direction.x + z * direction.z;
  const side = x * direction.z - z * direction.x;
  const radius = mob.kind === 'boss' || mob.kind === 'zombie_b' ? 0.55 : 0.42;
  if (along < -radius || Math.abs(side) > radius) return Infinity;
  const halfChord = Math.sqrt(radius * radius - side * side);
  return along + halfChord >= 0 ? Math.max(0, along - halfChord) : Infinity;
}
