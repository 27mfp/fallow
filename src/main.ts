import './style.css';
import { initRenderer, render, updateCamera, setZoom, cam, screenRay } from './scene';
import { buildWorld, RESPAWN, WORLD_LIMIT } from './world';
import { moveWithCollision } from './collision';
import { PLAYER_RADIUS, playAnim, updateAnim, updateMobs } from './entities';
import type { World } from './world';
import { Combat } from './combat';
import { Hud } from './hud';
import { Inventory, loadSave, saveGame } from './inventory';
import { ITEMS, type ItemId } from './items';
import { pickupLabel } from './pickups';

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
  inventory: () => ReturnType<Inventory['snapshot']> & { weight: number; maxWeight: number };
  vitals: () => Readonly<Inventory['vitals']>;
  pickups: () => ReturnType<World['pickups']['snapshot']>;
  pickupNearest: () => boolean;
  toggleInventory: () => boolean;
}

declare global {
  interface Window {
    __zm?: DebugApi;
  }
}

initRenderer(document.getElementById('stage')!);

// Estado do jogador (movimento contínuo WASD relativo ao ecrã).
const pos: Vec2 = { x: 2, z: 6 };
const aim: Vec2 = { x: 0, z: -1 };
const saved = loadSave();
const inventory = new Inventory(saved.inventory);
const combat = new Combat();
const keys = new Set<string>();
const canvas = document.querySelector<HTMLCanvasElement>('#stage canvas')!;
let world: World | null = null;
let paused = false;
let equippedModel: string | null = null;
let damageTimer = 0;
let graceTimer = 0;
let saveTimer = 0;

const hud = new Hud(inventory, {
  slot: selectSlot,
  equip(id) {
    if (inventory.equipWeapon(id)) refresh();
  },
  use: useItem,
  drop,
  toggle: toggleInventory,
});

function persist() {
  if (world) saveGame({ inventory: inventory.snapshot(), pickups: world.pickups.snapshot() });
  saveTimer = 0;
}

function refresh() {
  const model = inventory.equipped ? ITEMS[inventory.equipped].model : null;
  if (world && model !== equippedModel) {
    world.equip(model);
    equippedModel = model;
  }
  updateHud(0);
  persist();
}

function updateHud(dt: number) {
  const nearby = world?.pickups.update(dt, pos);
  hud.update(nearby ? `Apanhar ${pickupLabel(nearby)}` : null, Math.min(1, damageTimer * 2.8));
}

function toggleInventory() {
  keys.clear();
  const open = hud.toggle();
  updateHud(0);
  return open;
}

function pickupNearest() {
  if (!world) return false;
  const pickup = world.pickups.nearest(pos);
  if (!pickup) return false;
  if (!inventory.addItems(pickup.stacks)) {
    hud.toast('Carga demasiado pesada.');
    return false;
  }
  inventory.ammo += pickup.ammo ?? 0;
  world.pickups.remove(pickup);
  hud.toast(`Recolhido · ${pickupLabel(pickup)}`);
  refresh();
  return true;
}

function drop(id: ItemId) {
  if (!world || !inventory.countItem(id)) return;
  if (!inventory.canRemoveItem(id)) {
    hud.toast('Alivia a carga antes de largar a mochila.');
    return;
  }
  if (!world.pickups.spawn({ ...pos, stacks: [{ id, quantity: 1 }] })) {
    hud.toast('Não há espaço para largar o item.');
    return;
  }
  inventory.removeItem(id);
  hud.toast(`Largaste ${ITEMS[id].name.toLowerCase()}.`);
  refresh();
}

function useItem(id: ItemId) {
  hud.toast(inventory.useItem(id));
  refresh();
}

function selectSlot(index: number) {
  const id = inventory.slot(index);
  if (!id) return;
  if (ITEMS[id].weapon) {
    inventory.equipWeapon(id);
    refresh();
  } else {
    useItem(id);
  }
}

function aimAt(x: number, y: number) {
  const hit = screenRay(x, y);
  if (!hit) return;
  const dx = hit.x - pos.x, dz = hit.z - pos.z;
  const length = Math.hypot(dx, dz);
  if (length > 0.001) {
    aim.x = dx / length;
    aim.z = dz / length;
  }
}

function attack() {
  if (!world || hud.isOpen || !inventory.vitals.hp) return;
  if (combat.attack(world, inventory, pos, aim, message => hud.toast(message))) refresh();
}

addEventListener('keydown', e => {
  if (!world || e.ctrlKey || e.metaKey || e.altKey) return;
  const key = e.key.toLowerCase();
  if (['w', 'a', 's', 'd', 'shift'].includes(key)) {
    if (!hud.isOpen && !(key === 'shift' && e.target instanceof HTMLButtonElement)) keys.add(key);
    return;
  }
  if (e.repeat || (key === 'tab' && e.shiftKey)) return;
  if (key === 'i' || key === 'tab' ||
      (key === 'escape' && hud.isOpen)) {
    e.preventDefault();
    toggleInventory();
  } else if (key >= '1' && key <= '5' && key.length === 1) {
    e.preventDefault();
    selectSlot(Number(key) - 1);
  } else if (key === 'e' && !hud.isOpen) {
    pickupNearest();
  } else if (key === 'r' && !hud.isOpen) {
    useItem('ammo_box');
  }
});
addEventListener('keyup', e => keys.delete(e.key.toLowerCase()));
addEventListener('blur', () => keys.clear());
addEventListener('pagehide', persist);

canvas.addEventListener('wheel', e => {
  if (hud.isOpen) return;
  e.preventDefault();
  setZoom(cam.zoom + e.deltaY * 0.01);
}, { passive: false });

canvas.addEventListener('pointermove', e => {
  if (!hud.isOpen) aimAt(e.clientX, e.clientY);
});
canvas.addEventListener('pointerdown', e => {
  if (e.button !== 0 || hud.isOpen) return;
  if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
  aimAt(e.clientX, e.clientY);
  attack();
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

  const input = hud.isOpen ? { x: 0, z: 0 } : moveInput();
  const sprint = keys.has('shift') && inventory.vitals.stamina >= 8 && inventory.vitals.energy > 0;
  const speed = sprint ? SPEED * 1.48 : SPEED;
  const ox = pos.x, oz = pos.z;
  moveWithCollision(pos, input.x * speed * dt, input.z * speed * dt, PLAYER_RADIUS, world.colliders, WORLD_LIMIT);
  const movedDist = Math.hypot(pos.x - ox, pos.z - oz);
  player.moving = movedDist > 1e-4;

  player.group.position.set(pos.x, 0, pos.z);
  if (aim.x || aim.z) player.group.rotation.y = Math.atan2(aim.x, aim.z);

  if (player.attackTimer > 0) {
    player.attackTimer = Math.max(0, player.attackTimer - dt);
    if (player.attackTimer === 0) playAnim(player.anim, 'Idle');
  } else if (player.moving) {
    playAnim(player.anim, 'Walk', { timeScale: sprint ? 1.65 : 1.15 });
  } else {
    playAnim(player.anim, 'Idle');
  }
  updateAnim(player.anim, dt);

  combat.update(dt);
  damageTimer = Math.max(0, damageTimer - dt);
  graceTimer = Math.max(0, graceTimer - dt);
  inventory.tick(dt, sprint && player.moving, !player.attackTimer);
  updateMobs(dt, world.mobs, pos, world.colliders, WORLD_LIMIT, damage => {
    if (graceTimer > 0 || !inventory.vitals.hp) return;
    inventory.changeVital('hp', -damage);
    damageTimer = 0.4;
    graceTimer = 0.45;
    if (inventory.vitals.hp > 0) persist();
  });
  if (inventory.vitals.hp <= 0) {
    const { stacks, ammo } = inventory.respawn();
    if (stacks.length || ammo) world.pickups.spawn({ ...pos, stacks, ammo, bag: true }, { fallback: pos });
    Object.assign(pos, RESPAWN);
    player.group.position.set(pos.x, 0, pos.z);
    player.attackTimer = 0;
    cam.initialized = false;
    graceTimer = 2;
    if (hud.isOpen) toggleInventory();
    hud.toast('Voltaste ao abrigo. O equipamento ficou no local da morte.');
    refresh();
  }
  updateHud(dt);
  saveTimer += dt;
  if (saveTimer >= 2) persist();
  world.updateCutaway(pos.x, pos.z);
  updateCamera(pos.x, pos.z, dt);
}

let lastFrame = performance.now();

async function start() {
  world = await buildWorld(saved.pickups);
  refresh();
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
      attack,
      inventory: () => ({ ...inventory.snapshot(), weight: inventory.getTotalWeight(), maxWeight: inventory.maxWeight }),
      vitals: () => ({ ...inventory.vitals }),
      pickups: () => world!.pickups.snapshot(),
      pickupNearest,
      toggleInventory,
      setPos: (x: number, z: number) => { pos.x = x; pos.z = z; },
    };
    const params = new URLSearchParams(location.hash.slice('#debug'.length).replace(/^&/, ''));
    if (params.has('x')) pos.x = Number(params.get('x'));
    if (params.has('z')) pos.z = Number(params.get('z'));
    if (params.has('zoom')) setZoom(Number(params.get('zoom')));
    if (params.get('top') === '1') {
      cam.topDown = true;
      document.querySelector<HTMLElement>('#hud')!.hidden = true;
    }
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
