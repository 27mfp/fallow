import * as THREE from 'three';
import { ModelAsset, instantiate } from './assets';
import { camera } from './scene';
import type { DangerModifiers } from './atmosphere';
import { RectCollider, hasClearPath, moveWithCollision } from './collision';
import type { Inventory } from './inventory';
import type { BodySlot, ItemId } from './items';
import { applyHandGrip, configureGripNode } from './handGrips';
import { applyHandPose, createHandPoseRig, type HandPoseRig } from './handPose';

// --- Animações (clips glTF: Idle, Walk, Run, Attack, AttackStab, AttackShoot, AttackShotgun, CrouchIdle, CrouchWalk, Jump, JumpLand) ---

const UPPER_BONES = new Set([
  'Spine', 'Chest', 'Head',
  'UpperArmL', 'UpperArm.L', 'ForearmL', 'Forearm.L', 'HandL', 'Hand.L',
  'UpperArmR', 'UpperArm.R', 'ForearmR', 'Forearm.R', 'HandR', 'Hand.R',
  'ArmR', 'Arm.R',
]);
const ATTACK_CLIPS = new Set(['Attack', 'AttackStab', 'AttackShoot', 'AttackShotgun', 'PistolShoot']);
const UPPER_LOOP_CLIPS = new Set(['PistolIdle']);
const BASE_LAYER_CLIPS = new Set(['Idle', 'Walk', 'Jog', 'Run', 'CrouchIdle', 'CrouchWalk', 'PistolIdle']);

function trackBoneName(trackName: string): string {
  const dot = trackName.lastIndexOf('.');
  return dot > 0 ? trackName.slice(0, dot) : trackName;
}

function filterClip(clip: THREE.AnimationClip, suffix: string, keepUpper: boolean): THREE.AnimationClip {
  const tracks = clip.tracks.filter(t => UPPER_BONES.has(trackBoneName(t.name)) === keepUpper);
  return new THREE.AnimationClip(`${clip.name}_${suffix}`, clip.duration, tracks);
}

export interface AnimSet {
  mixer: THREE.AnimationMixer;
  actions: Map<string, THREE.AnimationAction>;
  lowerActions: Map<string, THREE.AnimationAction>;
  upperActions: Map<string, THREE.AnimationAction>;
  current: string;
  upper: string;
  usingLower: boolean;
}

export function createAnimSet(root: THREE.Object3D, clips: THREE.AnimationClip[]): AnimSet | null {
  if (!clips.length) return null;
  const mixer = new THREE.AnimationMixer(root);
  const actions = new Map<string, THREE.AnimationAction>();
  const lowerActions = new Map<string, THREE.AnimationAction>();
  const upperActions = new Map<string, THREE.AnimationAction>();
  for (const clip of clips) {
    actions.set(clip.name, mixer.clipAction(clip));
    if (BASE_LAYER_CLIPS.has(clip.name)) {
      lowerActions.set(clip.name, mixer.clipAction(filterClip(clip, 'lower', false)));
    }
    if (ATTACK_CLIPS.has(clip.name) || UPPER_LOOP_CLIPS.has(clip.name)) {
      upperActions.set(clip.name, mixer.clipAction(filterClip(clip, 'upper', true)));
    }
  }
  return { mixer, actions, lowerActions, upperActions, current: '', upper: '', usingLower: false };
}

export function playAnim(
  set: AnimSet | null,
  name: string,
  opts: { once?: boolean; fade?: number; timeScale?: number; startTime?: number; lowerOnly?: boolean } = {},
) {
  if (!set) return;
  const wantLower = Boolean(opts.lowerOnly && set.lowerActions.has(name));
  const pool = wantLower ? set.lowerActions : set.actions;
  const action = pool.get(name);
  if (!action) return;
  if (set.current === name && set.usingLower === wantLower && !opts.once && opts.startTime === undefined) {
    action.setEffectiveTimeScale(opts.timeScale ?? 1);
    return;
  }
  const fade = opts.fade ?? 0.14;
  // Preserva fase das pernas ao alternar entre corpo inteiro e camada inferior do mesmo clip.
  const prevSame = set.current === name
    ? (set.usingLower ? set.lowerActions.get(name) : set.actions.get(name))
    : undefined;
  for (const map of [set.actions, set.lowerActions]) {
    for (const a of map.values()) {
      if (a !== action && a.isRunning()) a.fadeOut(fade);
    }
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
  if (opts.startTime !== undefined) action.time = opts.startTime;
  else if (prevSame) action.time = prevSame.time;
  action.fadeIn(fade).play();
  set.current = name;
  set.usingLower = wantLower;
}

/** Reproduz um clip de ataque apenas na camada superior (tronco + braços) para atacar em movimento sem patinar. */
export function playUpperAnim(
  set: AnimSet | null,
  name: string,
  opts: { fade?: number; timeScale?: number; startTime?: number } = {},
) {
  if (!set) return;
  const action = set.upperActions.get(name);
  if (!action) return;
  const fade = opts.fade ?? 0.08;
  for (const a of set.upperActions.values()) {
    if (a !== action && a.isRunning()) a.fadeOut(fade);
  }
  action.reset();
  action.setEffectiveTimeScale(opts.timeScale ?? 1);
  action.setLoop(THREE.LoopOnce, 1);
  action.clampWhenFinished = true;
  if (opts.startTime !== undefined) action.time = opts.startTime;
  action.fadeIn(fade).play();
  set.upper = name;
}

/** Reproduz um clip em loop apenas na camada superior (ex.: postura de pistola em movimento). */
export function playUpperLoop(
  set: AnimSet | null,
  name: string,
  opts: { fade?: number; timeScale?: number } = {},
) {
  if (!set) return;
  const action = set.upperActions.get(name);
  if (!action) return;
  if (set.upper === name && action.isRunning()) {
    action.setEffectiveTimeScale(opts.timeScale ?? 1);
    return;
  }
  const fade = opts.fade ?? 0.12;
  for (const a of set.upperActions.values()) {
    if (a !== action && a.isRunning()) a.fadeOut(fade);
  }
  action.reset();
  action.setEffectiveTimeScale(opts.timeScale ?? 1);
  action.setLoop(THREE.LoopRepeat, Infinity);
  action.clampWhenFinished = false;
  action.fadeIn(fade).play();
  set.upper = name;
}

export function stopUpperAnim(set: AnimSet | null, fade = 0.12) {
  if (!set || !set.upper) return;
  for (const a of set.upperActions.values()) {
    if (a.isRunning()) a.fadeOut(fade);
  }
  set.upper = '';
}

export function updateAnim(set: AnimSet | null, dt: number) {
  if (set) set.mixer.update(dt);
}

/** Fase normalizada [0, 1) do clip em curso, usada para disparar passos no contacto do pé. */
export function animPhase(set: AnimSet | null, name: string): number | null {
  const action = (set?.usingLower ? set.lowerActions.get(name) : set?.actions.get(name)) ?? set?.actions.get(name);
  if (!action) return null;
  const duration = action.getClip().duration;
  if (!(duration > 0)) return null;
  return (((action.time % duration) + duration) % duration) / duration;
}

// --- Personagens e mobs ---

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

const MOB_SPECS: Record<MobKind, MobSpec> = {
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
const MOB_RADIUS = 0.38;
const TURN_SPEED = 10;

function makeRng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

const BASE_NODES = ['body_head', 'body_torso', 'body_arms', 'body_legs'];

/** Nó dos modelos modulares que corresponde a cada peça vestida. */
const GARMENT_NODES: Partial<Record<ItemId, string>> = {
  beanie: 'head_beanie', cap: 'head_cap', boonie_hat: 'head_hat',
  sunglasses: 'face_sunglasses', balaclava: 'face_mask',
  tshirt: 'top_tshirt', tactical_jacket: 'top_jacket',
  chest_rig: 'vest_rig', armor_vest: 'vest_armor',
  belt: 'waist_belt', tactical_pouch: 'waist_pouch',
  jeans: 'pants_jeans', police_pants: 'pants_police',
  sneakers: 'shoes_sneakers', boots: 'shoes_boots',
  small_bag: 'bag_small', backpack: 'bag_medium', large_backpack: 'bag_large',
};

/** Todos os nós alternáveis. O casaco comprido ainda não tem item. */
const OUTFIT_NODES = new Set([
  ...BASE_NODES, 'underwear', 'hair_default', 'top_coat', 'waist_holster', ...Object.values(GARMENT_NODES),
]);

function showNodes(group: THREE.Group, visible: ReadonlySet<string>) {
  group.traverse(node => {
    if (OUTFIT_NODES.has(node.name)) node.visible = visible.has(node.name);
  });
}

/** Mostra no modelo a roupa vestida no inventário. */
export function syncPlayerAppearance(player: PlayerEntity, inventory: Inventory, gender: Gender) {
  const worn = (slot: BodySlot) => inventory.equippedClothing(slot);
  const visible = new Set(BASE_NODES);
  for (const id of inventory.wornItems()) {
    const node = GARMENT_NODES[id];
    if (node) visible.add(node);
  }
  // No modelo feminino a peça inclui o top.
  if (!worn('legs') || (gender === 'female' && !worn('torso'))) visible.add('underwear');
  if (!worn('head') && worn('face') !== 'balaclava') visible.add('hair_default');
  // Com a arma na mão, o coldre fica vazio.
  if (inventory.stackAt({ container: 'holster', index: 0 }) && inventory.handsRef()?.container !== 'holster') {
    visible.add('waist_holster');
  }
  showNodes(player.group, visible);
}

export function visibleOutfit(player: PlayerEntity) {
  const nodes: string[] = [];
  player.group.traverse(node => { if (OUTFIT_NODES.has(node.name) && node.visible) nodes.push(node.name); });
  return nodes.sort();
}

export function createPlayer(asset: ModelAsset): PlayerEntity {
  const group = instantiate(asset);
  showNodes(group, new Set([...BASE_NODES, 'underwear', 'hair_default']));
  const anim = createAnimSet(group, asset.animations);
  playAnim(anim, 'Idle');
  const grip = new THREE.Group();
  const arm = group.getObjectByName('ArmR') ?? group.getObjectByName('Arm.R');
  if (arm) {
    configureGripNode(grip);
    arm.add(grip);
  } else {
    grip.position.set(0.28, 0.83, 0);
    group.add(grip);
  }
  return {
    group, anim, grip, muzzle: null, handPose: createHandPoseRig(group), equippedModel: null,
    attackTimer: 0, attackClip: '', attackUpperOnly: false, moving: false,
  };
}

/** Força o `AnimationMixer` a reescrever os ossos no instante atual (mesmo em pausa ou com `dt = 0`). */
function refreshAnimPose(set: AnimSet | null) {
  if (!set) return;
  const act = (set.usingLower ? set.lowerActions.get(set.current) : set.actions.get(set.current))
    ?? set.actions.get(set.current);
  if (!act) return;
  const t = act.time;
  const wasPaused = act.paused;
  act.paused = false;
  set.mixer.update(t > 1e-4 ? -1e-6 : 1e-6);
  act.time = t;
  set.mixer.update(0);
  act.paused = wasPaused;
}

/** Aplica a postura de mãos (duas mãos em armas longas/pesadas e carga) sobre o fotograma atual do mixer. */
export function updatePlayerPose(player: PlayerEntity, dt = 0) {
  const anim = player.anim;
  if (!anim || !player.handPose || !player.equippedModel) return;
  const activeClip = anim.upper || anim.current;
  const action = anim.upper
    ? anim.upperActions.get(anim.upper)
    : (anim.usingLower ? anim.lowerActions.get(anim.current) : anim.actions.get(anim.current));
  const clip = action?.getClip();
  const duration = clip?.duration ?? 0;
  const time = action && duration > 0 ? (((action.time % duration) + duration) % duration) : 0;
  applyHandPose(player.handPose, player.grip, player.equippedModel, activeClip, time, dt, duration, anim.current);
}

/** Troca o corpo sem perder a posição, a animação em curso ou a arma. A roupa é reposta por `syncPlayerAppearance`. */
export function replacePlayerModel(player: PlayerEntity, asset: ModelAsset) {
  const { group, grip, anim } = player;
  const next = createPlayer(asset);
  next.group.position.copy(group.position);
  // Copiar os ângulos e não o quaternião: o jogo só altera `rotation.y`.
  next.group.rotation.copy(group.rotation);
  for (const child of [...grip.children]) next.grip.add(child);

  const from = anim?.actions.get(anim.current);
  const to = anim && next.anim?.actions.get(anim.current);
  if (from && to) {
    next.anim!.mixer.stopAllAction();
    to.reset();
    to.setLoop(from.loop, from.repetitions);
    to.clampWhenFinished = from.clampWhenFinished;
    to.setEffectiveTimeScale(from.getEffectiveTimeScale());
    to.play();
    to.time = from.time;
    to.paused = from.paused;
    next.anim!.current = anim.current;
    next.anim!.mixer.update(0);
  }

  group.parent?.add(next.group);
  group.removeFromParent();
  anim?.mixer.stopAllAction();
  group.traverse(node => { if (node instanceof THREE.SkinnedMesh) node.skeleton.dispose(); });
  player.group = next.group;
  player.grip = next.grip;
  player.anim = next.anim;
  player.handPose = next.handPose;
  updatePlayerPose(player);
}

export function attachWeapon(player: PlayerEntity, model: string | null, asset: ModelAsset | null) {
  player.grip.clear();
  player.muzzle = null;
  player.equippedModel = model && asset ? model : null;
  if (!model || !asset) {
    refreshAnimPose(player.anim);
    return;
  }
  const weapon = instantiate(asset);
  applyHandGrip(weapon, model);
  player.grip.add(weapon);
  const bounds = new THREE.Box3().setFromObject(asset.scene);
  const muzzle = new THREE.Object3D();
  muzzle.position.set(0, bounds.max.y - 0.025, bounds.max.z);
  weapon.add(muzzle);
  player.muzzle = muzzle;
  refreshAnimPose(player.anim);
  updatePlayerPose(player);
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
    cooldownMax: spec.cooldown, cooldown: 0, attackTimer: 0,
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
  onHit: (damage: number) => void,
  danger?: DangerModifiers,
  onGroan?: (variant: 'a' | 'b' | 'c' | 'boss') => void,
  playerCrouched = false,
) {
  for (const mob of mobs) {
    if (mob.dead) continue;
    updateHitVisuals(mob, dt);
    mob.moving = false;
    mob.cooldown = Math.max(0, mob.cooldown - dt);

    if (mob.attackTimer > 0) {
      mob.attackTimer -= dt;
      if (mob.strikePending && mob.attackTimer <= 0.30) {
        mob.strikePending = false;
        if (Math.hypot(player.x - mob.pos.x, player.z - mob.pos.z) <= mob.attackRange &&
            hasClearPath(mob.pos, player, colliders)) onHit(MOB_SPECS[mob.kind].damage);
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

    if (aggro > 0 && distPlayer < aggro) {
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

export function startPlayerAttack(
  player: PlayerEntity,
  duration: number,
  clip = 'Attack',
  opts: { upperOnly?: boolean; startTime?: number } = {},
) {
  player.attackTimer = duration;
  const name = player.anim?.actions.has(clip) ? clip : 'Attack';
  player.attackClip = name;
  const clipDuration = player.anim?.actions.get(name)?.getClip().duration ?? duration;
  const remaining = Math.max(0.12, clipDuration - (opts.startTime ?? 0));
  const timeScale = remaining / Math.max(0.12, duration);
  if (opts.upperOnly && player.anim?.upperActions.has(name)) {
    player.attackUpperOnly = true;
    playUpperAnim(player.anim, name, { fade: 0.06, timeScale, startTime: opts.startTime });
  } else {
    player.attackUpperOnly = false;
    stopUpperAnim(player.anim, 0.06);
    playAnim(player.anim, name, { once: true, fade: 0.06, timeScale, startTime: opts.startTime });
  }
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

function updateHitVisuals(mob: Mob, dt: number) {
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
