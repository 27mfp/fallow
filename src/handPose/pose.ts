import * as THREE from 'three';
import { getHandGrip } from '../handGrips';
import {
  POLE_L, POLE_R, _e0, _v0, attackEnvelope, placeArmR, pumpFactor, solveArmIK, type HandPoseRig,
} from './rig';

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
