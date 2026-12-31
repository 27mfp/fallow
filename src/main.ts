import './style.css';
import * as THREE from 'three';
import { initRenderer, render, updateCamera, setZoom, cam, camera, screenRay, scene } from './scene';
import { buildWorld, RESPAWN, WORLD_LIMIT } from './world';
import { moveWithCollision } from './collision';
import {
  PLAYER_RADIUS, animPhase, playAnim, playUpperLoop, stopUpperAnim, syncPlayerAppearance, updateAnim, updateMobs, updatePlayerPose, visibleOutfit,
  type AnimSet, type Gender,
} from './entities';
import type { World } from './world';
import { Combat } from './combat';
import { Hud } from './hud';
import { warmIcons } from './icons';
import { HOTBAR_SIZE, Inventory, loadGender, loadSave, saveGame, saveGender, type SlotRef, type Stack } from './inventory';
import { ITEM_IDS, ITEMS, type BodySlot, type ItemId } from './items';
import type { PanelTab } from './panel';
import { pickupLabel, type Pickup } from './pickups';
import { CONTAINER_KINDS, containerPrompt, type Container } from './containers';
import { audio } from './audio';
import { AtmosphereController, type Weather } from './atmosphere';
import { STATION_ACTIONS, STATION_TAB, Stations, type StationPoint, type StationProp } from './stations';
import { Crafting } from './crafting';
import { createSkillsState, deserializeSkills, gainSkillXp, serializeSkills, SKILL_NAMES, type SkillXpEvent } from './skills';
import { canTransfer, type ItemSource, type ItemTarget } from './transfer';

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
  equip: (id: ItemId | null) => void;
  setAmmo: (amount: number) => void;
  screenOf: (x: number, z: number, y?: number) => { x: number; y: number };
  inventory: () => ReturnType<Inventory['snapshot']> & { weight: number; maxWeight: number };
  vitals: () => Readonly<Inventory['vitals']>;
  pickups: () => ReturnType<World['pickups']['snapshot']>;
  pickupNearest: () => boolean;
  containers: () => ReturnType<World['containers']['state']>;
  openNearestContainer: () => boolean;
  toggleInventory: () => boolean;
  stations: () => ReturnType<Stations['snapshot']>;
  craft: typeof craft;
  setTime: (hour: number) => void;
  setWeather: (weather: Weather) => void;
  openTab: (tab: PanelTab) => boolean;
  cutaway: () => ReturnType<World['cutawayState']>;
  setGender: (gender: Gender) => void;
  appearance: () => { gender: Gender; nodes: string[]; anim: string; armed: boolean };
  motion: () => {
    crouched: boolean; grounded: boolean; jumpHeight: number; speed: number;
    anim: string; timeScale: number; steps: number;
  };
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
const pointer = { x: 0, y: 0, inside: false };
let controlDown = false;
let controlCombo = false;
let world: World | null = null;
let paused = false;
let equippedModel: string | null = null;
let gender = loadGender();
let damageTimer = 0;
let graceTimer = 0;
let saveTimer = 0;
let crouched = false;
let grounded = true;
let jumpHeight = 0;
let jumpVelocity = 0;
let landTimer = 0;
// Escada de velocidade: andar por omissão; toque rápido de Shift alterna o trote;
// Shift premido é sprint. Com a stamina esgotada, o sprint cai ao trote até recuperar.
// A duração da pausa mede-se em tempo de jogo (`simulate`), para ser determinística.
let jogLatch = false;
let shiftHeldTime = 0;
let shiftTracked = false;
let exhausted = false;
const STAMINA_EXHAUSTED = 8;
const STAMINA_RECOVERED = 25;
let lastStepPhase: number | null = null;
let lastStepClip: string | null = null;
let stepCount = 0;
let currentSpeed = 0;
let currentTimeScale = 1;

const shadowMaterial = new THREE.MeshBasicMaterial({
  color: 0x10140f, transparent: true, opacity: 0.28, depthWrite: false,
});
const playerShadow = new THREE.Mesh(new THREE.CircleGeometry(0.42, 24), shadowMaterial);
playerShadow.rotation.x = -Math.PI / 2;
scene.add(playerShadow);

for (const event of ['pointerdown', 'keydown']) {
  addEventListener(event, () => { void audio.unlock(); }, { capture: true, once: true });
}

const hud = new Hud(inventory, crafting, {
  slot: selectSlot, use: useItem, reload, stow, assign, dropOne, pickup, search, takeAll, transfer,
  toggle: toggleInventory, station: useStation, craft, flashlight: toggleFlashlight, mute: toggleMute,
  gender: setGender,
});
hud.setGender(gender);

function persist() {
  if (world) saveGame({
    inventory: inventory.snapshot(), pickups: world.pickups.snapshot(),
    skills: serializeSkills(skills), stations: stations.snapshot(),
    accessories: world.pickups.seededAccessories, containers: world.containers.save(),
  });
  saveTimer = 0;
}

function refresh() {
  hud.hideWorldTip();
  const model = inventory.equipped ? ITEMS[inventory.equipped].model : null;
  if (world && model !== equippedModel) {
    world.equip(model);
    equippedModel = model;
  }
  if (world) syncPlayerAppearance(world.player, inventory, gender);
  updateHud(0);
  persist();
}

function setGender(next: Gender) {
  if (!world || next === gender) return;
  gender = next;
  world.setPlayerGender(gender);
  syncPlayerAppearance(world.player, inventory, gender);
  hud.setGender(gender);
  saveGender(gender);
  audio.playUiClick();
  if (paused) render();
}

type Interaction =
  | { kind: 'pickup'; at: Pickup } | { kind: 'container'; at: Container } | { kind: 'station'; at: StationPoint };

/** O alvo mais próximo. Um móvel vazio só conta quando não há mais nada ao alcance. */
function interactionTarget(pickup: Pickup | null, station: StationPoint | undefined): Interaction | null {
  const container = world?.containers.nearest(pos);
  const targets: Interaction[] = [];
  if (pickup) targets.push({ kind: 'pickup', at: pickup });
  if (container?.items.length) targets.push({ kind: 'container', at: container });
  if (station) targets.push({ kind: 'station', at: station });
  const distance = ({ at }: Interaction) => Math.hypot(at.x - pos.x, at.z - pos.z);
  if (targets.length) return targets.reduce((best, target) => distance(target) < distance(best) ? target : best);
  return container ? { kind: 'container', at: container } : null;
}

function promptFor(target: Interaction) {
  switch (target.kind) {
    case 'pickup': return { label: `Apanhar ${pickupLabel(target.at)}`, icon: target.at.bag ? 'loot_bag' : target.at.stacks[0].id };
    case 'container': return { label: containerPrompt(target.at), icon: target.at.kind };
    case 'station': return { label: STATION_ACTIONS[target.at.kind], icon: target.at.kind };
  }
}

function updateHud(dt: number) {
  const nearest = world?.pickups.update(dt, pos) ?? null;
  const stations = world?.nearbyStations(pos) ?? [];
  const target = interactionTarget(nearest, stations[0]);
  hud.update(target && promptFor(target), Math.min(1, damageTimer * 2.8), atmosphere.getState(), audio.isMuted());
  if (hud.isOpen && world) {
    hud.updatePanel(stations, world.pickups.nearby(pos).map(entry => ({
      entry, reachable: world!.pickups.reachable(pos, entry),
    })), world.containers.nearby(pos));
  }
}

function toggleInventory(tab?: PanelTab) {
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

function reject(message: string) {
  hud.toast(message);
  audio.playError();
  return false;
}

function playPickup(id?: ItemId) {
  const item = id && ITEMS[id];
  audio.playPickup(item && (item.equipSlot || id === 'cloth_rags') ? 'cloth'
    : id === 'blueprint' || id === 'book' ? 'paper' : item && (item.weapon || id === 'gpu') ? 'metal' : 'default');
}

function pickup(entry: Pickup) {
  if (!world?.pickups.nearby(pos).includes(entry) || !world.pickups.reachable(pos, entry)) return false;
  if (!inventory.collect(entry.stacks)) return reject('Sem slots livres ou acima do limite de peso.');
  inventory.ammo += entry.ammo ?? 0;
  world.pickups.remove(entry);
  playPickup(entry.stacks[0]?.id);
  hud.toast(`Recolhido · ${pickupLabel(entry)}`);
  refresh();
  return true;
}

function pickupNearest() {
  const entry = world?.pickups.nearest(pos);
  return entry ? pickup(entry) : false;
}

function containerInReach(id: string) {
  return world?.containers.nearby(pos).find(entry => entry.id === id);
}

/** Revista um móvel. O conteúdo aparece na coluna central do inventário. */
function search(id: string) {
  if (!world || !containerInReach(id)) return;
  world.containers.markSearched(id);
  audio.playPickup();
  updateHud(0);
  persist();
}

function openContainer(entry: Container) {
  hud.openContainer(entry.id);
  search(entry.id);
}

function openNearestContainer() {
  const entry = world?.containers.nearest(pos);
  if (!entry) return false;
  openContainer(entry);
  return true;
}

function takeAll(id: string) {
  const entry = containerInReach(id);
  if (!world || !entry) return;
  const taken = world.containers.takeAll(id, inventory);
  if (!taken.length) {
    reject('Sem slots livres ou acima do limite de peso.');
    return;
  }
  playPickup(taken[0].id);
  hud.toast(entry.items.length ? 'Sem espaço para o resto.' : `Recolhido · ${entry.label}`);
  refresh();
}

function storeIn(id: string, ...stacks: Stack[]) {
  if (!world || !containerInReach(id) || !world.containers.deposit(id, ...stacks)) return false;
  world.containers.markSearched(id);
  return true;
}

function dropStacks(stacks: Stack[]) {
  return world?.pickups.spawn({ ...pos, stacks, bag: stacks.length > 1 }, { fallback: pos }) ?? false;
}

function changeClothing(slot: BodySlot, options: Omit<NonNullable<Parameters<Inventory['changeClothing']>[1]>, 'drop'>) {
  let dropped = false;
  const changed = inventory.changeClothing(slot, {
    ...options,
    drop: stacks => {
      dropped = dropStacks(stacks);
      return dropped;
    },
  });
  if (changed && dropped && !options.discard) hud.toast('O excedente ficou no chão.');
  return changed;
}

/** Aplica o destino a uma pilha que já está no inventário. */
function transferCell(ref: SlotRef, stack: Stack, target: ItemTarget) {
  switch (target.kind) {
    case 'cell': return inventory.move(ref, target.ref);
    case 'container': return inventory.moveTo(ref, target.container);
    case 'pockets': return inventory.moveTo(ref);
    case 'body': return changeClothing(target.slot, { from: ref });
    case 'hands': return inventory.equipWeapon(stack.id);
    case 'hotbar': return inventory.assignSlot(target.index, stack.id);
    case 'ground': return dropStacks([{ ...stack }]) && inventory.takeStack(ref);
    case 'storage': return storeIn(target.container, { ...stack }) && inventory.takeStack(ref);
  }
}

/** Entrega no destino uma pilha vinda do chão ou de um móvel. */
function receive(stack: Stack, target: ItemTarget) {
  if (target.kind === 'storage') return storeIn(target.container, stack);
  const taken = target.kind === 'cell' ? inventory.addTo(stack, target.ref.container, target.ref.index)
    : target.kind === 'container' ? inventory.addTo(stack, target.container)
      : target.kind === 'body' ? changeClothing(target.slot, { item: stack.id })
        : inventory.collect([stack]);
  if (!taken) return false;
  if (target.kind === 'hands') inventory.equipWeapon(stack.id);
  if (target.kind === 'hotbar') inventory.assignSlot(target.index, stack.id);
  return true;
}

function takeFromGround(entry: Pickup, index: number, target: ItemTarget) {
  const stack = { ...entry.stacks[index] };
  if (!world || !receive(stack, target)) return false;
  inventory.ammo += entry.ammo ?? 0;
  entry.ammo = 0;
  world.pickups.take(entry, index);
  playPickup(stack.id);
  return true;
}

function takeFromContainer(entry: Container, index: number, target: ItemTarget) {
  const stack = { ...entry.items[index] };
  if (!world || !receive(stack, target)) return false;
  world.containers.take(entry.id, index);
  playPickup(stack.id);
  return true;
}

function transferClothing(slot: BodySlot, target: ItemTarget) {
  // A peça e o que tiver nos bolsos entram juntos no móvel.
  if (target.kind === 'storage') {
    return inventory.changeClothing(slot, { discard: true, drop: stacks => storeIn(target.container, ...stacks) });
  }
  if (target.kind === 'ground') return changeClothing(slot, { discard: true });
  if (target.kind === 'pockets') return changeClothing(slot, {});
  const into = target.kind === 'cell' ? target.ref.container : target.kind === 'container' ? target.container : undefined;
  return !!into && changeClothing(slot, { into });
}

function transferShortcut(index: number, id: ItemId, target: ItemTarget) {
  if (target.kind === 'hotbar') return inventory.assignSlot(target.index, id);
  if (target.kind === 'hands') return inventory.equipWeapon(id);
  return inventory.assignSlot(index, null);
}

/** Ponto único para arrastar, duplo clique e menu de opções. */
function transfer(source: ItemSource, target: ItemTarget): boolean {
  if (!world || !canTransfer(source, target, inventory)) return false;
  let moved: boolean;
  if (source.kind === 'ground') {
    const entry = world.pickups.nearby(pos).find(({ id }) => id === source.entry);
    if (!entry || entry.stacks[source.index]?.id !== source.id) return false;
    if (!world.pickups.reachable(pos, entry)) return reject('Não consegues chegar a este item.');
    moved = takeFromGround(entry, source.index, target);
  } else if (source.kind === 'storage') {
    const entry = containerInReach(source.container);
    if (entry?.items[source.index]?.id !== source.id) return false;
    moved = takeFromContainer(entry, source.index, target);
  } else if (source.kind === 'cell') {
    const stack = inventory.stackAt(source.ref);
    if (stack?.id !== source.id) return false;
    moved = transferCell(source.ref, stack, target);
  } else if (source.kind === 'body') {
    if (inventory.equippedClothing(source.slot) !== source.id) return false;
    moved = transferClothing(source.slot, target);
  } else {
    moved = transferShortcut(source.index, source.id, target);
  }
  if (!moved) return reject('Sem espaço no destino ou acima do limite de peso.');
  if (source.kind !== 'ground' && source.kind !== 'storage') audio.playUiClick();
  refresh();
  return true;
}

function dropOne(ref: SlotRef) {
  const stack = inventory.stackAt(ref);
  if (!stack || !dropStacks([{ id: stack.id, quantity: 1 }])) return;
  inventory.takeOne(ref);
  audio.playUiClick();
  refresh();
}

function assign(index: number, id: ItemId | null) {
  if (inventory.assignSlot(index, id)) refresh();
}

function stow() {
  if (inventory.stowWeapon()) refresh();
}

function reload() { useItem('ammo_box'); }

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
  if (target.kind === 'pickup') pickup(target.at);
  else if (target.kind === 'container') openContainer(target.at);
  else useStation(target.at.kind);
}

function useStation(kind: StationProp) {
  if (kind === 'bed') {
    inventory.changeVital('energy', 100);
    inventory.changeVital('stamina', 100);
    hud.toast('Descansaste. Energia e stamina recuperadas.');
    refresh();
  } else {
    hud.open('crafting', STATION_TAB[kind]);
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

function hoverPickupAt(x: number, y: number) {
  if (!world || hud.isOpen) {
    hud.hideWorldTip();
    canvas.style.cursor = '';
    return;
  }
  const hit = screenRay(x, y);
  const candidate = hit ? world.pickups.pickAt(hit.x, hit.z) : null;
  const entry = candidate && world.pickups.reachable(pos, candidate) ? candidate : null;
  if (!entry) {
    hud.hideWorldTip();
    canvas.style.cursor = '';
    return;
  }
  canvas.style.cursor = 'pointer';
  if (entry.bag || !entry.stacks.length) {
    const ammo = entry.ammo ? ` · ${entry.ammo} balas` : '';
    hud.showWorldTip(`bag:${entry.id}`, 'Saco de saque', `${entry.stacks.length} pilhas${ammo}`,
      'Larga o saco para apanhar o conteúdo.', x, y);
    return;
  }
  const first = entry.stacks[0];
  const item = ITEMS[first.id];
  const meta = [`×${first.quantity}`, `${item.weight.toFixed(2)} kg`];
  if (item.weapon) {
    const weapon = item.weapon;
    meta.push(`Dano ${weapon.damage} · Alcance ${weapon.range} m`);
    if (weapon.kind === 'ranged') {
      meta.push(`${weapon.ammoCost} bala(s)`);
      if (weapon.pellets && weapon.pellets > 1) meta.push(`${weapon.pellets} chumbos`);
    }
  }
  if (item.containerSlots) meta.push(`${item.containerSlots} slots`);
  if (item.damageReduction) meta.push(`-${Math.round(item.damageReduction * 100)}% dano`);
  if (item.carryBonus) meta.push(`+${item.carryBonus} kg`);
  if (item.speedBonus) meta.push(`+${Math.round(item.speedBonus * 100)}% velocidade`);
  if (item.consume) {
    const effect = item.consume;
    const parts: string[] = [];
    if (effect.hp) parts.push(`+${effect.hp} vida`);
    if (effect.hunger) parts.push(`+${effect.hunger} fome`);
    if (effect.thirst) parts.push(`+${effect.thirst} sede`);
    if (effect.energy) parts.push(`+${effect.energy} energia`);
    if (parts.length) meta.push(parts.join(' · '));
  }
  hud.showWorldTip(`${entry.id}:${first.id}:${first.quantity}`, item.name, meta.join(' · '), item.description, x, y);
}

function attack() {
  if (!world || hud.isOpen || !inventory.vitals.hp || !grounded) return;
  if (combat.attack(world, inventory, pos, aim, message => hud.toast(message),
    (id, xp) => reward(gainSkillXp(skills, id, xp)))) refresh();
}

function isEditableTarget(target: EventTarget | null) {
  return target instanceof HTMLElement && (target.isContentEditable ||
    target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement);
}

addEventListener('focusin', e => {
  if (isEditableTarget(e.target)) {
    keys.clear();
    shiftHeldTime = 0;
    shiftTracked = false;
  }
});

addEventListener('keydown', e => {
  const key = e.key.toLowerCase();
  if (key === 'control') {
    if (isEditableTarget(e.target)) return;
    e.preventDefault();
    if (!e.repeat) {
      controlDown = true;
      controlCombo = false;
    }
    return;
  }
  if (e.ctrlKey || e.metaKey || e.altKey) {
    if (e.ctrlKey) controlCombo = true;
    return;
  }
  if (isEditableTarget(e.target)) return;
  const onButton = e.target instanceof HTMLButtonElement;
  const spaceOnPanel = onButton && hud.isOpen;
  // O Tab pertence ao inventário; Espaço salta durante o jogo e ativa botões com um painel aberto.
  if (key === 'tab' || (key === ' ' && !spaceOnPanel)) e.preventDefault();
  if (!world) return;
  if (['w', 'a', 's', 'd', 'shift'].includes(key)) {
    // WASD continua a mover o personagem com inventário, crafting ou contentor aberto.
    if (!(key === 'shift' && onButton)) {
      if (key === 'shift' && !e.repeat && !keys.has('shift')) {
        shiftHeldTime = 0;
        shiftTracked = true;
      }
      keys.add(key);
    }
    return;
  }
  if (e.repeat) return;
  const digit = Number(key);
  if (key === 'tab' || key === 'i' || (key === 'escape' && hud.isOpen)) {
    toggleInventory();
  } else if (key === 'c') {
    toggleInventory('crafting');
  } else if ((key === ' ' || e.code === 'Space') && !spaceOnPanel) {
    jump();
  } else if (key === 'm') {
    toggleMute();
  } else if (key === 'f') {
    toggleFlashlight();
  } else if (Number.isInteger(digit) && digit >= 1 && digit <= HOTBAR_SIZE) {
    if (hud.isOpen) hud.assignHovered(digit - 1);
    else selectSlot(digit - 1);
  } else if (key === 'e' && !hud.isOpen) {
    interact();
  } else if (key === 'r') {
    reload();
  }
});
addEventListener('keyup', e => {
  const key = e.key.toLowerCase();
  keys.delete(key);
  if (key === 'shift' && shiftTracked) {
    // Toque rápido de Shift alterna o trote; segurar é sprint e não mexe no trote.
    if (shiftHeldTime < SPRINT_MIN_HOLD) jogLatch = !jogLatch;
    shiftHeldTime = 0;
    shiftTracked = false;
  }
  if (key === 'control' && controlDown) {
    controlDown = false;
    if (!controlCombo) toggleCrouch();
  }
});
addEventListener('blur', () => {
  keys.clear();
  controlDown = false;
  shiftHeldTime = 0;
  shiftTracked = false;
});
addEventListener('pagehide', persist);

canvas.addEventListener('wheel', e => {
  if (hud.isOpen) return;
  e.preventDefault();
  setZoom(cam.zoom + e.deltaY * 0.01);
}, { passive: false });

canvas.addEventListener('pointermove', e => {
  pointer.x = e.clientX;
  pointer.y = e.clientY;
  pointer.inside = true;
  hoverPickupAt(e.clientX, e.clientY);
});
canvas.addEventListener('pointerleave', () => {
  pointer.inside = false;
  hud.hideWorldTip();
  canvas.style.cursor = '';
});
canvas.addEventListener('pointerdown', e => {
  if (e.button !== 0 || hud.isOpen) return;
  if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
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

// Velocidades alinhadas às passadas medidas nos clips CC0 Quaternius:
// ~1,39 m por ciclo de Walk (32f, 1,04 m/s natural), ~2,55 m de Jog (22f), ~2,65 m de Run (16f)
// e ~1,18 m de CrouchWalk (48f). O timeScale sai da velocidade real para os pés não deslizarem.
const WALK_SPEED = 1.4;
const JOG_SPEED = 2.8;
const RUN_SPEED = 4.34;
const CROUCH_SPEED = 0.90;
const WALK_CYCLE = 1.388;
const JOG_CYCLE = 2.55;
const RUN_CYCLE = 2.65;
const CROUCH_CYCLE = 1.18;
const WALK_CLIP = 32 / 24;
const JOG_CLIP = 22 / 24;
const RUN_CLIP = 16 / 24;
const CROUCH_CLIP = 48 / 24;
const WALK_NATURAL = WALK_CYCLE / WALK_CLIP;
const JOG_NATURAL = JOG_CYCLE / JOG_CLIP;
const RUN_NATURAL = RUN_CYCLE / RUN_CLIP;
const CROUCH_NATURAL = CROUCH_CYCLE / CROUCH_CLIP;
const STEP_CONTACTS: Record<string, readonly number[]> = {
  Walk: [0.125, 0.625], Jog: [0.09, 0.59], Run: [0.06, 0.56], CrouchWalk: [0.08, 0.58],
};
const LOCOMOTION = new Set(['Walk', 'Jog', 'Run', 'CrouchWalk']);
const JUMP_VELOCITY = 4.2;
const JUMP_GRAVITY = 12;
const SPRINT_MIN_HOLD = 0.25;

function toggleCrouch() {
  if (!world || !grounded) return;
  crouched = !crouched;
  hud.toast(crouched ? 'Agachado' : 'De pé');
  updateHud(0);
  if (paused) render();
}

function jump() {
  if (!world || !grounded || !inventory.vitals.hp || world.player.attackTimer > 0) return;
  crouched = false;
  grounded = false;
  landTimer = 0;
  jumpHeight = 0;
  jumpVelocity = JUMP_VELOCITY;
  stopUpperAnim(world.player.anim, 0.05);
  playAnim(world.player.anim, 'Jump', { once: true, fade: 0.05 });
  if (paused) render();
}

function syncWalkPhase(set: AnimSet | null, name: string, phase: number) {
  const action = (set?.usingLower ? set.lowerActions.get(name) : set?.actions.get(name)) ?? set?.actions.get(name);
  if (!action) return;
  const duration = action.getClip().duration;
  if (duration > 0) action.time = Math.max(0, Math.min(0.9999, phase)) * duration;
}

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

  const input = moveInput();
  if (keys.has('shift')) shiftHeldTime += dt;
  if (inventory.vitals.stamina <= STAMINA_EXHAUSTED) exhausted = true;
  else if (inventory.vitals.stamina >= STAMINA_RECOVERED) exhausted = false;
  const wantsSprint = keys.has('shift') && !crouched && shiftHeldTime >= SPRINT_MIN_HOLD;
  const sprint = wantsSprint && !exhausted && inventory.vitals.energy > 0;
  // Stamina esgotada a meio do sprint: cai ao trote até recuperar (histerese evita oscilar).
  const jog = !crouched && !sprint && (jogLatch || exhausted || (wantsSprint && !sprint));
  const maxSpeed = (crouched ? CROUCH_SPEED : sprint ? RUN_SPEED : jog ? JOG_SPEED : WALK_SPEED)
    * inventory.speedMultiplier;
  const ox = pos.x, oz = pos.z;
  moveWithCollision(pos, input.x * maxSpeed * dt, input.z * maxSpeed * dt, PLAYER_RADIUS, world.colliders, WORLD_LIMIT);
  const movedDist = Math.hypot(pos.x - ox, pos.z - oz);
  player.moving = movedDist > 1e-4;
  const actualSpeed = dt > 0 ? movedDist / dt : 0;
  currentSpeed = actualSpeed;
  if (input.x || input.z) {
    aim.x = input.x;
    aim.z = input.z;
  }

  if (!grounded) {
    jumpHeight += jumpVelocity * dt;
    jumpVelocity -= JUMP_GRAVITY * dt;
    if (jumpHeight <= 0 && jumpVelocity < 0) {
      jumpHeight = 0;
      jumpVelocity = 0;
      grounded = true;
      landTimer = player.moving ? 0 : 0.50;
      if (landTimer > 0 && player.anim?.actions.has('JumpLand')) {
        playAnim(player.anim, 'JumpLand', { once: true, fade: 0.05, timeScale: 1.5 });
      }
      audio.playFootstep(world.surfaceAt(pos.x, pos.z), 0.28);
    }
  } else if (landTimer > 0) {
    landTimer = player.moving ? 0 : Math.max(0, landTimer - dt);
  }

  const ground = world.heightAt(pos.x, pos.z);
  player.group.position.set(pos.x, ground + jumpHeight, pos.z);
  if (aim.x || aim.z) player.group.rotation.y = Math.atan2(aim.x, aim.z);
  playerShadow.position.set(pos.x, ground + 0.012, pos.z);
  const shrink = Math.max(0.55, 1 - jumpHeight * 0.45);
  playerShadow.scale.set(shrink, shrink, 1);
  shadowMaterial.opacity = 0.28 * Math.max(0.35, 1 - jumpHeight * 0.7);

  const previousAnim = player.anim?.current ?? '';
  const previousPhase = lastStepPhase;
  let animTimeScale = 1;
  if (player.attackTimer > 0) {
    player.attackTimer = Math.max(0, player.attackTimer - dt);
    if (player.attackTimer === 0) {
      stopUpperAnim(player.anim, 0.12);
      player.attackUpperOnly = false;
      player.attackClip = '';
    }
  }
  const attackingFull = player.attackTimer > 0 && !player.attackUpperOnly;
  const attackingUpper = player.attackTimer > 0 && player.attackUpperOnly;
  // Com pistola equipada (personagens UAL), a postura de mira substitui o Idle e o tronco em marcha.
  const pistol = !crouched && inventory.equipped === 'pistol' && Boolean(player.anim?.actions.has('PistolIdle'));
  if (!pistol && player.anim?.upper === 'PistolIdle') stopUpperAnim(player.anim, 0.12);
  const lowerOnly = attackingUpper || pistol;

  if (attackingFull) {
    // Ataque parado: o clip de corpo inteiro controla tronco e pernas.
  } else if (!grounded) {
    if (player.anim?.current !== 'Jump') playAnim(player.anim, 'Jump', { once: true, fade: 0.05 });
  } else if (landTimer > 0 && !attackingUpper) {
    if (player.anim?.current !== 'JumpLand' && player.anim?.actions.has('JumpLand')) {
      playAnim(player.anim, 'JumpLand', { once: true, fade: 0.05, timeScale: 1.5 });
    }
    animTimeScale = 1.5;
  } else if (crouched) {
    if (player.moving) {
      animTimeScale = Math.max(0.5, Math.min(2.2, actualSpeed / CROUCH_NATURAL));
      playAnim(player.anim, 'CrouchWalk', { timeScale: animTimeScale, lowerOnly: attackingUpper });
      if (LOCOMOTION.has(previousAnim) && previousPhase !== null) syncWalkPhase(player.anim, 'CrouchWalk', previousPhase);
    } else {
      playAnim(player.anim, 'CrouchIdle', { lowerOnly: attackingUpper });
    }
  } else if (player.moving && sprint) {
    animTimeScale = Math.max(0.6, Math.min(2.4, actualSpeed / RUN_NATURAL));
    playAnim(player.anim, 'Run', { timeScale: animTimeScale, lowerOnly });
    if (LOCOMOTION.has(previousAnim) && previousPhase !== null) syncWalkPhase(player.anim, 'Run', previousPhase);
  } else if (player.moving && jog) {
    animTimeScale = Math.max(0.6, Math.min(2.2, actualSpeed / JOG_NATURAL));
    playAnim(player.anim, 'Jog', { timeScale: animTimeScale, lowerOnly });
    if (LOCOMOTION.has(previousAnim) && previousPhase !== null) syncWalkPhase(player.anim, 'Jog', previousPhase);
  } else if (player.moving) {
    animTimeScale = Math.max(0.4, Math.min(2.6, actualSpeed / WALK_NATURAL));
    playAnim(player.anim, 'Walk', { timeScale: animTimeScale, lowerOnly });
    if (LOCOMOTION.has(previousAnim) && previousPhase !== null) syncWalkPhase(player.anim, 'Walk', previousPhase);
  } else if (pistol) {
    playAnim(player.anim, 'PistolIdle', { lowerOnly: attackingUpper });
  } else {
    playAnim(player.anim, 'Idle', { lowerOnly: attackingUpper });
  }
  if (pistol && player.moving && !attackingUpper && grounded && landTimer <= 0) {
    playUpperLoop(player.anim, 'PistolIdle', { timeScale: 1 });
  }
  currentTimeScale = animTimeScale;
  updateAnim(player.anim, dt);
  updatePlayerPose(player, dt);

  const stepClip = !grounded || attackingFull || !player.moving ? null
    : crouched ? 'CrouchWalk' : sprint ? 'Run' : jog ? 'Jog' : 'Walk';
  const phase = stepClip ? animPhase(player.anim, stepClip) : null;
  if (phase === null || !stepClip) {
    lastStepPhase = null;
    lastStepClip = null;
  } else {
    if (lastStepClip !== stepClip) {
      lastStepClip = stepClip;
      lastStepPhase = null;
    }
    if (lastStepPhase !== null) {
      const wrapped = phase < lastStepPhase;
      for (const contact of STEP_CONTACTS[stepClip]) {
        const crossed = (lastStepPhase < phase && contact > lastStepPhase && contact <= phase) ||
          (wrapped && (contact > lastStepPhase || contact <= phase));
        if (crossed) {
          stepCount++;
          audio.playFootstep(world.surfaceAt(pos.x, pos.z), crouched ? 0.18 : sprint ? 0.38 : jog ? 0.34 : 0.32);
        }
      }
    }
    lastStepPhase = phase;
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
  }, danger, variant => audio.playZombieGroan(variant), crouched);
  for (const mob of world.mobs) mob.group.position.y = world.heightAt(mob.pos.x, mob.pos.z);
  if (inventory.vitals.hp <= 0) {
    const { stacks, ammo } = inventory.respawn();
    if (stacks.length || ammo) world.pickups.spawn({ ...pos, stacks, ammo, bag: true }, { fallback: pos });
    Object.assign(pos, RESPAWN);
    crouched = false;
    grounded = true;
    jumpHeight = 0;
    jumpVelocity = 0;
    lastStepPhase = null;
    lastStepClip = null;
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
  if (pointer.inside) hoverPickupAt(pointer.x, pointer.y);
}

let lastFrame = performance.now();

async function start() {
  world = await buildWorld(stations, saved.pickups, !saved.stations, saved.accessories, saved.containers);
  hud.setModels(world.models);
  if (gender !== 'male') world.setPlayerGender(gender);
  atmosphere.registerLampPosts(world.lamps);
  if (inventory.migratedOverflow.length) dropStacks(inventory.migratedOverflow);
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
      containers: () => world!.containers.state(),
      openNearestContainer,
      toggleInventory,
      stations: () => stations.snapshot(),
      craft,
      setTime: hour => { atmosphere.setTimeOfDay(hour); updateAtmosphere(0); updateHud(0); },
      setWeather: weather => { atmosphere.setWeather(weather); updateAtmosphere(0); updateHud(0); },
      openTab: tab => {
        const open = hud.open(tab);
        updateHud(0);
        return open;
      },
      cutaway: () => world!.cutawayState(),
      setGender,
      appearance: () => ({
        gender, nodes: visibleOutfit(world!.player), anim: world!.player.anim?.current ?? '',
        armed: world!.player.grip.children.length > 0,
      }),
      motion: () => ({
        crouched, grounded, jumpHeight, speed: currentSpeed,
        anim: world!.player.anim?.upper || world!.player.anim?.current || '',
        timeScale: currentTimeScale, steps: stepCount,
      }),
      setPos: (x: number, z: number) => { pos.x = x; pos.z = z; cam.initialized = false; },
      equip: id => {
        if (id && ITEMS[id].weapon) {
          inventory.equipped = id;
          inventory.revision++;
        } else if (!id) inventory.stowWeapon();
        refresh();
      },
      setAmmo: amount => { inventory.ammo = Math.max(0, Math.floor(amount)); refresh(); },
      screenOf: (x, z, y = 0.2) => {
        const v = new THREE.Vector3(x, y, z).project(camera);
        return { x: (v.x + 1) / 2 * innerWidth, y: (1 - v.y) / 2 * innerHeight };
      },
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
  warmIcons([...CONTAINER_KINDS, ...ITEM_IDS, ...Object.keys(STATION_ACTIONS), 'loot_bag'], world.models);
}

start();
