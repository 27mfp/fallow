import './style.css';
import { initRenderer, render, updateCamera, setZoom, cam, screenRay } from './scene';
import { buildWorld, WORLD_LIMIT } from './world';
import { moveWithCollision } from './collision';
import { PLAYER_RADIUS, playAnim, startPlayerAttack, updateAnim, updateMobs } from './entities';
import type { World } from './world';

type Vec2 = { x: number; z: number };

interface DebugApi {
  pos: Vec2;
  aim: Vec2;
  cam: typeof cam;
  setZoom: (z: number) => void;
  layout: string[];
  footprints: World['footprints'];
  entities: () => Array<{ kind: string; x: number; z: number; mode: string; anim: string }>;
  pause: () => void;
  resume: () => void;
  step: (dt?: number, frames?: number) => void;
  setInput: (keys: string[]) => void;
  attack: () => void;
  setPos: (x: number, z: number) => void;
}

declare global {
  interface Window {
    __zm?: DebugApi;
  }
}

initRenderer(document.getElementById('stage')!);

// Estado do jogador (movimento contínuo WASD relativo ao ecrã).
const pos: Vec2 = { x: 2, z: 6 };
let aim: Vec2 = { x: 0, z: -1 };

const keys = new Set<string>();
addEventListener('keydown', e => {
  const k = e.key.toLowerCase();
  if (['w', 'a', 's', 'd'].includes(k)) { keys.add(k); e.preventDefault(); }
});
addEventListener('keyup', e => keys.delete(e.key.toLowerCase()));
addEventListener('blur', () => keys.clear());

addEventListener('wheel', e => {
  e.preventDefault();
  setZoom(cam.zoom + e.deltaY * 0.01);
}, { passive: false });

// Mira: o rato aponta no plano do chão; clique esquerdo ataca (golpe corpo a corpo).
addEventListener('pointermove', e => {
  const hit = screenRay(e.clientX, e.clientY);
  if (!hit) return;
  const dx = hit.x - pos.x, dz = hit.z - pos.z;
  const len = Math.hypot(dx, dz);
  if (len > 0.001) aim = { x: dx / len, z: dz / len };
});

let world: World | null = null;
let paused = false;

addEventListener('pointerdown', e => {
  if (e.button === 0 && world) startPlayerAttack(world.player);
});

// WASD relativo à câmara fixa: W é sempre "para cima no ecrã".
function moveInput(): Vec2 {
  const fx = -Math.sin(cam.yaw), fz = -Math.cos(cam.yaw);
  const rx = -fz, rz = fx;
  let mx = 0, mz = 0;
  if (keys.has('w')) { mx += fx; mz += fz; }
  if (keys.has('s')) { mx -= fx; mz -= fz; }
  if (keys.has('d')) { mx += rx; mz += rz; }
  if (keys.has('a')) { mx -= rx; mz -= rz; }
  const len = Math.hypot(mx, mz);
  return len > 0 ? { x: mx / len, z: mz / len } : { x: 0, z: 0 };
}

const SPEED = 6.5; // unidades/s

function simulate(dt: number) {
  if (!world) return;
  const player = world.player;

  const input = moveInput();
  const ox = pos.x, oz = pos.z;
  moveWithCollision(pos, input.x * SPEED * dt, input.z * SPEED * dt, PLAYER_RADIUS, world.colliders, WORLD_LIMIT);
  const movedDist = Math.hypot(pos.x - ox, pos.z - oz);
  player.moving = movedDist > 1e-4;

  player.group.position.set(pos.x, 0, pos.z);
  if (aim.x || aim.z) player.group.rotation.y = Math.atan2(aim.x, aim.z);

  if (player.attackTimer > 0) {
    player.attackTimer = Math.max(0, player.attackTimer - dt);
    if (player.attackTimer === 0) playAnim(player.anim, 'Idle');
  } else if (player.moving) {
    playAnim(player.anim, 'Walk', { timeScale: 1.15 });
  } else {
    playAnim(player.anim, 'Idle');
  }
  updateAnim(player.anim, dt);

  updateMobs(dt, world.mobs, pos, world.colliders, WORLD_LIMIT);
  world.updateCutaway(pos.x, pos.z);
  updateCamera(pos.x, pos.z, dt);
}

let lastFrame = performance.now();

async function start() {
  world = await buildWorld();
  if (location.hash.startsWith('#debug')) {
    window.__zm = {
      pos, aim, cam, setZoom,
      layout: world.layoutIssues,
      footprints: world.footprints,
      entities: () => world!.mobs.map(m => ({
        kind: m.kind, x: +m.pos.x.toFixed(2), z: +m.pos.z.toFixed(2), mode: m.mode, anim: m.anim?.current ?? '',
      })),
      pause: () => { paused = true; },
      resume: () => { paused = false; lastFrame = performance.now(); },
      step: (dt = 1 / 60, frames = 1) => {
        for (let i = 0; i < frames; i++) simulate(dt);
        render();
      },
      setInput: (ks: string[]) => { keys.clear(); for (const k of ks) keys.add(k); },
      attack: () => startPlayerAttack(world!.player),
      setPos: (x: number, z: number) => { pos.x = x; pos.z = z; },
    };
    const params = new URLSearchParams(location.hash.slice('#debug'.length).replace(/^&/, ''));
    if (params.has('x')) pos.x = Number(params.get('x'));
    if (params.has('z')) pos.z = Number(params.get('z'));
    if (params.has('zoom')) setZoom(Number(params.get('zoom')));
    if (params.get('top') === '1') cam.topDown = true;
    if (params.get('pause') === '1') paused = true;
    if (world.layoutIssues.length) console.warn('Layout:', world.layoutIssues);
    else console.info('Layout: sem sobreposições');
  }

  function frame(now: number) {
    requestAnimationFrame(frame);
    const dt = Math.min(0.1, (now - lastFrame) / 1000);
    lastFrame = now;
    if (paused) return;
    simulate(dt);
    render();
  }
  requestAnimationFrame(frame);
}

start();
