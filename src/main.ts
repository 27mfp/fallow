import './style.css';
import { initRenderer, render, updateCamera, setZoom, cam, screenRay, scene } from './scene';
import { buildWorld, RESPAWN, WORLD_LIMIT } from './world';
import { moveWithCollision } from './collision';
import { PLAYER_RADIUS, playAnim, updateAnim, updateMobs } from './entities';
import type { World } from './world';
import { Combat } from './combat';
import { Hud, type PanelTab } from './hud';
import { Inventory, loadSave, saveGame, type SlotRef, type Stack } from './inventory';
import { ITEMS, type BodySlot, type ItemId } from './items';
import { pickupLabel, type Pickup } from './pickups';
import { audio } from './audio';
import { AtmosphereController, type Weather } from './atmosphere';
import { STATION_ACTIONS, STATION_TAB, Stations, type StationPoint } from './stations';
import { Crafting } from './crafting';
import { createSkillsState, deserializeSkills, gainSkillXp, serializeSkills, SKILL_NAMES, type SkillXpEvent } from './skills';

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
  stations: () => ReturnType<Stations['snapshot']>;
  craft: typeof craft;
  setTime: (hour: number) => void;
  setWeather: (weather: Weather) => void;
  openTab: (tab: PanelTab) => boolean;
}

declare global {
  interface Window {
    __zm?: DebugApi;
  }
}

const lights = initRenderer(document.getElementById('stage')!);
const debug = location.hash.startsWith('#debug');
const atmosphere = new AtmosphereController(scene, debug ? { ...lights, timeOfDay: 11, weather: 'limpo' } : lights);
if (debug) atmosphere.setPaused(true);

// Estado do jogador (movimento contínuo WASD relativo ao ecrã).
const pos: Vec2 = { x: 2, z: 6 };
const aim: Vec2 = { x: 0, z: -1 };
const saved = loadSave();
const inventory = new Inventory(saved.inventory);
const stations = new Stations(saved.stations);
const skills = deserializeSkills(typeof saved.skills === 'string' ? saved.skills : null) ?? createSkillsState();
const crafting = new Crafting(inventory, skills, stations);
const combat = new Combat();
const keys = new Set<string>();
const canvas = document.querySelector<HTMLCanvasElement>('#stage canvas')!;
let world: World | null = null;
let paused = false;
let equippedModel: string | null = null;
let damageTimer = 0;
let graceTimer = 0;
let saveTimer = 0;
let footstepDistance = 0;

for (const event of ['pointerdown', 'keydown']) {
  addEventListener(event, () => { void audio.unlock(); }, { capture: true, once: true });
}

const hud = new Hud(inventory, crafting, {
  slot: selectSlot, equip, unequip, use: useItem, drop, moveSafe, pickup,
  toggle: toggleInventory, craft, flashlight: toggleFlashlight, mute: toggleMute,
});

function persist() {
  if (world) saveGame({
    inventory: inventory.snapshot(), pickups: world.pickups.snapshot(),
    skills: serializeSkills(skills), stations: stations.snapshot(),
  });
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

function interactionTarget(nearest: Pickup | null, station: StationPoint | undefined) {
  if (nearest && (!station || Math.hypot(nearest.x - pos.x, nearest.z - pos.z)
    <= Math.hypot(station.x - pos.x, station.z - pos.z))) return nearest;
  return station;
}

function updateHud(dt: number) {
  const nearest = world?.pickups.update(dt, pos) ?? null;
  const stations = world?.nearbyStations(pos) ?? [];
  const target = interactionTarget(nearest, stations[0]);
  const prompt = target ? 'kind' in target ? STATION_ACTIONS[target.kind] : `Apanhar ${pickupLabel(target)}` : null;
  hud.update(prompt, Math.min(1, damageTimer * 2.8), atmosphere.getState(), audio.isMuted());
  if (hud.isOpen && world) {
    hud.updatePanel(stations, world.pickups.nearby(pos).map(entry => ({
      entry, reachable: world!.pickups.reachable(pos, entry),
    })));
  }
}

function toggleInventory(tab?: PanelTab) {
  keys.clear();
  const open = hud.toggle(tab);
  audio.playUiClick();
  updateHud(0);
  return open;
}

function toggleFlashlight() {
  atmosphere.setFlashlight(!atmosphere.getState().flashlightEnabled);
  updateAtmosphere(0);
  updateHud(0);
  if (paused) render();
}

function toggleMute() {
  audio.setMuted(!audio.isMuted());
  updateHud(0);
}

function pickup(entry: Pickup) {
  if (!world?.pickups.nearby(pos).includes(entry) || !world.pickups.reachable(pos, entry)) return false;
  if (!inventory.addItems(entry.stacks)) {
    hud.toast('Sem slots livres ou acima do limite de peso.');
    audio.playError();
    return false;
  }
  inventory.ammo += entry.ammo ?? 0;
  world.pickups.remove(entry);
  const id = entry.stacks[0]?.id;
  const item = id && ITEMS[id];
  audio.playPickup(item && (item.equipSlot || id === 'cloth_rags') ? 'cloth'
    : id === 'blueprint' || id === 'book' ? 'paper' : item && (item.weapon || id === 'gpu') ? 'metal' : 'default');
  hud.toast(`Recolhido · ${pickupLabel(entry)}`);
  refresh();
  return true;
}

function pickupNearest() {
  const entry = world?.pickups.nearest(pos);
  return entry ? pickup(entry) : false;
}

function dropOverflow(stacks: Stack[]) {
  return world?.pickups.spawn({ ...pos, stacks, bag: true }, { fallback: pos }) ?? false;
}

function changeClothing(slot: BodySlot, ref?: SlotRef) {
  let dropped = false;
  const changed = inventory.changeClothing(slot, ref, stacks => {
    dropped = dropOverflow(stacks);
    return dropped;
  });
  if (!changed) hud.toast('Liberta espaço ou reduz o peso da carga.');
  else if (dropped) hud.toast('O excedente ficou num saco no chão.');
  if (changed) refresh();
}

function equip(ref: SlotRef) {
  const stack = inventory.stackAt(ref);
  if (!stack) return;
  const item = ITEMS[stack.id];
  if (item.equipSlot) changeClothing(item.equipSlot, ref);
  else if (inventory.equipWeapon(stack.id)) refresh();
}

function unequip(slot: BodySlot) { changeClothing(slot); }

function moveSafe(ref: SlotRef) {
  if (!inventory.moveSafe(ref)) {
    hud.toast('Sem espaço no contentor de destino.');
    return;
  }
  refresh();
}

function drop(ref: SlotRef) {
  const stack = inventory.stackAt(ref);
  if (!world || !stack) return;
  if (!world.pickups.spawn({ ...pos, stacks: [{ id: stack.id, quantity: 1 }] }, { fallback: pos })) return;
  inventory.takeOne(ref);
  hud.toast(`Largaste ${ITEMS[stack.id].name.toLowerCase()}.`);
  refresh();
}

function useItem(id: ItemId, ref?: SlotRef) {
  const priorAmmo = inventory.ammo;
  hud.toast(inventory.useItem(id, ref));
  if (inventory.ammo > priorAmmo) audio.playReload();
  refresh();
}

function reward(events: SkillXpEvent[]) {
  for (const event of events) {
    if (event.type !== 'level-up') continue;
    audio.playSkillLevelUp();
    hud.toast(`${SKILL_NAMES[event.skillId]} · Nível ${event.level}`);
  }
}

function craft(recipeId: string) {
  const result = crafting.craft(recipeId, world?.nearbyStations(pos) ?? []);
  hud.toast(result.message);
  if (result.ok) {
    audio.playCraftSuccess();
    reward(result.events);
    refresh();
  } else audio.playError();
  return result;
}

function interact() {
  if (!world) return;
  const target = interactionTarget(world.pickups.nearest(pos), world.nearbyStations(pos)[0]);
  if (!target) return;
  if (!('kind' in target)) {
    pickup(target);
  } else if (target.kind === 'bed') {
    inventory.changeVital('energy', 100);
    inventory.changeVital('stamina', 100);
    hud.toast('Descansaste. Energia e stamina recuperadas.');
    refresh();
  } else {
    keys.clear();
    hud.open('crafting', STATION_TAB[target.kind]);
    updateHud(0);
  }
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
  if (combat.attack(world, inventory, pos, aim, message => hud.toast(message),
    (id, xp) => reward(gainSkillXp(skills, id, xp)))) refresh();
}

addEventListener('keydown', e => {
  if (!world || e.ctrlKey || e.metaKey || e.altKey) return;
  const key = e.key.toLowerCase();
  if (['w', 'a', 's', 'd', 'shift'].includes(key)) {
    if (!hud.isOpen && !(key === 'shift' && e.target instanceof HTMLButtonElement)) keys.add(key);
    return;
  }
  if (e.repeat || (key === 'tab' && e.shiftKey)) return;
  if (key === 'i' || key === 'c' || key === 'tab' || (key === 'escape' && hud.isOpen)) {
    if (key === 'tab' && hud.isOpen) return;
    e.preventDefault();
    toggleInventory(key === 'c' ? 'crafting' : key === 'escape' ? undefined : 'inventory');
  } else if (key === 'm') {
    toggleMute();
  } else if (key === 'f') {
    toggleFlashlight();
  } else if (key >= '1' && key <= '5' && key.length === 1 && !hud.isOpen) {
    e.preventDefault();
    selectSlot(Number(key) - 1);
  } else if (key === 'e' && !hud.isOpen) {
    interact();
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

function updateAtmosphere(dt: number) {
  atmosphere.update(dt, { ...pos, y: world?.heightAt(pos.x, pos.z) ?? 0 }, aim);
  const danger = atmosphere.getDangerModifiers();
  audio.setAmbience({ rainIntensity: atmosphere.getState().rainIntensity, isNight: danger.isNight });
  world?.setLamps(atmosphere.getLampGlow());
  return danger;
}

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

  player.group.position.set(pos.x, world.heightAt(pos.x, pos.z), pos.z);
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

  if (player.moving) {
    footstepDistance += movedDist;
    if (footstepDistance >= (sprint ? 2.4 : 2.0)) {
      audio.playFootstep(world.surfaceAt(pos.x, pos.z));
      footstepDistance = 0;
    }
  }

  combat.update(dt);
  damageTimer = Math.max(0, damageTimer - dt);
  graceTimer = Math.max(0, graceTimer - dt);
  inventory.tick(dt, sprint && player.moving, !player.attackTimer);
  const danger = updateAtmosphere(dt);
  updateMobs(dt, world.mobs, pos, world.colliders, WORLD_LIMIT, damage => {
    if (graceTimer > 0 || !inventory.vitals.hp) return;
    inventory.changeVital('hp', -damage * (1 - inventory.armor));
    audio.playPlayerHurt();
    damageTimer = 0.4;
    graceTimer = 0.45;
    if (inventory.vitals.hp > 0) persist();
  }, danger, variant => audio.playZombieGroan(variant));
  for (const mob of world.mobs) mob.group.position.y = world.heightAt(mob.pos.x, mob.pos.z);
  if (inventory.vitals.hp <= 0) {
    const { stacks, ammo } = inventory.respawn();
    if (stacks.length || ammo) world.pickups.spawn({ ...pos, stacks, ammo, bag: true }, { fallback: pos });
    Object.assign(pos, RESPAWN);
    player.group.position.set(pos.x, world.heightAt(pos.x, pos.z), pos.z);
    player.attackTimer = 0;
    cam.initialized = false;
    graceTimer = 2;
    if (hud.isOpen) toggleInventory();
    hud.toast('Voltaste ao abrigo. Recupera o saco no local da morte.');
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
  world = await buildWorld(stations, saved.pickups, !saved.stations);
  atmosphere.registerLampPosts(world.lamps);
  if (inventory.migratedOverflow.length) dropOverflow(inventory.migratedOverflow);
  if (debug) {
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
      stations: () => stations.snapshot(),
      craft,
      setTime: hour => { atmosphere.setTimeOfDay(hour); updateAtmosphere(0); updateHud(0); },
      setWeather: weather => { atmosphere.setWeather(weather); updateAtmosphere(0); updateHud(0); },
      openTab: tab => {
        keys.clear();
        const open = hud.open(tab);
        updateHud(0);
        return open;
      },
      setPos: (x: number, z: number) => { pos.x = x; pos.z = z; cam.initialized = false; },
    };
    const params = new URLSearchParams(location.hash.slice('#debug'.length).replace(/^&/, ''));
    if (params.has('x')) pos.x = Number(params.get('x'));
    if (params.has('z')) pos.z = Number(params.get('z'));
    if (params.get('top') === '1') {
      cam.topDown = true;
      document.querySelector<HTMLElement>('#hud')!.hidden = true;
    }
    if (params.has('zoom')) setZoom(Number(params.get('zoom')));
    if (params.get('pause') === '1') paused = true;
    if (world.layoutIssues.length) console.warn('Layout:', world.layoutIssues);
    else console.info('Layout: sem sobreposições');
  }

  refresh();
  simulate(0);
  render();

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
