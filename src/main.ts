import './styles/index.css';
import * as THREE from 'three';
import { initRenderer, render, setZoom, cam, scene } from './scene';
import { buildWorld } from './world';
import { syncPlayerAppearance, type Gender } from './entities';
import { Combat } from './combat';
import { Hud } from './ui/hud';
import { warmIcons } from './ui/icons/item-thumbnails';
import { icon } from './ui/icons/ui-glyphs';
import { Inventory, loadGender, saveGame, saveGender, type SaveData } from './inventory';
import { ITEM_IDS, ITEMS } from './items';
import { CONTAINER_KINDS } from './containers';
import { audio } from './audio';
import { AtmosphereController } from './atmosphere';
import { STATION_ACTIONS, Stations } from './stations';
import {
  HideoutProduction, PRODUCTION_STATIONS, isProductionStation, offlineSummary, type OfflineReport,
} from './hideout';
import { Crafting } from './crafting';
import { SKILL_NAMES, createSkillsState, deserializeSkills, gainSkillXp, serializeSkills } from './skills';
import { BlackMarket } from './market';
import { QuestLog, type QuestEvent } from './quests';
import { createActions } from './game/actions';
import { installDebug } from './game/debug';
import { bindInput, type ControlState, type PointerState } from './game/input';
import { interactionTarget, promptFor } from './game/interaction';
import { createMotionState, createSimulation } from './game/simulation';
import { hoverPickupAt as updateWorldTooltip } from './game/tooltip';
import type { Vec2 } from './game/types';
import type { PanelTab } from './ui/panel/types';
import type { World } from './world';
import { showMenu } from './ui/menu';
import { applyUiSettings, loadUiSettings } from './ui/settings';
import {
  clearSession, DEFAULT_SEED, loadSession, loadSlot, migrateLegacySave,
  saveSession, saveSlot, slotExists, type SlotId,
} from './save/slots';

const debug = location.hash.startsWith('#debug');
applyUiSettings(loadUiSettings());

// Active save slot and loaded save data. The raid flow updates these fields.
let activeSlot: SlotId | null = null;
let saved: Partial<SaveData> = {};

if (debug) {
  void startGame(null, {});
} else {
  migrateLegacySave();
  const session = loadSession();
  if (session && slotExists(session.slot)) {
    void startGame(session.slot, loadSlot(session.slot) ?? {});
  } else {
    if (session) clearSession();
    showMenu();
  }
}

async function startGame(slot: SlotId | null, initialSave: Partial<SaveData>) {
  activeSlot = slot;
  saved = initialSave;
  const lights = initRenderer(document.getElementById('stage')!);
  const atmosphere = new AtmosphereController(scene, debug ? { ...lights, timeOfDay: 11, weather: 'limpo' } : lights);
  if (debug) atmosphere.setPaused(true);

  // Player state (continuous WASD movement relative to the screen).
  const pos: Vec2 = { x: 2, z: 6 };
  const aim: Vec2 = { x: 0, z: -1 };
  const inventory = new Inventory(saved.inventory);
  const stations = new Stations(saved.stations);
  const production = new HideoutProduction(stations, saved.production);
  const skills = deserializeSkills(typeof saved.skills === 'string' ? saved.skills : null) ?? createSkillsState();
  const quests = new QuestLog(saved.quests);
  const crafting = new Crafting(inventory, skills, stations);
  const market = new BlackMarket(saved.market);
  const combat = new Combat();
  const canvas = document.querySelector<HTMLCanvasElement>('#stage canvas')!;
  const pointer: PointerState = { x: 0, y: 0, inside: false };
  const control: ControlState = {
    keys: new Set(), controlDown: false, controlCombo: false, jogLatch: false, shiftHeldTime: 0, shiftTracked: false,
  };
  const motion = createMotionState();
  const clock = { lastFrame: performance.now() };
  let world: World | null = null;
  let paused = false;
  let equippedModel: string | null = null;
  let gender = loadGender();

  const shadowMaterial = new THREE.MeshBasicMaterial({
    color: 0x10140f, transparent: true, opacity: 0.28, depthWrite: false,
  });
  const playerShadow = new THREE.Mesh(new THREE.CircleGeometry(0.42, 24), shadowMaterial);
  playerShadow.rotation.x = -Math.PI / 2;
  scene.add(playerShadow);

  for (const event of ['pointerdown', 'keydown']) {
    addEventListener(event, () => { void audio.unlock(); }, { capture: true, once: true });
  }

  let hud!: Hud;
  const actions = createActions({
    getWorld: () => world, pos, inventory, crafting, skills, market, production,
    get hud() { return hud; },
    refresh, persist, updateHud, questEvent: recordQuestEvent,
  });
  hud = new Hud(inventory, crafting, market, {
    slot: actions.selectSlot, use: actions.useItem, reload: actions.reload, stow: actions.stow, assign: actions.assign,
    dropOne: actions.dropOne, split: actions.split, sort: actions.sort,
    pickup: actions.pickup, search: actions.search, takeAll: actions.takeAll, transfer: actions.transfer,
    toggle: toggleInventory, station: actions.useStation, craft: actions.craft, flashlight: toggleFlashlight, mute: toggleMute,
    gender: setGender, marketBuy: actions.marketBuy, marketSell: actions.marketSell,
  }, quests);
  hud.setGender(gender);

  const quitButton = document.getElementById('quit-menu') as HTMLButtonElement | null;
  if (quitButton) {
    quitButton.prepend(icon('close'));
    quitButton.hidden = debug;
    quitButton.addEventListener('click', () => quitToMenu());
  }

  const simulation = createSimulation({
    getWorld: () => world, pos, aim, inventory, control, motion, combat, atmosphere, hud, playerShadow, shadowMaterial,
    cam, pointer,
    isPaused: () => paused,
    render,
    persist,
    refresh,
    updateHud,
    toggleInventory,
    hoverPickupAt: hoverWorld,
  });

  bindInput({
    control, pointer, hud, canvas,
    ready: () => !!world,
    toggleInventory,
    toggleHelp: () => hud.toggleHelp(),
    helpOpen: () => hud.isHelpOpen,
    closeHelp: () => hud.closeHelp(),
    toggleQuests,
    questsOpen: () => hud.isQuestsOpen,
    closeQuests: () => hud.closeQuests(),
    toggleMute,
    toggleFlashlight,
    jump: simulation.jump,
    toggleCrouch: simulation.toggleCrouch,
    interact: actions.interact,
    reload: actions.reload,
    selectSlot: actions.selectSlot,
    attack,
    hover: hoverWorld,
    zoomBy: delta => setZoom(cam.zoom + delta),
    persist,
  });

  function persist() {
    if (!world) {
      motion.saveTimer = 0;
      return;
    }
    const now = Date.now();
    const data: SaveData = {
      inventory: inventory.snapshot(), pickups: world.pickups.snapshot(),
      skills: serializeSkills(skills), stations: stations.snapshot(),
      accessories: world.pickups.seededAccessories, containers: world.containers.save(),
      quests: quests.snapshot(), market: market.snapshot(), production: production.snapshot(),
      seed: saved.seed ?? DEFAULT_SEED,
      zone: saved.zone ?? 'hub',
      raidNumber: saved.raidNumber ?? 0,
      meta: {
        createdAt: saved.meta?.createdAt ?? now,
        updatedAt: now,
        ...(saved.meta?.playTimeMs !== undefined ? { playTimeMs: saved.meta.playTimeMs } : {}),
      },
    };
    if (activeSlot) {
      const stored = saveSlot(activeSlot, data);
      if (stored?.meta) data.meta = stored.meta;
    } else if (!location.hash.startsWith('#debug')) {
      // Legacy fallback for a debug page whose hash was cleared at runtime.
      saveGame(data);
      saveSlot(1, data);
      saveSession(1);
    }
    saved.seed = data.seed;
    saved.zone = data.zone;
    saved.raidNumber = data.raidNumber;
    saved.meta = data.meta;
    motion.saveTimer = 0;
  }

  function quitToMenu() {
    if (debug) return;
    persist();
    clearSession();
    history.replaceState(null, '', location.pathname + location.search);
    location.reload();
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

  function updateHud(dt: number) {
    if (world) recordQuestEvent({ type: 'position', x: pos.x, z: pos.z });
    market.update(dt);
    production.update(dt);
    const nearest = world?.pickups.update(dt, pos) ?? null;
    const nearby = world?.nearbyStations(pos) ?? [];
    const target = interactionTarget(world, pos, nearest, nearby[0]);
    const pendingLabel = target?.kind === 'station' && isProductionStation(target.at.kind)
      ? production.pendingLabel(target.at.kind) : null;
    hud.update(target && promptFor(target, pendingLabel), Math.min(1, motion.damageTimer * 2.8), atmosphere.getState(), audio.isMuted());
    if (world) hud.updateMinimap(world, pos, aim);
    if (hud.isOpen && world) {
      hud.updatePanel(nearby, world.pickups.nearby(pos).map(entry => ({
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

  function toggleQuests() {
    const open = hud.toggleQuests();
    audio.playUiClick();
    updateHud(0);
    return open;
  }

  function recordQuestEvent(event: QuestEvent) {
    const completions = quests.notify(event);
    if (!completions.length) return;
    for (const { quest } of completions) {
      const events = gainSkillXp(skills, quest.reward.skillId, quest.reward.xp);
      audio.playCraftSuccess();
      hud.toast(`Objective complete · ${quest.title} · +${quest.reward.xp} XP ${SKILL_NAMES[quest.reward.skillId]}`);
      for (const levelEvent of events) {
        if (levelEvent.type !== 'level-up') continue;
        audio.playSkillLevelUp();
        hud.toast(`${SKILL_NAMES[levelEvent.skillId]} · Level ${levelEvent.level}`);
      }
    }
    if (world) persist();
  }

  function toggleFlashlight() {
    atmosphere.setFlashlight(!atmosphere.getState().flashlightEnabled);
    simulation.updateAtmosphere(0);
    updateHud(0);
    if (paused) render();
  }

  function toggleMute() {
    audio.setMuted(!audio.isMuted());
    updateHud(0);
  }

  function hoverWorld(x: number, y: number) {
    updateWorldTooltip(world, pos, hud, canvas, x, y);
  }

  function claimPendingOnLoad() {
    for (const kind of PRODUCTION_STATIONS) {
      if (production.pendingOf(kind) > 0) production.claim(kind, inventory);
    }
  }

  function showOfflineSummary(report: OfflineReport) {
    if (report.elapsedMs < 1000) return;
    const leftover = PRODUCTION_STATIONS.reduce((total, kind) => total + production.pendingOf(kind), 0);
    hud.toast(offlineSummary(report, leftover));
  }

  function attack() {
    if (!world || hud.isModalOpen || !inventory.vitals.hp || !motion.grounded) return;
    if (combat.attack(world, inventory, pos, aim, message => hud.toast(message),
      (id, xp) => actions.reward(gainSkillXp(skills, id, xp)))) refresh();
  }

  world = await buildWorld(stations, saved.pickups, !saved.stations, saved.accessories, saved.containers);
  hud.setModels(world.models);
  if (gender !== 'male') world.setPlayerGender(gender);
  atmosphere.registerLampPosts(world.lamps);
  if (inventory.migratedOverflow.length) actions.dropStacks(inventory.migratedOverflow);
  const offline = production.takeOfflineReport();
  claimPendingOnLoad();
  if (debug) {
    installDebug({
      pos, aim, cam, setZoom, getWorld: () => world, hud, inventory, stations, atmosphere, quests, market, production,
      craft: actions.craft, pickupNearest: actions.pickupNearest, openNearestContainer: actions.openNearestContainer,
      toggleInventory, updateAtmosphere: simulation.updateAtmosphere, updateHud,
      simulate: simulation.simulate, attack, refresh, setGender, getGender: () => gender,
      setPaused: value => { paused = value; }, clock, keys: control.keys, motion, render,
    });
  }

  refresh();
  simulation.simulate(0);
  render();
  if (offline) showOfflineSummary(offline);

  function frame(now: number) {
    requestAnimationFrame(frame);
    const dt = Math.min(0.1, (now - clock.lastFrame) / 1000);
    clock.lastFrame = now;
    if (paused) return;
    simulation.simulate(dt);
    render();
  }
  requestAnimationFrame(frame);
  warmIcons([...CONTAINER_KINDS, ...ITEM_IDS, ...Object.keys(STATION_ACTIONS), 'loot_bag'], world.models);
}
