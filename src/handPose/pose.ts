import * as THREE from 'three';
import { getHandGrip, type TwoHandCarrySpec } from '../handGrips';
import {
  POLE_L, POLE_R, _e0, _v0, attackEnvelope, placeArmR, pumpFactor, solveArmIK, type HandPoseRig,
} from './rig';

const ONE_HAND_CARRY: TwoHandCarrySpec = { mode: 'one_hand' };
const _corner = new THREE.Vector3();
const _v1 = new THREE.Vector3();
const _q0 = new THREE.Quaternion();
const _q1 = new THREE.Quaternion();
const _itemBoxCache = new WeakMap<THREE.Object3D, { sig: string; box: THREE.Box3 }>();

function forEachCorner(box: THREE.Box3, visit: (x: number, y: number, z: number) => void) {
  for (let i = 0; i < 8; i++) {
    visit(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z);
  }
}

/** Item box in `grip` space, cached while the item's local transform does not change. */
function itemBoxInGrip(grip: THREE.Object3D): THREE.Box3 | null {
  const item = grip.children[0];
  if (!item) return null;
  const p = item.position, r = item.rotation, sc = item.scale;
  const sig = [p.x, p.y, p.z, r.x, r.y, r.z, sc.x, sc.y, sc.z].join(',');
  const cached = _itemBoxCache.get(item);
  if (cached && cached.sig === sig) return cached.box;
  grip.updateWorldMatrix(true, true);
  const inv = new THREE.Matrix4().copy(grip.matrixWorld).invert();
  const box = new THREE.Box3();
  item.traverse(obj => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh) return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    const gb = mesh.geometry.boundingBox;
    if (!gb) return;
    const m = new THREE.Matrix4().multiplyMatrices(inv, mesh.matrixWorld);
    forEachCorner(gb, (x, y, z) => box.expandByPoint(_corner.set(x, y, z).applyMatrix4(m)));
  });
  _itemBoxCache.set(item, { sig, box });
  return box;
}

/**
 * Applies the carry/aim pose (one or two hands) and exact hand IK on top of the pose
 * already calculated by the `AnimationMixer`. Must be called right after `mixer.update(dt)`.
 */
export function applyHandPose(
  rig: HandPoseRig | null,
  grip: THREE.Object3D | null,
  itemName: string | null,
  clipName: string,
  clipTime: number,
  dt = 0,
  clipDuration = 0,
  locoClip?: string,
) {
  if (!rig || !grip || !itemName) {
    if (rig) rig.hasCarryState = false;
    return;
  }
  const spec = getHandGrip(itemName);
  const carry = spec.carry ?? ONE_HAND_CARRY;
  const frame = clipTime * 24;
  const s = rig.armScale;

  // 1) One-handed items (pistol, knife, tools, consumables, bags, bottles).
  if (carry.mode === 'one_hand') {
    // Pistol: pins the left hand exactly to the grip/trigger guard while aiming/firing.
    if (carry.leftHand && (clipName === 'AttackShoot' || clipName === 'PistolShoot' || clipName === 'PistolIdle')) {
      const w = clipName === 'PistolIdle' ? 1 : attackEnvelope(clipName, frame, clipDuration);
      if (w > 1e-4) {
        rig.root.updateWorldMatrix(true, true);
        const lhWorld = _v0.set(carry.leftHand[0], carry.leftHand[1], carry.leftHand[2]).applyMatrix4(grip.matrixWorld);
        const lhChest = rig.chest.worldToLocal(lhWorld);
        solveArmIK(rig, 'L', lhChest, POLE_L, w);
        rig.root.updateWorldMatrix(true, true);
      }
    }

    // Raises and moves the right arm forward while walking/running/crouching so the item does not hit the thighs and knees.
    // Uses the locomotion clip when an upper layer (e.g. PistolIdle) is active.
    const poseClip = locoClip ?? clipName;
    const crouched = poseClip === 'CrouchIdle' || poseClip === 'CrouchWalk';
    const running = poseClip === 'Run';
    const jogging = poseClip === 'Jog';
    const walking = poseClip === 'Walk';
    const active = crouched || running || jogging || walking;
    let tgtY = 0, tgtZ = 0;
    if (active) {
      const box = itemBoxInGrip(grip);
      const drop = box ? Math.max(0, -box.min.y) : 0;
      const hang = Math.max(0, drop - 0.10);
      if (crouched) {
        tgtY = 0.06 + hang * 0.55;
        tgtZ = 0.05 + hang * 0.42;
      } else if (running) {
        tgtY = 0.03 + hang * 0.38;
        tgtZ = 0.03 + hang * 0.32;
      } else if (jogging) {
        tgtY = 0.015 + hang * 0.22;
        tgtZ = 0.015 + hang * 0.18;
      } else {
        tgtY = 0.01 + hang * 0.15;
        tgtZ = 0.01 + hang * 0.12;
      }
      tgtY *= s;
      tgtZ *= s;
    }
    if (dt > 0 && rig.hasCarryState) {
      const a = 1 - Math.exp(-14 * dt);
      rig.smoothShiftY += (tgtY - rig.smoothShiftY) * a;
      rig.smoothShiftZ += (tgtZ - rig.smoothShiftZ) * a;
    } else {
      rig.smoothShiftY = tgtY;
      rig.smoothShiftZ = tgtZ;
      rig.hasCarryState = true;
    }
    if (active && (rig.smoothShiftY !== 0 || rig.smoothShiftZ !== 0)) {
      rig.root.updateWorldMatrix(true, true);
      // Offset in character space (+Y up, +Z forward), independent of torso tilt.
      const raw = rig.root.worldToLocal(_v1.setFromMatrixPosition(grip.matrixWorld));
      raw.y += rig.smoothShiftY;
      raw.z += rig.smoothShiftZ;
      const target = rig.chest.worldToLocal(rig.root.localToWorld(raw));
      // Preserves the orientation the clip gives the item in torso space.
      const gripQ = _q0.setFromRotationMatrix(grip.matrixWorld);
      const chestQ = _q1.setFromRotationMatrix(rig.chest.matrixWorld);
      const qGripChest = chestQ.invert().multiply(gripQ);
      solveArmIK(rig, 'R', target, POLE_R, 1);
      placeArmR(rig, qGripChest, 1);
      rig.root.updateWorldMatrix(true, true);
    }
    return;
  }

  // 2) Long weapons (rifle / shotgun), heavy melee (axe / bats) and heavy two-handed cargo.
  const isGunAttack = carry.mode === 'two_hand_gun' && (clipName === 'AttackShoot' || clipName === 'AttackShotgun');
  const isMeleeAttack = carry.mode === 'two_hand_melee' && clipName === 'Attack';
  const carryWeight = (isGunAttack || isMeleeAttack) ? 1 - attackEnvelope(clipName, frame, clipDuration) : 1;

  if (carry.carryRight && carry.carryRot && carryWeight > 1e-4) {
    const cr = carry.carryRight;
    const poseClip = locoClip ?? clipName;
    const crouched = poseClip === 'CrouchIdle' || poseClip === 'CrouchWalk';
    const running = poseClip === 'Run';
    const walking = poseClip === 'Walk' || poseClip === 'Jog';
    // In crouch (~34°), run (~18°) and jog/walk (~10°), we smoothly compensate pitch and knee clearance.
    const tgtY = (crouched ? 0.080 : running ? 0.036 : walking ? 0.016 : 0) * s;
    const tgtZ = (crouched ? 0.075 : running ? 0.036 : walking ? 0.014 : 0) * s;
    const tgtPitch = crouched ? -34 : running ? -18 : walking ? -10 : 0;

    if (dt > 0 && rig.hasCarryState) {
      const a = 1 - Math.exp(-14 * dt);
      rig.smoothShiftY += (tgtY - rig.smoothShiftY) * a;
      rig.smoothShiftZ += (tgtZ - rig.smoothShiftZ) * a;
      rig.smoothPitchDeg += (tgtPitch - rig.smoothPitchDeg) * a;
    } else {
      rig.smoothShiftY = tgtY;
      rig.smoothShiftZ = tgtZ;
      rig.smoothPitchDeg = tgtPitch;
      rig.hasCarryState = true;
    }

    // Subtle step-linked inertia in Walk/Run/CrouchWalk so the weapon does not look welded to the chest.
    const phase = clipDuration > 0 ? (clipTime / clipDuration) * Math.PI * 2 : 0;
    const inertiaAmp = running ? 0.012 : walking ? 0.009 : poseClip === 'CrouchWalk' ? 0.005 : 0;
    const bobY = inertiaAmp > 0 ? Math.sin(phase * 2 - 0.5) * inertiaAmp * s : 0;
    const swayX = inertiaAmp > 0 ? Math.cos(phase - 0.4) * inertiaAmp * 0.7 * s : 0;

    _e0.set(
      THREE.MathUtils.degToRad(carry.carryRot[0] + rig.smoothPitchDeg),
      THREE.MathUtils.degToRad(carry.carryRot[1]),
      THREE.MathUtils.degToRad(carry.carryRot[2]),
    );
    const qCarryChest = new THREE.Quaternion().setFromEuler(_e0);

    const targetR = new THREE.Vector3(
      cr[0] * s + swayX,
      cr[1] * s + rig.smoothShiftY + bobY,
      cr[2] * s + rig.smoothShiftZ,
    );

    // Automatic clearance for two-handed cargo: pushes the item forward enough so the back face
    // does not enter the torso (and, when crouching, the knees that move forward). Weapons keep their tuned grips.
    const box = carry.mode === 'two_hand_carry' ? itemBoxInGrip(grip) : null;
    if (box) {
      let minZ = Infinity;
      forEachCorner(box, (x, y, z) => {
        const zRot = _corner.set(x, y, z).applyQuaternion(qCarryChest).z;
        if (zRot < minZ) minZ = zRot;
      });
      // When crouching the knees move forward, so the item has to sit much further in front of the torso.
      const torsoFront = (crouched ? 0.29 : 0.150) * s + 0.014;
      const needZ = torsoFront - minZ;
      if (targetR.z < needZ) targetR.z = needZ;
      // Limits to the right arm's real reach so the hand does not detach from the item.
      const sh = rig.upperR.position;
      const dx = targetR.x - sh.x, dy = targetR.y - sh.y, dz = targetR.z - sh.z;
      const maxReach = rig.laR + rig.lbR - 0.006;
      const dist = Math.hypot(dx, dy, dz);
      if (dist > maxReach) {
        const k = maxReach / dist;
        targetR.set(sh.x + dx * k, sh.y + dy * k, sh.z + dz * k);
      }
    }

    solveArmIK(rig, 'R', targetR, POLE_R, carryWeight);
    placeArmR(rig, qCarryChest, carryWeight);
  }

  if (carry.leftHand) {
    // In melee swings (one-handed `Sword_Attack`), releases the left arm during the arc
    // for UAL's natural counterbalance, then gently grips the handle again at the start and end.
    const leftWeight = isMeleeAttack ? carryWeight : 1.0;
    if (leftWeight > 1e-4) {
      // Updates matrices after positioning the right arm / Arm.R to get the exact left-hand point position.
      rig.root.updateWorldMatrix(true, true);
      const lh = carry.leftHand;
      const pump = pumpFactor(clipName, frame);
      let lx = lh[0], ly = lh[1], lz = lh[2];
      if (pump > 1e-4 && carry.leftHandPump) {
        lx += (carry.leftHandPump[0] - lh[0]) * pump;
        ly += (carry.leftHandPump[1] - lh[1]) * pump;
        lz += (carry.leftHandPump[2] - lh[2]) * pump;
      }
      const lhWorld = new THREE.Vector3(lx, ly, lz).applyMatrix4(grip.matrixWorld);
      const lhChest = rig.chest.worldToLocal(lhWorld);
      solveArmIK(rig, 'L', lhChest, POLE_L, leftWeight);
      rig.root.updateWorldMatrix(true, true);
    }
  }
}
