import * as THREE from 'three';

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
