import * as THREE from 'three';
import { GRIP_NODE_POS, GRIP_NODE_ROT, getHandGrip } from './handGrips';

export interface HandPoseRig {
  root: THREE.Object3D;
  chest: THREE.Bone;
  upperL: THREE.Bone;
  foreL: THREE.Bone;
  upperR: THREE.Bone;
  foreR: THREE.Bone;
  armR: THREE.Bone;
  palmLocalL: THREE.Vector3;
  palmLocalR: THREE.Vector3;
  uRestL: THREE.Vector3;
  fRestL: THREE.Vector3;
  uRestR: THREE.Vector3;
  fRestR: THREE.Vector3;
  qUpBindL: THREE.Quaternion;
  qFoBindL: THREE.Quaternion;
  qUpBindR: THREE.Quaternion;
  qFoBindR: THREE.Quaternion;
  laL: number;
  lbL: number;
  laR: number;
  lbR: number;
  armScale: number;
  smoothPitchDeg: number;
  smoothShiftY: number;
  smoothShiftZ: number;
  hasCarryState: boolean;
}

const _m0 = new THREE.Matrix4();
const _m1 = new THREE.Matrix4();
const _m2 = new THREE.Matrix4();
const _m3 = new THREE.Matrix4();
const _q0 = new THREE.Quaternion();
const _q1 = new THREE.Quaternion();
const _q2 = new THREE.Quaternion();
const _q3 = new THREE.Quaternion();
const _q4 = new THREE.Quaternion();
const _q5 = new THREE.Quaternion();
const _v0 = new THREE.Vector3();
const _v1 = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _v3 = new THREE.Vector3();
const _v4 = new THREE.Vector3();
const _v5 = new THREE.Vector3();
const _v6 = new THREE.Vector3();
const _v7 = new THREE.Vector3();
const _e0 = new THREE.Euler(0, 0, 0, 'XYZ');

const GRIP_OFFSET = new THREE.Vector3(GRIP_NODE_POS[0], GRIP_NODE_POS[1], GRIP_NODE_POS[2]);
const GRIP_QUAT = new THREE.Quaternion().setFromEuler(
  new THREE.Euler(GRIP_NODE_ROT[0], GRIP_NODE_ROT[1], GRIP_NODE_ROT[2], 'XYZ'),
);
const GRIP_QUAT_INV = GRIP_QUAT.clone().invert();
const WORLD_X = new THREE.Vector3(1, 0, 0);
const POLE_R = new THREE.Vector3(-0.65, -0.75, -0.45);
const POLE_L = new THREE.Vector3(0.55, -0.75, -0.45);

function findBone(root: THREE.Object3D, ...names: string[]): THREE.Bone | null {
  for (const name of names) {
    const obj = root.getObjectByName(name);
    if (obj && (obj as THREE.Bone).isBone) return obj as THREE.Bone;
  }
  return null;
}

function findBindMatrices(root: THREE.Object3D): Map<THREE.Bone, THREE.Matrix4> {
  const map = new Map<THREE.Bone, THREE.Matrix4>();
  root.traverse(obj => {
    if (obj instanceof THREE.SkinnedMesh && obj.skeleton) {
      const { bones, boneInverses } = obj.skeleton;
      for (let i = 0; i < bones.length; i++) {
        if (!map.has(bones[i]) && boneInverses[i]) {
          map.set(bones[i], boneInverses[i].clone().invert());
        }
      }
    }
  });
  return map;
}

/** Constrói a base ortonormal [d, h, d × h] idêntica à de `motion.py` (`limb_frame`). */
function limbBasis(d: THREE.Vector3, h: THREE.Vector3, out: THREE.Matrix4): THREE.Matrix4 {
  const z = _v7.crossVectors(d, h).normalize();
  return out.makeBasis(d, h, z);
}

function computeLimbFrame(u: THREE.Vector3, f: THREE.Vector3, outU: THREE.Matrix4, outF: THREE.Matrix4) {
  const un = _v5.copy(u).normalize();
  const fn = _v6.copy(f).normalize();
  const h = _v4.crossVectors(un, fn);
  if (h.lengthSq() > 1e-8) h.normalize();
  else h.copy(WORLD_X);
  limbBasis(un, h, outU);
  limbBasis(fn, h, outF);
}

/** Extrai referências de bind pose de um personagem para IK analítico de dois ossos. */
export function createHandPoseRig(root: THREE.Object3D): HandPoseRig | null {
  const chest = findBone(root, 'Chest');
  const upperL = findBone(root, 'UpperArm.L', 'UpperArmL');
  const foreL = findBone(root, 'Forearm.L', 'ForearmL');
  const upperR = findBone(root, 'UpperArm.R', 'UpperArmR');
  const foreR = findBone(root, 'Forearm.R', 'ForearmR');
  const armR = findBone(root, 'Arm.R', 'ArmR');
  if (!chest || !upperL || !foreL || !upperR || !foreR || !armR) return null;

  const binds = findBindMatrices(root);
  const wChest = binds.get(chest);
  const wUpL = binds.get(upperL);
  const wFoL = binds.get(foreL);
  const wUpR = binds.get(upperR);
  const wFoR = binds.get(foreR);
  const wArmR = binds.get(armR);
  if (!wChest || !wUpL || !wFoL || !wUpR || !wFoR || !wArmR) return null;

  const wChestInv = wChest.clone().invert();
  const inChest = (m: THREE.Matrix4) => wChestInv.clone().multiply(m);

  const mUpL = inChest(wUpL);
  const mFoL = inChest(wFoL);
  const mUpR = inChest(wUpR);
  const mFoR = inChest(wFoR);

  const palmRWorld = GRIP_OFFSET.clone().applyMatrix4(wArmR);
  const palmLWorld = new THREE.Vector3(-palmRWorld.x, palmRWorld.y, palmRWorld.z);

  const palmLocalR = palmRWorld.clone().applyMatrix4(wFoR.clone().invert());
  const palmLocalL = palmLWorld.clone().applyMatrix4(wFoL.clone().invert());

  const palmRChest = palmRWorld.clone().applyMatrix4(wChestInv);
  const palmLChest = palmLWorld.clone().applyMatrix4(wChestInv);

  const sL = new THREE.Vector3().setFromMatrixPosition(mUpL);
  const eL = new THREE.Vector3().setFromMatrixPosition(mFoL);
  const sR = new THREE.Vector3().setFromMatrixPosition(mUpR);
  const eR = new THREE.Vector3().setFromMatrixPosition(mFoR);

  const uRestL = eL.clone().sub(sL);
  const fRestL = palmLChest.clone().sub(eL);
  const uRestR = eR.clone().sub(sR);
  const fRestR = palmRChest.clone().sub(eR);

  const laL = uRestL.length();
  const lbL = fRestL.length();
  const laR = uRestR.length();
  const lbR = fRestR.length();

  const qUpBindL = new THREE.Quaternion().setFromRotationMatrix(mUpL);
  const qFoBindL = new THREE.Quaternion().setFromRotationMatrix(mFoL);
  const qUpBindR = new THREE.Quaternion().setFromRotationMatrix(mUpR);
  const qFoBindR = new THREE.Quaternion().setFromRotationMatrix(mFoR);

  // Referência do sobrevivente masculino: la + lb ≈ 0.6176 m.
  const armScale = (laR + lbR) / 0.6176;

  return {
    root, chest, upperL, foreL, upperR, foreR, armR,
    palmLocalL, palmLocalR,
    uRestL, fRestL, uRestR, fRestR,
    qUpBindL, qFoBindL, qUpBindR, qFoBindR,
    laL, lbL, laR, lbR, armScale,
    smoothPitchDeg: 0, smoothShiftY: 0, smoothShiftZ: 0, hasCarryState: false,
  };
}

/** Resolve IK de 2 ossos no espaço do `Chest` e mistura com a rotação atual do clip. */
function solveArmIK(
  rig: HandPoseRig,
  side: 'L' | 'R',
  targetInChest: THREE.Vector3,
  poleInChest: THREE.Vector3,
  weight: number,
) {
  if (weight <= 1e-4) return;
  const upper = side === 'L' ? rig.upperL : rig.upperR;
  const fore = side === 'L' ? rig.foreL : rig.foreR;
  const la = side === 'L' ? rig.laL : rig.laR;
  const lb = side === 'L' ? rig.lbL : rig.lbR;
  const uRest = side === 'L' ? rig.uRestL : rig.uRestR;
  const fRest = side === 'L' ? rig.fRestL : rig.fRestR;
  const qUpBind = side === 'L' ? rig.qUpBindL : rig.qUpBindR;
  const qFoBind = side === 'L' ? rig.qFoBindL : rig.qFoBindR;

  // Ombro no espaço local do Chest (UpperArm é filho direto do Chest).
  const shoulder = upper.position;
  const d = _v0.copy(targetInChest).sub(shoulder);
  const rawDist = d.length();
  if (rawDist < 1e-5) return;
  const dist = Math.max(Math.abs(la - lb) + 0.01, Math.min(la + lb - 0.003, rawDist));
  d.divideScalar(rawDist);

  const ca = Math.max(-1, Math.min(1, (la * la + dist * dist - lb * lb) / (2 * la * dist)));
  const sideDir = _v1.copy(poleInChest).addScaledVector(d, -poleInChest.dot(d));
  if (sideDir.lengthSq() < 1e-6) sideDir.set(side === 'L' ? 1 : -1, -1, -0.5);
  sideDir.normalize();

  const elbow = _v2.copy(shoulder)
    .addScaledVector(d, la * ca)
    .addScaledVector(sideDir, la * Math.sqrt(Math.max(0, 1 - ca * ca)));
  const actualTarget = _v3.copy(shoulder).addScaledVector(d, dist);

  const uVec = elbow.clone().sub(shoulder);
  const fVec = actualTarget.clone().sub(elbow);

  // Matrizes de rotação delta (em espaço do Chest): basis(posed) * basis(rest)^T.
  computeLimbFrame(uRest, fRest, _m0, _m1);
  computeLimbFrame(uVec, fVec, _m2, _m3);

  _m0.transpose();
  _m2.multiply(_m0);
  const qUpTarget = _q0.setFromRotationMatrix(_m2).multiply(qUpBind);

  _m1.transpose();
  _m3.multiply(_m1);
  const qFoChestTarget = _q1.setFromRotationMatrix(_m3).multiply(qFoBind);

  // Converter Forearm para o espaço local do UpperArm.
  const qFoLocalTarget = _q2.copy(qUpTarget).invert().multiply(qFoChestTarget);

  if (weight >= 0.999) {
    upper.quaternion.copy(qUpTarget);
    fore.quaternion.copy(qFoLocalTarget);
  } else {
    upper.quaternion.slerp(qUpTarget, weight);
    fore.quaternion.slerp(qFoLocalTarget, weight);
  }
}

/** Posiciona `Arm.R` (filho de `Forearm.R`) para que `grip` fique exatamente na palma direita com `qGripInChest`. */
function placeArmR(rig: HandPoseRig, qGripInChest: THREE.Quaternion, weight: number) {
  if (weight <= 1e-4) return;
  // Rotação desejada de Arm.R no espaço do Chest: qArmRInChest = qGripInChest * inv(GRIP_QUAT).
  const qArmRChest = _q3.copy(qGripInChest).multiply(GRIP_QUAT_INV);
  // Rotação de Forearm.R no espaço do Chest = upperR.q * foreR.q.
  const qForeRChest = _q4.copy(rig.upperR.quaternion).multiply(rig.foreR.quaternion);
  const qArmRLocal = _q5.copy(qForeRChest).invert().multiply(qArmRChest);

  if (weight >= 0.999) {
    rig.armR.quaternion.copy(qArmRLocal);
  } else {
    rig.armR.quaternion.slerp(qArmRLocal, weight);
  }
  // Garante sempre que o ponto do `grip` coincide exatamente com a palma direita.
  const offset = _v0.copy(GRIP_OFFSET).applyQuaternion(rig.armR.quaternion);
  rig.armR.position.copy(rig.palmLocalR).sub(offset);
}

function smoothstep(a: number, b: number, x: number): number {
  const t = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
}

/** Envelope [0..1] da fase de mira/disparo ou golpe dentro de um clip de ataque. */
function attackEnvelope(clipName: string, frame: number, clipDuration: number): number {
  if (clipName === 'AttackShoot') {
    if (frame <= 5) return smoothstep(0, 5, frame);
    if (frame <= 17) return 1;
    return 1 - smoothstep(17, 24, frame);
  }
  if (clipName === 'AttackShotgun') {
    if (frame <= 5) return smoothstep(0, 5, frame);
    if (frame <= 20) return 1;
    return 1 - smoothstep(20, 28, frame);
  }
  if (clipName === 'Attack') {
    const total = clipDuration > 0 ? clipDuration * 24 : 28;
    const u = frame / Math.max(1, total);
    if (u <= 0.16) return smoothstep(0, 0.16, u);
    if (u <= 0.78) return 1;
    return 1 - smoothstep(0.78, 1.0, u);
  }
  return 0;
}

/** Fator [0..1] de recuo da telha da bomba na `AttackShotgun` (frames 14 -> 17 -> 20). */
function pumpFactor(clipName: string, frame: number): number {
  if (clipName !== 'AttackShotgun') return 0;
  if (frame <= 14 || frame >= 20) return 0;
  if (frame <= 17) return smoothstep(14, 17, frame);
  return 1 - smoothstep(17, 20, frame);
}

/**
 * Aplica a postura de transporte/mira a duas mãos e o IK exato das mãos sobre a pose
 * já calculada pelo `AnimationMixer`. Deve ser chamado imediatamente após `mixer.update(dt)`.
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
  const carry = spec.carry;
  if (!carry) {
    rig.hasCarryState = false;
    return;
  }

  const frame = clipTime * 24;
  const s = rig.armScale;

  // 1) Pistola em AttackShoot: prende a mão esquerda exatamente ao punho/guarda-gatilho.
  if (carry.mode === 'one_hand') {
    if (carry.leftHand && clipName === 'AttackShoot') {
      const w = attackEnvelope(clipName, frame, clipDuration);
      if (w > 1e-4) {
        rig.root.updateWorldMatrix(true, true);
        const lhWorld = _v0.set(carry.leftHand[0], carry.leftHand[1], carry.leftHand[2]).applyMatrix4(grip.matrixWorld);
        const lhChest = rig.chest.worldToLocal(lhWorld);
        solveArmIK(rig, 'L', lhChest, POLE_L, w);
        rig.root.updateWorldMatrix(true, true);
      }
    }
    return;
  }

  // 2) Armas longas (rifle / caçadeira), melee pesado (machado / tacos) e carga pesada a duas mãos.
  const isGunAttack = carry.mode === 'two_hand_gun' && (clipName === 'AttackShoot' || clipName === 'AttackShotgun');
  const isMeleeAttack = carry.mode === 'two_hand_melee' && clipName === 'Attack';
  const carryWeight = (isGunAttack || isMeleeAttack) ? 1 - attackEnvelope(clipName, frame, clipDuration) : 1;

  if (carry.carryRight && carry.carryRot && carryWeight > 1e-4) {
    const cr = carry.carryRight;
    const poseClip = locoClip ?? clipName;
    const crouched = poseClip === 'CrouchIdle' || poseClip === 'CrouchWalk';
    const running = poseClip === 'Run';
    const walking = poseClip === 'Walk' || poseClip === 'Jog';
    // Em agachamento (~34°), corrida (~18°) e jog/marcha (~10°), compensamos o pitch e folga sobre os joelhos suavemente.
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

    // Inércia subtil ligada ao passo em Walk/Run/CrouchWalk para a arma não parecer soldada ao peito.
    const phase = clipDuration > 0 ? (clipTime / clipDuration) * Math.PI * 2 : 0;
    const inertiaAmp = running ? 0.012 : walking ? 0.009 : poseClip === 'CrouchWalk' ? 0.005 : 0;
    const bobY = inertiaAmp > 0 ? Math.sin(phase * 2 - 0.5) * inertiaAmp * s : 0;
    const swayX = inertiaAmp > 0 ? Math.cos(phase - 0.4) * inertiaAmp * 0.7 * s : 0;

    const targetR = new THREE.Vector3(
      cr[0] * s + swayX,
      cr[1] * s + rig.smoothShiftY + bobY,
      cr[2] * s + rig.smoothShiftZ,
    );
    solveArmIK(rig, 'R', targetR, POLE_R, carryWeight);

    _e0.set(
      THREE.MathUtils.degToRad(carry.carryRot[0] + rig.smoothPitchDeg),
      THREE.MathUtils.degToRad(carry.carryRot[1]),
      THREE.MathUtils.degToRad(carry.carryRot[2]),
    );
    const qCarryChest = new THREE.Quaternion().setFromEuler(_e0);
    placeArmR(rig, qCarryChest, carryWeight);
  }

  if (carry.leftHand) {
    // Em golpes corpo a corpo (`Sword_Attack` de uma mão), liberta o braço esquerdo durante o arco
    // para o contrapeso natural da UAL, voltando a agarrar o cabo suavemente no início e no fim.
    const leftWeight = isMeleeAttack ? carryWeight : 1.0;
    if (leftWeight > 1e-4) {
      // Atualiza matrizes após posicionar o braço direito / Arm.R para obter a posição exata do ponto esquerdo.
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
