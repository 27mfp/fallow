import * as THREE from 'three';

export type CarryMode = 'one_hand' | 'two_hand_gun' | 'two_hand_melee' | 'two_hand_carry';

export interface TwoHandCarrySpec {
  mode: CarryMode;
  /** Ponto de contacto da mão esquerda no espaço local do `grip` (em metros). */
  leftHand?: readonly [number, number, number];
  /** Ponto da mão esquerda no recuo máximo da telha da bomba (caçadeira). */
  leftHandPump?: readonly [number, number, number];
  /** Posição da palma direita [x, y, z] relativa ao `Chest` (+X esq, +Y cima, +Z frente), escalada pelo braço. */
  carryRight?: readonly [number, number, number];
  /** Orientação Euler XYZ [rx, ry, rz] em graus do `grip` relativa ao `Chest` durante o transporte. */
  carryRot?: readonly [number, number, number];
}

/** Transformação local de um item preso ao grupo `grip` do osso `Arm.R`. */
export interface HandGrip {
  /** Deslocamento [x, y, z] em metros no espaço do `grip` (+X = para dentro, +Y = cima, +Z = frente). */
  pos: readonly [number, number, number];
  /** Rotação Euler XYZ em graus no espaço do `grip`. */
  rot: readonly [number, number, number];
  /** Escala uniforme aplicada ao modelo na mão. */
  scale: number;
  /** Postura de transporte e apoio a duas mãos, quando aplicável. */
  carry?: TwoHandCarrySpec;
}

/** Posição e orientação do grupo `grip` no espaço local do osso `Arm.R` (centro da palma direita). */
export const GRIP_NODE_POS: readonly [number, number, number] = [0, 0.57, 0];
export const GRIP_NODE_ROT: readonly [number, number, number] = [Math.PI, 0, 0.12];

const DEFAULT_GRIP: HandGrip = { pos: [0.002, -0.05, 0.02], rot: [0, 0, 0], scale: 0.95 };

/**
 * Pegas calibradas por modelo para o jogo e o Laboratório de Animação.
 *
 * Referência geométrica da mão direita em espaço `grip`:
 *   centro oco da palma/dedos: (x = +0.002, y = -0.004, z = +0.005)
 *   dorso da mão: x = -0.042 · ponta dos dedos: x = +0.038 · base dos dedos: y = -0.045
 */
export const HAND_GRIPS: Readonly<Record<string, HandGrip>> = {
  // --- Armas de uma mão (com apoio a duas mãos ao disparar na pistola) ---
  knife: {
    pos: [0.002, -0.004, 0.045], rot: [0, 0, 0], scale: 1.15,
  },
  pistol: {
    pos: [0.002, 0.058, 0.054], rot: [0, 0, 0], scale: 1.10,
    carry: { mode: 'one_hand', leftHand: [0.024, -0.010, 0.034] },
  },

  // --- Armas longas (transporte tático e disparo sempre a duas mãos) ---
  rifle: {
    pos: [0.002, 0.056, 0.048], rot: [0, 0, 0], scale: 1.0,
    carry: {
      mode: 'two_hand_gun',
      carryRight: [-0.110, -0.010, 0.255],
      carryRot: [12, 34, -6],
      leftHand: [0.014, 0.056, 0.305],
    },
  },
  shotgun: {
    pos: [0.002, 0.014, 0.082], rot: [0, 0, 0], scale: 1.0,
    carry: {
      mode: 'two_hand_gun',
      carryRight: [-0.115, -0.015, 0.240],
      carryRot: [10, 36, -6],
      leftHand: [0.010, 0.026, 0.360],
      leftHandPump: [0.010, 0.026, 0.260],
    },
  },

  // --- Armas corpo a corpo pesadas (guarda natural a duas mãos no cabo) ---
  melee_axe: {
    pos: [0.002, -0.004, 0.085], rot: [0, 0, 180], scale: 1.05,
    carry: {
      mode: 'two_hand_melee',
      carryRight: [-0.055, 0.015, 0.295],
      carryRot: [-42, -26, 0],
      leftHand: [0.002, -0.004, -0.135],
    },
  },
  wooden_bat: {
    pos: [0.002, -0.004, -0.022], rot: [0, 0, 0], scale: 1.05,
    carry: {
      mode: 'two_hand_melee',
      carryRight: [-0.055, 0.015, 0.295],
      carryRot: [-42, -26, 0],
      leftHand: [0.002, -0.004, -0.115],
    },
  },
  barbed_bat: {
    pos: [0.002, -0.004, -0.022], rot: [0, 0, 0], scale: 1.05,
    carry: {
      mode: 'two_hand_melee',
      carryRight: [-0.055, 0.015, 0.295],
      carryRot: [-42, -26, 0],
      leftHand: [0.002, -0.004, -0.115],
    },
  },

  // --- Ferramentas e cilindros apontados para a frente (uma mão) ---
  flashlight: { pos: [0.002, -0.038, 0.020], rot: [0, 0, 0], scale: 1.0 },
  hammer: { pos: [0.002, 0.002, 0.110], rot: [90, 0, 90], scale: 1.05 },
  wrench: { pos: [0.002, -0.012, 0.050], rot: [0, 90, 0], scale: 1.0 },
  steel_pipe: { pos: [0.002, -0.012, 0.100], rot: [0, -90, 0], scale: 1.0 },
  key: { pos: [0.002, -0.010, 0.045], rot: [0, 0, 0], scale: 1.0 },
  weapon_scope: { pos: [0.002, -0.050, 0.010], rot: [0, 0, 0], scale: 1.0 },
  weapon_silencer: { pos: [0.002, -0.028, 0.030], rot: [0, 0, 0], scale: 1.0 },

  // --- Malas, bidões e sacos pegados pela alça superior (pendem abaixo dos dedos) ---
  medkit: { pos: [0.002, -0.258, 0.0], rot: [0, 90, 0], scale: 0.95 },
  ammo_box: { pos: [0.002, -0.194, 0.0], rot: [0, 90, 0], scale: 0.95 },
  fuel_can: { pos: [0.002, -0.425, 0.038], rot: [0, 0, 0], scale: 0.90 },
  small_bag: { pos: [-0.018, -0.362, 0.0], rot: [0, 90, 0], scale: 0.90 },
  tactical_pouch: { pos: [-0.022, -0.195, 0.0], rot: [0, 90, 0], scale: 0.95 },

  // --- Garrafas (pegadas pelo gargalo estreito) e latas/rolos ---
  water_bottle: { pos: [0.002, -0.196, 0.010], rot: [10, 0, 0], scale: 0.95 },
  alcohol_bottle: { pos: [0.002, -0.180, 0.010], rot: [10, 0, 0], scale: 0.95 },
  molotov: { pos: [0.002, -0.172, 0.010], rot: [10, 0, 0], scale: 0.95 },
  food_can: { pos: [-0.024, -0.064, 0.018], rot: [0, 0, 0], scale: 0.92 },
  gunpowder: { pos: [-0.032, -0.132, 0.010], rot: [0, 0, 0], scale: 0.92 },
  bandage: { pos: [-0.018, -0.046, 0.016], rot: [0, 0, 0], scale: 0.92 },
  duct_tape: { pos: [-0.020, -0.038, 0.020], rot: [0, 0, 0], scale: 0.92 },
  wire_spool: { pos: [-0.038, -0.088, 0.012], rot: [0, 0, 0], scale: 0.90 },

  // --- Itens planos, eletrónica e materiais leves (uma mão, sem furar o dorso/dedos) ---
  book: { pos: [-0.024, -0.102, 0.020], rot: [0, 0, -85], scale: 0.92 },
  gpu: { pos: [-0.038, -0.082, 0.020], rot: [0, 90, -85], scale: 0.92 },
  circuit_board: { pos: [-0.024, -0.082, 0.020], rot: [0, 90, -85], scale: 0.92 },
  seeds_pack: { pos: [-0.024, -0.092, 0.020], rot: [0, 0, -85], scale: 0.92 },
  blueprint: { pos: [-0.028, -0.112, 0.020], rot: [0, 90, -85], scale: 0.88 },
  lockpick_set: { pos: [-0.026, -0.088, 0.020], rot: [0, 90, -85], scale: 0.92 },
  crypto_coin: { pos: [-0.008, -0.052, 0.020], rot: [0, 0, 0], scale: 0.85 },
  drug_pack: { pos: [-0.052, -0.074, 0.020], rot: [0, 90, 0], scale: 0.90 },
  nails_box: { pos: [-0.058, -0.076, 0.020], rot: [0, 90, 0], scale: 0.90 },
  scrap_parts: { pos: [-0.006, -0.112, 0.005], rot: [0, 90, 0], scale: 0.84 },
  cloth_rags: { pos: [-0.062, -0.110, 0.020], rot: [0, 90, -82], scale: 0.88 },
  rope: { pos: [-0.054, -0.128, 0.020], rot: [0, 90, -85], scale: 0.88 },
  barbed_wire: { pos: [-0.058, -0.125, 0.020], rot: [0, 90, -85], scale: 0.86 },

  // --- Vestuário e acessórios leves (uma mão, limpos dos dedos e dorso) ---
  tshirt: { pos: [-0.048, -0.158, 0.020], rot: [0, 90, -85], scale: 0.84 },
  tactical_jacket: { pos: [-0.072, -0.172, 0.020], rot: [0, 90, -85], scale: 0.82 },
  jeans: { pos: [-0.058, -0.162, 0.020], rot: [0, 90, -85], scale: 0.84 },
  police_pants: { pos: [-0.062, -0.166, 0.020], rot: [0, 90, -85], scale: 0.84 },
  boots: { pos: [-0.032, -0.245, 0.0], rot: [0, 90, 0], scale: 0.85 },
  sneakers: { pos: [-0.032, -0.148, 0.0], rot: [0, 90, 0], scale: 0.85 },
  belt: { pos: [-0.032, -0.104, 0.020], rot: [0, 0, -85], scale: 0.88 },
  beanie: { pos: [-0.030, -0.110, 0.025], rot: [0, 0, -75], scale: 0.88 },
  cap: { pos: [-0.030, -0.112, 0.025], rot: [0, 0, -75], scale: 0.88 },
  boonie_hat: { pos: [-0.036, -0.126, 0.025], rot: [0, 0, -75], scale: 0.84 },
  balaclava: { pos: [-0.030, -0.108, 0.025], rot: [0, 0, -75], scale: 0.88 },
  sunglasses: { pos: [0.002, -0.028, 0.020], rot: [0, 90, 0], scale: 0.95 },

  // --- Itens volumosos, pesados e carga (transportados à frente com as DUAS mãos nos lados) ---
  battery: {
    pos: [0.148, -0.125, 0.0], rot: [0, 0, 0], scale: 0.92,
    carry: { mode: 'two_hand_carry', carryRight: [-0.148, -0.09, 0.26], carryRot: [6, 0, 0], leftHand: [0.296, 0.0, 0.0] },
  },
  laptop: {
    pos: [0.166, -0.022, 0.010], rot: [0, 0, 0], scale: 0.85,
    carry: { mode: 'two_hand_carry', carryRight: [-0.166, -0.05, 0.29], carryRot: [8, 0, 0], leftHand: [0.332, 0.0, 0.0] },
  },
  wood_planks: {
    pos: [0.180, 0.015, 0.0], rot: [0, 0, 0], scale: 0.90,
    carry: { mode: 'two_hand_carry', carryRight: [-0.180, -0.09, 0.27], carryRot: [6, 0, 0], leftHand: [0.360, 0.0, 0.0] },
  },
  cooked_meal: {
    pos: [0.104, -0.038, 0.0], rot: [0, 0, 0], scale: 0.92,
    carry: { mode: 'two_hand_carry', carryRight: [-0.104, -0.05, 0.27], carryRot: [4, 0, 0], leftHand: [0.208, 0.0, 0.0] },
  },
  drug_plant: {
    pos: [0.078, -0.075, 0.0], rot: [0, 0, 0], scale: 0.90,
    carry: { mode: 'two_hand_carry', carryRight: [-0.078, -0.08, 0.26], carryRot: [4, 0, 0], leftHand: [0.156, 0.0, 0.0] },
  },
  backpack: {
    pos: [0.192, -0.240, 0.0], rot: [0, 0, 0], scale: 0.82,
    carry: { mode: 'two_hand_carry', carryRight: [-0.192, -0.08, 0.31], carryRot: [6, 0, 0], leftHand: [0.384, 0.0, 0.0] },
  },
  large_backpack: {
    pos: [0.204, -0.250, 0.0], rot: [0, 0, 0], scale: 0.76,
    carry: { mode: 'two_hand_carry', carryRight: [-0.204, -0.08, 0.31], carryRot: [6, 0, 0], leftHand: [0.408, 0.0, 0.0] },
  },
  armor_vest: {
    pos: [0.188, -0.210, 0.0], rot: [0, 0, 0], scale: 0.82,
    carry: { mode: 'two_hand_carry', carryRight: [-0.188, -0.08, 0.30], carryRot: [6, 0, 0], leftHand: [0.376, 0.0, 0.0] },
  },
  chest_rig: {
    pos: [0.208, -0.165, 0.0], rot: [0, 0, 0], scale: 0.82,
    carry: { mode: 'two_hand_carry', carryRight: [-0.208, -0.08, 0.28], carryRot: [6, 0, 0], leftHand: [0.416, 0.0, 0.0] },
  },
  tire: {
    pos: [0.248, -0.218, 0.0], rot: [0, 90, 0], scale: 0.68,
    carry: { mode: 'two_hand_carry', carryRight: [-0.248, -0.08, 0.26], carryRot: [8, 0, 0], leftHand: [0.496, 0.0, 0.0] },
  },
  barrel: {
    pos: [0.208, -0.140, 0.0], rot: [0, 0, 0], scale: 0.58,
    carry: { mode: 'two_hand_carry', carryRight: [-0.208, -0.07, 0.32], carryRot: [6, 0, 0], leftHand: [0.416, 0.0, 0.0] },
  },
  water_collector: {
    pos: [0.208, -0.260, 0.0], rot: [0, 0, 0], scale: 0.38,
    carry: { mode: 'two_hand_carry', carryRight: [-0.208, -0.07, 0.34], carryRot: [6, 0, 0], leftHand: [0.416, 0.0, 0.0] },
  },
  generator: {
    pos: [0.258, -0.120, 0.0], rot: [0, 0, 0], scale: 0.42,
    carry: { mode: 'two_hand_carry', carryRight: [-0.258, -0.09, 0.32], carryRot: [6, 0, 0], leftHand: [0.516, 0.0, 0.0] },
  },
  cargo_weapon_case: {
    pos: [0.220, -0.060, 0.0], rot: [0, 0, 0], scale: 0.68,
    carry: { mode: 'two_hand_carry', carryRight: [-0.220, -0.08, 0.28], carryRot: [8, 0, 0], leftHand: [0.440, 0.0, 0.0] },
  },
  cargo_money_bag: {
    pos: [0.207, -0.131, 0.0], rot: [0, 0, 0], scale: 0.72,
    carry: { mode: 'two_hand_carry', carryRight: [-0.207, -0.08, 0.30], carryRot: [6, 0, 0], leftHand: [0.414, 0.0, 0.0] },
  },
  cargo_jewelry_box: {
    pos: [0.178, -0.095, 0.0], rot: [0, 0, 0], scale: 0.78,
    carry: { mode: 'two_hand_carry', carryRight: [-0.178, -0.09, 0.29], carryRot: [6, 0, 0], leftHand: [0.356, 0.0, 0.0] },
  },
  cargo_art_statue: {
    pos: [0.170, -0.100, 0.0], rot: [0, 0, 0], scale: 0.60,
    carry: { mode: 'two_hand_carry', carryRight: [-0.170, -0.09, 0.30], carryRot: [6, 0, 0], leftHand: [0.340, 0.0, 0.0] },
  },
  cargo_safe: {
    pos: [0.192, -0.100, 0.0], rot: [0, 0, 0], scale: 0.66,
    carry: { mode: 'two_hand_carry', carryRight: [-0.192, -0.09, 0.30], carryRot: [6, 0, 0], leftHand: [0.384, 0.0, 0.0] },
  },
};

export function getHandGrip(model: string): HandGrip {
  return HAND_GRIPS[model] ?? DEFAULT_GRIP;
}

export function configureGripNode(grip: THREE.Object3D) {
  grip.position.set(GRIP_NODE_POS[0], GRIP_NODE_POS[1], GRIP_NODE_POS[2]);
  grip.rotation.set(GRIP_NODE_ROT[0], GRIP_NODE_ROT[1], GRIP_NODE_ROT[2]);
}

export function applyHandGrip(
  object: THREE.Object3D,
  model: string,
  override?: Partial<{ x: number; y: number; z: number; rx: number; ry: number; rz: number; scale: number }>,
) {
  const base = getHandGrip(model);
  object.position.set(
    override?.x ?? base.pos[0],
    override?.y ?? base.pos[1],
    override?.z ?? base.pos[2],
  );
  object.rotation.set(
    THREE.MathUtils.degToRad(override?.rx ?? base.rot[0]),
    THREE.MathUtils.degToRad(override?.ry ?? base.rot[1]),
    THREE.MathUtils.degToRad(override?.rz ?? base.rot[2]),
  );
  object.scale.setScalar(override?.scale ?? base.scale);
}
