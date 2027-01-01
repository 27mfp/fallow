import * as THREE from 'three';
import type { AtmosphereController, Weather } from '../atmosphere';
import { visibleOutfit, type Gender } from '../entities';
import type { Inventory } from '../inventory';
import { ITEMS, type ItemId } from '../items';
import type { HideoutProduction } from '../hideout';
import type { BlackMarket } from '../market';
import type { QuestLog } from '../quests';
import { camera } from '../scene';
import type { cam, setZoom } from '../scene';
import type { Stations } from '../stations';
import type { Hud } from '../ui/hud';
import type { PanelTab } from '../ui/panel/types';
import type { World } from '../world';
import type { MotionState } from './simulation';
import type { Vec2 } from './types';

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
  toggleInventory: () => boolean | void;
  stations: () => ReturnType<Stations['snapshot']>;
  quests: () => ReturnType<QuestLog['snapshot']> & {
    active: string | null;
    total: number;
    progress: ReturnType<QuestLog['activeProgress']>;
  };
  market: () => ReturnType<BlackMarket['snapshot']>;
  marketDay: (day: number) => void;
  production: () => ReturnType<HideoutProduction['debugState']>;
  productionAdvance: (ms: number) => void;
  craft: (id: string) => unknown;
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

export interface DebugDeps {
  pos: Vec2;
  aim: Vec2;
  cam: typeof cam;
  setZoom: (z: number) => void;
  getWorld(): World | null;
  hud: Hud;
  inventory: Inventory;
  stations: Stations;
  quests: QuestLog;
  atmosphere: AtmosphereController;
  market: BlackMarket;
  production: HideoutProduction;
  craft: (id: string) => unknown;
  pickupNearest(): boolean;
  openNearestContainer(): boolean;
  toggleInventory(): boolean | void;
  updateAtmosphere(dt: number): unknown;
  updateHud(dt: number): void;
  simulate(dt?: number, frames?: number): void;
  attack(): void;
  refresh(): void;
  setGender(gender: Gender): void;
  getGender(): Gender;
  setPaused(value: boolean): void;
  clock: { lastFrame: number };
  keys: Set<string>;
  motion: MotionState;
  render(): void;
}

export function installDebug(deps: DebugDeps) {
  const { pos, aim, inventory, hud } = deps;
  const world = () => deps.getWorld()!;
  window.__zm = {
    pos, aim, cam: deps.cam, setZoom: deps.setZoom,
    layout: world().layoutIssues,
    footprints: world().footprints,
    entities: () => world().mobs.map(m => ({
      kind: m.kind, x: +m.pos.x.toFixed(2), z: +m.pos.z.toFixed(2), mode: m.mode, anim: m.anim?.current ?? '',
    })),
    pause: () => deps.setPaused(true),
    resume: () => { deps.setPaused(false); deps.clock.lastFrame = performance.now(); },
    step: (dt = 1 / 60, frames = 1) => {
      for (let i = 0; i < frames; i++) deps.simulate(dt);
      deps.render();
    },
    setInput: ks => { deps.keys.clear(); for (const k of ks) deps.keys.add(k); },
    attack: deps.attack,
    inventory: () => ({ ...inventory.snapshot(), weight: inventory.getTotalWeight(), maxWeight: inventory.maxWeight }),
    vitals: () => ({ ...inventory.vitals }),
    pickups: () => world().pickups.snapshot(),
    pickupNearest: deps.pickupNearest,
    containers: () => world().containers.state(),
    openNearestContainer: deps.openNearestContainer,
    toggleInventory: deps.toggleInventory,
    stations: () => deps.stations.snapshot(),
    quests: () => ({
      ...deps.quests.snapshot(),
      active: deps.quests.active?.id ?? null,
      total: deps.quests.total,
      progress: deps.quests.activeProgress(),
    }),
    market: () => deps.market.snapshot(),
    marketDay: day => { deps.market.advanceToDay(day); deps.updateHud(0); },
    production: () => deps.production.debugState(),
    productionAdvance: ms => { deps.production.advance(ms); deps.refresh(); },
    craft: deps.craft,
    setTime: hour => { deps.atmosphere.setTimeOfDay(hour); deps.updateAtmosphere(0); deps.updateHud(0); },
    setWeather: weather => { deps.atmosphere.setWeather(weather); deps.updateAtmosphere(0); deps.updateHud(0); },
    openTab: tab => {
      const open = hud.open(tab);
      deps.updateHud(0);
      return open;
    },
    cutaway: () => world().cutawayState(),
    setGender: deps.setGender,
    appearance: () => ({
      gender: deps.getGender(), nodes: visibleOutfit(world().player), anim: world().player.anim?.current ?? '',
      armed: world().player.grip.children.length > 0,
    }),
    motion: () => ({
      crouched: deps.motion.crouched, grounded: deps.motion.grounded, jumpHeight: deps.motion.jumpHeight,
      speed: deps.motion.currentSpeed, anim: world().player.anim?.upper || world().player.anim?.current || '',
      timeScale: deps.motion.currentTimeScale, steps: deps.motion.stepCount,
    }),
    setPos: (x, z) => { pos.x = x; pos.z = z; deps.cam.initialized = false; },
    equip: id => {
      if (id && ITEMS[id].weapon) {
        inventory.equipped = id;
        inventory.revision++;
      } else if (!id) inventory.stowWeapon();
      deps.refresh();
    },
    setAmmo: amount => { inventory.ammo = Math.max(0, Math.floor(amount)); deps.refresh(); },
    screenOf: (x, z, y = 0.2) => {
      const v = new THREE.Vector3(x, y, z).project(camera);
      return { x: (v.x + 1) / 2 * innerWidth, y: (1 - v.y) / 2 * innerHeight };
    },
  };
  const params = new URLSearchParams(location.hash.slice('#debug'.length).replace(/^&/, ''));
  if (params.has('x')) pos.x = Number(params.get('x'));
  if (params.has('z')) pos.z = Number(params.get('z'));
  if (params.get('top') === '1') {
    deps.cam.topDown = true;
    document.querySelector<HTMLElement>('#hud')!.hidden = true;
  }
  if (params.has('zoom')) deps.setZoom(Number(params.get('zoom')));
  if (params.get('pause') === '1') deps.setPaused(true);
  if (world().layoutIssues.length) console.warn('Layout:', world().layoutIssues);
  else console.info('Layout: sem sobreposições');
}
