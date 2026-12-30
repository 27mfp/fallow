import './style.css';
import { initRenderer, render, updateCamera, setZoom, cam, screenRay } from './scene';
import { buildWorld, createPlayer, WORLD_HALF } from './world';

type Vec2 = { x: number; z: number };

interface DebugApi {
  pos: Vec2;
  aim: Vec2;
  cam: typeof cam;
  setZoom: (z: number) => void;
}

declare global {
  interface Window {
    __zm?: DebugApi;
  }
}

initRenderer(document.getElementById('stage')!);
const player = createPlayer();

// Estado do jogador de teste: movimento contínuo WASD relativo ao ecrã.
const pos: Vec2 = { x: 2, z: 6 };
let aim: Vec2 = { x: 0, z: -1 };

const moveKeys = new Set<string>();
addEventListener('keydown', e => {
  const k = e.key.toLowerCase();
  if (['w', 'a', 's', 'd'].includes(k)) { moveKeys.add(k); e.preventDefault(); }
});
addEventListener('keyup', e => moveKeys.delete(e.key.toLowerCase()));
addEventListener('blur', () => moveKeys.clear());

addEventListener('wheel', e => {
  e.preventDefault();
  setZoom(cam.zoom + e.deltaY * 0.01);
}, { passive: false });

// Mira: o rato aponta no plano do chão (valida o screenRay da câmara).
addEventListener('pointermove', e => {
  const hit = screenRay(e.clientX, e.clientY);
  if (!hit) return;
  const dx = hit.x - pos.x, dz = hit.z - pos.z;
  const len = Math.hypot(dx, dz);
  if (len > 0.001) aim = { x: dx / len, z: dz / len };
});

// WASD relativo à câmara fixa: W é sempre "para cima no ecrã".
function moveInput(): Vec2 {
  const fx = -Math.sin(cam.yaw), fz = -Math.cos(cam.yaw);
  const rx = -fz, rz = fx;
  let mx = 0, mz = 0;
  if (moveKeys.has('w')) { mx += fx; mz += fz; }
  if (moveKeys.has('s')) { mx -= fx; mz -= fz; }
  if (moveKeys.has('d')) { mx += rx; mz += rz; }
  if (moveKeys.has('a')) { mx -= rx; mz -= rz; }
  const len = Math.hypot(mx, mz);
  return len > 0 ? { x: mx / len, z: mz / len } : { x: 0, z: 0 };
}

const SPEED = 6.5; // unidades/s (movimento de teste; o tick de 600 ms vem depois)
const LIMIT = WORLD_HALF - 1;

let lastFrame = performance.now();

async function start() {
  const world = await buildWorld();

  function frame(now: number) {
    requestAnimationFrame(frame);
    const dt = Math.min(0.1, (now - lastFrame) / 1000);
    lastFrame = now;

    const input = moveInput();
    pos.x = Math.max(-LIMIT, Math.min(LIMIT, pos.x + input.x * SPEED * dt));
    pos.z = Math.max(-LIMIT, Math.min(LIMIT, pos.z + input.z * SPEED * dt));
    player.position.set(pos.x, 0, pos.z);

    // Orientação placeholder: vira-se para onde mira.
    if (aim.x || aim.z) player.rotation.y = Math.atan2(aim.x, aim.z);

    world.updateCutaway(pos.x, pos.z);
    updateCamera(pos.x, pos.z, dt);
    render();
  }

  requestAnimationFrame(frame);
}

start();

if (location.hash.startsWith('#debug')) {
  window.__zm = { pos, aim, cam, setZoom };
  // #debug&x=-13&z=-13&zoom=6 para abrir diretamente numa posição/zoom.
  const params = new URLSearchParams(location.hash.slice('#debug'.length).replace(/^&/, ''));
  if (params.has('x')) pos.x = Number(params.get('x'));
  if (params.has('z')) pos.z = Number(params.get('z'));
  if (params.has('zoom')) setZoom(Number(params.get('zoom')));
}
