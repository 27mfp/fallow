import * as THREE from 'three';
import { ModelAsset, instantiate } from '../assets';
import type { Inventory } from '../inventory';
import type { BodySlot, ItemId } from '../items';
import { applyHandGrip, configureGripNode } from '../handGrips';
import { applyHandPose, createHandPoseRig } from '../handPose';
import {
  createAnimSet, playAnim, playUpperAnim, stopUpperAnim, type AnimSet,
} from './animation';
import type { Gender, PlayerEntity } from './types';

const BASE_NODES = ['body_head', 'body_torso', 'body_arms', 'body_legs'];

/** Node in the modular models that corresponds to each worn piece. */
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

/** All toggleable nodes. The long coat does not have an item yet. */
const OUTFIT_NODES = new Set([
  ...BASE_NODES, 'underwear', 'hair_default', 'top_coat', 'waist_holster', ...Object.values(GARMENT_NODES),
]);

function showNodes(group: THREE.Group, visible: ReadonlySet<string>) {
  group.traverse(node => {
    if (OUTFIT_NODES.has(node.name)) node.visible = visible.has(node.name);
  });
}

/** Shows the clothing worn in the inventory on the model. */
export function syncPlayerAppearance(player: PlayerEntity, inventory: Inventory, gender: Gender) {
  const worn = (slot: BodySlot) => inventory.equippedClothing(slot);
  const visible = new Set(BASE_NODES);
  for (const id of inventory.wornItems()) {
    const node = GARMENT_NODES[id];
    if (node) visible.add(node);
  }
  // On the female model the piece includes the top.
  if (!worn('legs') || (gender === 'female' && !worn('torso'))) visible.add('underwear');
  if (!worn('head') && worn('face') !== 'balaclava') visible.add('hair_default');
  // With the weapon in hand, the holster is empty.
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

/** Forces the `AnimationMixer` to rewrite the bones at the current instant (even when paused or with `dt = 0`). */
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

/** Applies the hand pose (two hands on long/heavy weapons and cargo) over the mixer's current frame. */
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

/** Swaps the body without losing position, current animation or weapon. Clothing is restored by `syncPlayerAppearance`. */
export function replacePlayerModel(player: PlayerEntity, asset: ModelAsset) {
  const { group, grip, anim } = player;
  const next = createPlayer(asset);
  next.group.position.copy(group.position);
  // Copy the angles, not the quaternion: the game only changes `rotation.y`.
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
