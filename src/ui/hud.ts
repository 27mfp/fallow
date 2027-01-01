import type { Models } from '../assets';
import { formatClock, type AtmosphereState, type DayPhase, type Weather } from '../atmosphere';
import type { Crafting } from '../crafting';
import type { Gender } from '../entities';
import { button, el, formatNumber, get, image, kg, setPressed, setText } from '../dom';
import { getItemIcon } from './icons/item-thumbnails';
import { icon, setIcon, type UiIcon } from './icons/ui-glyphs';
import { HOTBAR_SIZE, type Inventory, type Vitals } from '../inventory';
import { ITEMS, type ItemId } from '../items';
import type { Container } from '../containers';
import { InventoryPanel } from './panel';
import type { GroundEntry, PanelActions, PanelTab } from './panel/types';
import { MarketPanel } from './market';
import { Minimap } from './minimap';
import { HelpPanel } from './help';
import type { BlackMarket } from '../market';
import { QuestJournal } from './quests';
import type { QuestLog } from '../quests';
import type { World } from '../world';
import type { StationKind } from '../recipes';
import type { StationPoint } from '../stations';
import { formatCountdown, formatElapsed, type RaidClock } from '../game/raidTimer';

const CAR_PARTS: readonly ItemId[] = ['battery', 'tire', 'fuel_can'];
const TRAIN_GLYPH = '<path d="M6.5 4.5h11a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2ZM4.5 10.5h15M8 7.5h2.5M13.5 7.5H16M8 13.5h2M14 13.5h2M7.5 16.5v2.5M16.5 16.5v2.5M5.5 20h13"/>';
const CAR_GLYPH = '<path d="M4 15.5v-3.2l2.2-4.3h11.6L20 12.3v3.2M4 15.5a2 2 0 1 0 4 0M16 15.5a2 2 0 1 0 4 0M8 15.5h8M6.2 12.3h11.6M8 8v4.3M16 8v4.3"/>';
const PAUSE_GLYPH = '<path d="M8 5v14M16 5v14"/>';

export interface ExtractionSummary {
  method: 'train' | 'car';
  raidNumber: number;
  elapsedSeconds: number;
  itemsCarried: number;
}

export const EXTRACTION_SUMMARY_KEY = 'fallow_extraction_v1';

/** Validates a stored extraction summary without trusting session storage. */
export function parseExtractionSummary(value: unknown): ExtractionSummary | null {
  if (typeof value !== 'object' || value === null) return null;
  if (!('method' in value) || (value.method !== 'train' && value.method !== 'car')) return null;
  if (!('raidNumber' in value) || typeof value.raidNumber !== 'number' || !Number.isFinite(value.raidNumber)) return null;
  if (!('elapsedSeconds' in value) || typeof value.elapsedSeconds !== 'number' || !Number.isFinite(value.elapsedSeconds)) return null;
  if (!('itemsCarried' in value) || typeof value.itemsCarried !== 'number' || !Number.isFinite(value.itemsCarried)) return null;
  return {
    method: value.method,
    raidNumber: value.raidNumber,
    elapsedSeconds: value.elapsedSeconds,
    itemsCarried: value.itemsCarried,
  };
}

function glyph(markup: string) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', 'icon');
  svg.innerHTML = markup;
  return svg;
}

const VITALS: Record<keyof Vitals, [string, UiIcon]> = {
  hp: ['Health', 'heart'], stamina: ['Stamina', 'bolt'], hunger: ['Hunger', 'food'], thirst: ['Thirst', 'drop'], energy: ['Energy', 'moon'],
};
const LOW_VITAL = 25;
const CRITICAL_VITAL = 10;
const EQUIP_GLYPHS: Partial<Record<ItemId, UiIcon>> = {
  knife: 'blade', melee_axe: 'axe', wooden_bat: 'bat', barbed_bat: 'bat',
  pistol: 'gun', rifle: 'rifle', shotgun: 'gun',
};
interface Moodle { id: string; label: string; icon: UiIcon; severity: 'warn' | 'bad' }
function computeMoodles(inventory: Inventory, atmosphere: AtmosphereState, weight: number, maxWeight: number): Moodle[] {
  const v = inventory.vitals;
  const list: Moodle[] = [];
  const add = (id: string, label: string, name: UiIcon, severity: Moodle['severity']) => list.push({ id, label, icon: name, severity });
  if (v.hp <= 35) add('hp', v.hp <= 15 ? 'At risk' : 'Injured', 'heart', v.hp <= 15 ? 'bad' : 'warn');
  if (v.hunger <= 35) add('hunger', v.hunger <= 15 ? 'Starving' : 'Hungry', 'food', v.hunger <= 15 ? 'bad' : 'warn');
  if (v.thirst <= 35) add('thirst', v.thirst <= 15 ? 'Dehydrated' : 'Thirsty', 'drop', v.thirst <= 15 ? 'bad' : 'warn');
  if (v.stamina <= 25) add('stamina', 'Exhausted', 'bolt', 'warn');
  if (v.energy <= 25) add('energy', 'Sleepy', 'moon', 'warn');
  if (weight > maxWeight * 0.85) add('weight', 'Overloaded', 'weight', weight > maxWeight ? 'bad' : 'warn');
  if ((atmosphere.weather === 'chuva' || atmosphere.weather === 'tempestade') && atmosphere.rainIntensity > 0.35) {
    add('rain', 'Wet', 'rain', 'warn');
  }
  return list;
}
const PHASES: Record<DayPhase, string> = {
  madrugada: 'Dawn', manha: 'Morning', dia: 'Day', entardecer: 'Dusk', noite: 'Night',
};
const WEATHER: Record<Weather, [string, UiIcon]> = {
  limpo: ['Clear', 'sun'], nublado: ['Cloudy', 'cloud'], chuva: ['Rain', 'rain'], tempestade: ['Storm', 'storm'],
};

/** Available interaction. `icon` is the item or station identifier. */
export interface Prompt { label: string; icon: string }

export interface HudActions extends PanelActions {
  slot: (index: number) => void;
  toggle: (tab?: PanelTab) => void;
  flashlight: () => void;
  mute: () => void;
  pause: () => void;
  marketBuy: (id: ItemId, qty: number) => void;
  marketSell: (id: ItemId, qty: number) => void;
}

export class Hud {
  private root = get('hud');
  private panel: InventoryPanel;
  private marketPanel: MarketPanel;
  private prompt = get('interaction');
  private messages = get('toasts');
  private slots: { control: HTMLButtonElement; picture: HTMLImageElement; quantity: HTMLElement }[] = [];
  private vitals = new Map<keyof Vitals, { row: HTMLElement; bar: HTMLMeterElement; value: HTMLElement }>();
  private models: Models | null = null;
  private revision = -1;
  private worldTip = get('item-tooltip');
  private worldTipKey = '';
  private moodles = get('moodles');
  private moodleKey = '';
  private damageDirection = get('damage-direction');
  private minimap = new Minimap(get<HTMLCanvasElement>('minimap-canvas'));
  private help: HelpPanel;
  private quests: QuestJournal;
  private raidStatus = el('section', '', 'raid-status');
  private raidKicker = el('span', '', 'raid-kicker');
  private raidState = el('strong', '', 'raid-state');
  private raidFill = el('span', '', 'raid-fill');
  private raidCar = el('span', '', 'raid-car');
  private raidCarText = el('span', '', 'raid-car-text');
  private raidPips: HTMLElement[] = [];
  private raidLive = el('span', '', 'visually-hidden');
  private raidPercent = -1;
  private lastWindowOpen: boolean | null = null;
  private carKey = '';
  private extractionSummary = get('extraction-summary');
  private muted = false;
  private lastMuted: boolean | null = null;

  constructor(
    private inventory: Inventory, crafting: Crafting, market: BlackMarket, actions: HudActions, questLog: QuestLog,
  ) {
    this.panel = new InventoryPanel(inventory, crafting, actions);
    this.marketPanel = new MarketPanel(inventory, market, { buy: actions.marketBuy, sell: actions.marketSell });
    for (const [id, [label, name]] of Object.entries(VITALS) as [keyof Vitals, [string, UiIcon]][]) {
      const row = el('div', '', `vital vital-${id}`);
      const tile = el('span', '', 'vital-tile');
      tile.append(icon(name));
      const track = el('span', '', 'vital-track');
      const bar = el('meter');
      bar.max = 100;
      bar.setAttribute('aria-label', label);
      track.append(bar);
      const value = el('span', '', 'vital-value');
      row.title = label;
      row.append(tile, track, value);
      get('vitals').append(row);
      this.vitals.set(id, { row, bar, value });
    }
    for (let i = 0; i < HOTBAR_SIZE; i++) {
      const control = button('', () => actions.slot(i));
      const picture = image('');
      const quantity = el('span', '', 'quantity');
      control.className = 'tile';
      control.append(picture, el('kbd', String(i + 1)), quantity);
      get('hotbar').append(control);
      this.slots.push({ control, picture, quantity });
    }
    for (const [id, name, title] of [
      ['armor-badge', 'shield', 'Armor'], ['weight-badge', 'weight', 'Carried weight'], ['slots-badge', 'backpack', 'Slots used'],
    ] as const) {
      setIcon(get(id), name);
      get(id).title = title;
    }
    setIcon(get('flashlight-toggle'), 'flashlight');
    setIcon(get('inventory-toggle'), 'backpack');
    setIcon(get('crafting-toggle'), 'craft');
    setIcon(get('equipped-icon'), 'fist');
    setIcon(get('ammo-icon'), 'ammo');
    get('inventory-toggle').addEventListener('click', () => actions.toggle());
    get('crafting-toggle').addEventListener('click', () => actions.toggle('crafting'));
    get('inventory-close').addEventListener('click', () => actions.toggle());
    get('flashlight-toggle').addEventListener('click', actions.flashlight);
    get('sound-toggle').addEventListener('click', actions.mute);
    const pauseButton = get('pause-toggle');
    pauseButton.prepend(glyph(PAUSE_GLYPH));
    pauseButton.addEventListener('click', actions.pause);
    this.help = new HelpPanel({ toggleHelp: () => this.toggleHelp(), toggleMute: actions.mute, isMuted: () => this.muted });
    this.quests = new QuestJournal(questLog, this.root, () => this.toggleQuests());
    this.buildRaidStatus();
    this.root.append(this.raidStatus);
    const continueButton = get<HTMLButtonElement>('extraction-continue');
    continueButton.addEventListener('click', () => this.closeExtractionSummary());
    this.extractionSummary.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        this.closeExtractionSummary();
      } else if (event.key === 'Tab') {
        event.preventDefault();
        continueButton.focus();
      }
    });
    this.root.hidden = false;
  }

  get isOpen() { return this.panel.isOpen; }
  get isHelpOpen() { return this.help.isOpen; }
  get isQuestsOpen() { return this.quests.isOpen; }
  get isMarketOpen() { return this.marketPanel.isOpen; }
  get isExtractionOpen() { return !this.extractionSummary.hidden; }
  get isModalOpen() {
    return this.panel.isOpen || this.help.isOpen || this.quests.isOpen || this.marketPanel.isOpen || this.isExtractionOpen;
  }

  private buildRaidStatus() {
    this.raidStatus.id = 'raid-status';
    this.raidStatus.setAttribute('aria-label', 'Raid status');
    this.raidStatus.hidden = true;
    const icon = el('span', '', 'raid-icon');
    icon.append(glyph(TRAIN_GLYPH));
    const copy = el('div', '', 'raid-copy');
    copy.append(this.raidKicker, this.raidState);
    const head = el('div', '', 'raid-head');
    head.append(icon, copy);
    const progress = el('div', '', 'raid-progress');
    progress.setAttribute('aria-hidden', 'true');
    progress.append(this.raidFill);
    const pips = el('span', '', 'raid-pips');
    pips.setAttribute('aria-hidden', 'true');
    for (const part of CAR_PARTS) {
      const pip = el('span', '', 'raid-pip');
      pip.dataset.part = part;
      pips.append(pip);
      this.raidPips.push(pip);
    }
    this.raidCar.append(glyph(CAR_GLYPH), this.raidCarText, pips);
    const foot = el('div', '', 'raid-foot');
    foot.append(this.raidCar);
    this.raidLive.setAttribute('role', 'status');
    this.raidLive.setAttribute('aria-live', 'polite');
    this.raidStatus.append(head, progress, foot, this.raidLive);
  }

  showExtractionSummary(summary: ExtractionSummary) {
    setText(get('summary-method'), summary.method === 'train' ? 'Train' : 'Car');
    setText(get('summary-raid'), String(Math.max(1, Math.round(summary.raidNumber))));
    setText(get('summary-time'), formatElapsed(summary.elapsedSeconds));
    setText(get('summary-items'), String(Math.max(0, Math.round(summary.itemsCarried))));
    this.extractionSummary.hidden = false;
    get<HTMLButtonElement>('extraction-continue').focus({ preventScroll: true });
  }

  closeExtractionSummary() {
    if (this.extractionSummary.hidden) return;
    this.extractionSummary.hidden = true;
    if (document.activeElement instanceof HTMLElement && this.extractionSummary.contains(document.activeElement)) {
      document.activeElement.blur();
    }
  }

  openMarket() {
    if (this.panel.isOpen) {
      this.panel.close();
      this.updateExpanded();
    }
    this.quests.close();
    this.help.close();
    this.marketPanel.open();
  }
  closeMarket() {
    this.marketPanel.close();
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
  }

  toggleHelp() {
    if (this.marketPanel.isOpen) this.marketPanel.close();
    this.help.toggleOpen();
  }
  closeHelp() { this.help.close(); }
  toggleQuests() {
    if (this.help.isOpen) return false;
    if (this.quests.isOpen) {
      this.quests.close();
      return false;
    }
    if (this.panel.isOpen || this.marketPanel.isOpen) return false;
    this.quests.open();
    return true;
  }
  closeQuests() { this.quests.close(); }

  updateRaid(zone: string, clock: RaidClock | null, raidNumber: number) {
    if (zone !== 'raid' || !clock) {
      this.raidStatus.hidden = true;
      return;
    }
    this.raidStatus.hidden = false;
    const open = clock.windowOpen;
    this.raidStatus.classList.toggle('open', open);
    setText(this.raidKicker, `Raid ${Math.max(1, raidNumber)}`);
    setText(this.raidState, open
      ? `Train here · leaves in ${formatCountdown(clock.windowLeft)}`
      : `Next train in ${formatCountdown(clock.nextWindowIn)}`);
    const percent = Math.round(clock.progress * 1000) / 10;
    if (percent !== this.raidPercent) {
      this.raidPercent = percent;
      this.raidFill.style.width = `${percent}%`;
    }
    if (open !== this.lastWindowOpen) {
      const first = this.lastWindowOpen === null;
      this.lastWindowOpen = open;
      if (!first || open) {
        setText(this.raidLive, open
          ? 'The extraction train has arrived.'
          : 'The extraction train has left. Wait for the next one.');
      }
    }
    const missing = CAR_PARTS.filter(id => this.inventory.countItem(id) < 1);
    const key = missing.join(',');
    if (key !== this.carKey) {
      this.carKey = key;
      this.raidCar.classList.toggle('ready', missing.length === 0);
      for (const [index, part] of CAR_PARTS.entries()) {
        this.raidPips[index].classList.toggle('on', !missing.includes(part));
      }
      setText(this.raidCarText, missing.length === 0
        ? 'Car ready'
        : `Car · ${missing.length} ${missing.length === 1 ? 'part' : 'parts'} missing`);
      this.raidCar.title = missing.length === 0
        ? 'The extraction car is ready to drive.'
        : `Missing: ${missing.map(id => ITEMS[id].name).join(', ')}`;
    }
  }

  setModels(models: Models) {
    this.models = models;
    this.panel.models = models;
    this.marketPanel.models = models;
  }

  open(tab: PanelTab, station?: StationKind) {
    this.quests.close();
    if (this.marketPanel.isOpen) this.marketPanel.close();
    this.panel.open(tab, station);
    this.updateExpanded();
    return true;
  }

  /** Opens the inventory with a map furniture item highlighted in the middle column. */
  openContainer(id: string) {
    this.quests.close();
    this.panel.openContainer(id);
    this.updateExpanded();
  }

  /** Without a tab, toggles the panel. With a tab, switches to it or closes if already visible. */
  toggle(tab?: PanelTab) {
    if (this.marketPanel.isOpen) this.marketPanel.close();
    if (!this.isOpen || (tab && tab !== this.panel.tab)) return this.open(tab ?? 'inventory');
    this.panel.close();
    this.updateExpanded();
    // The game gets keyboard input back without leaving a button focused.
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    return false;
  }

  setGender(gender: Gender) { this.panel.setGender(gender); }

  assignHovered(index: number) { return this.panel.assignHovered(index); }

  private updateExpanded() {
    this.root.classList.toggle('inventory-open', this.isOpen);
    get('inventory-toggle').setAttribute('aria-expanded', String(this.isOpen));
    get('crafting-toggle').setAttribute('aria-expanded', String(this.isOpen && this.panel.tab === 'crafting'));
  }

  update(prompt: Prompt | null, damage: number, atmosphere: AtmosphereState, muted: boolean) {
    this.prompt.hidden = !prompt || this.isModalOpen;
    this.marketPanel.refresh();
    if (prompt) {
      setText(this.prompt.lastElementChild!, prompt.label);
      setSource(this.prompt.querySelector('img')!, getItemIcon(prompt.icon, this.models));
    }
    get('damage').style.opacity = String(damage);
    this.updateAtmosphere(atmosphere);
    setPressed(get('flashlight-toggle'), atmosphere.flashlightEnabled);
    setPressed(get('sound-toggle'), !muted);
    setIcon(get('sound-toggle'), muted ? 'mute' : 'sound');
    this.muted = muted;
    if (this.lastMuted !== muted) {
      this.lastMuted = muted;
      this.help.sync();
    }
    for (const [id, { row, bar, value }] of this.vitals) {
      const next = Math.ceil(this.inventory.vitals[id]);
      if (bar.value !== next) bar.value = next;
      setText(value, String(next));
      row.classList.toggle('low', next <= LOW_VITAL);
      row.classList.toggle('critical', next <= CRITICAL_VITAL);
      const title = `${VITALS[id][0]} · ${next}`;
      if (row.title !== title) row.title = title;
    }
    this.updateMoodles(atmosphere);
    this.updateAmmo();
    this.quests.update();
    if (this.revision === this.inventory.revision) return;
    this.revision = this.inventory.revision;
    this.updateCarry();
    this.updateHotbar();
  }

  private updateMoodles(atmosphere: AtmosphereState) {
    const moodles = computeMoodles(this.inventory, atmosphere, this.inventory.getTotalWeight(), this.inventory.maxWeight);
    const key = moodles.map(moodle => `${moodle.id}:${moodle.severity}`).join('|');
    if (key === this.moodleKey) return;
    this.moodleKey = key;
    this.moodles.hidden = !moodles.length;
    this.moodles.replaceChildren(...moodles.map(moodle => {
      const chip = el('span', '', `moodle moodle-${moodle.severity}`);
      chip.setAttribute('role', 'listitem');
      chip.title = moodle.label;
      chip.append(icon(moodle.icon), el('span', moodle.label));
      return chip;
    }));
  }

  /** Directional damage indicator; the angle is measured from the top of the screen. */
  damageFrom(angle: number) {
    this.damageDirection.style.setProperty('--angle', `${angle}rad`);
    this.damageDirection.classList.remove('flash');
    void this.damageDirection.offsetWidth;
    this.damageDirection.classList.add('flash');
  }

  updateMinimap(world: World, pos: { x: number; z: number }, aim: { x: number; z: number }) {
    this.minimap.update(world, pos, aim);
  }

  private updateAtmosphere({ timeOfDay, phase, weather }: AtmosphereState) {
    const [name, weatherIcon] = WEATHER[weather];
    const night = phase === 'noite' || phase === 'madrugada';
    const pill = get('conditions');
    setText(get('clock'), formatClock(timeOfDay));
    setIcon(pill, weather === 'limpo' && night ? 'moon' : weatherIcon);
    const title = `${PHASES[phase]} · ${name}`;
    if (pill.title !== title) pill.title = title;
  }

  private updateAmmo() {
    const { equipped, ammo } = this.inventory;
    const ranged = !!equipped && ITEMS[equipped].weapon?.kind === 'ranged';
    get('ammo-line').hidden = !ranged;
    setText(get('ammo'), ranged ? `${ammo} rounds` : '');
    for (const [index, { control, quantity }] of this.slots.entries()) {
      const id = this.inventory.slot(index);
      const armed = ranged && id === equipped;
      control.classList.toggle('ammo', armed);
      if (armed) setText(quantity, String(ammo));
      else setText(quantity, id && !ITEMS[id].weapon ? `×${this.inventory.countItem(id)}` : '');
    }
  }

  private updateCarry() {
    const { inventory } = this;
    const weight = inventory.getTotalWeight();
    setText(get('carry-weight'), `${formatNumber(Math.round(weight * 10) / 10)}/${kg(inventory.maxWeight)}`);
    setText(get('carry-slots'), `${inventory.occupiedSlots}/${inventory.slotCount}`);
    get('weight-badge').classList.toggle('low', weight > inventory.maxWeight * 0.85);
    get('slots-badge').classList.toggle('full', inventory.occupiedSlots >= inventory.slotCount);
    get('armor-badge').hidden = !inventory.armor;
    setText(get('armor'), `${Math.round(inventory.armor * 100)}%`);
  }

  private updateHotbar() {
    const { equipped } = this.inventory;
    setText(get('equipped'), equipped ? ITEMS[equipped].name : 'Fists');
    const weaponKind = equipped ? ITEMS[equipped].weapon?.kind : undefined;
    setIcon(get('equipped-icon'), equipped
      ? EQUIP_GLYPHS[equipped] ?? (weaponKind === 'ranged' ? 'gun' : 'blade')
      : 'fist');
    for (const [index, { control, picture }] of this.slots.entries()) {
      const id = this.inventory.slot(index);
      const label = id ? ITEMS[id].name : 'Empty';
      setPressed(control, Boolean(id && id === equipped));
      control.disabled = !id;
      control.title = label;
      control.setAttribute('aria-label', `Shortcut ${index + 1}, ${label}`);
      picture.hidden = !id;
      if (id) setSource(picture, getItemIcon(id, this.models));
    }
  }

  updatePanel(nearby: readonly StationPoint[], ground: GroundEntry[], containers: Container[]) {
    this.panel.update(nearby, ground, containers);
  }

  toast(message: string) {
    if (this.messages.lastElementChild?.textContent === message) return;
    const element = el('div', message);
    this.messages.append(element);
    if (this.messages.children.length > 3) this.messages.firstElementChild?.remove();
    setTimeout(() => element.remove(), 3300);
  }

  /** Tip for an item on the ground when the mouse hovers over it. */
  showWorldTip(key: string, title: string, meta: string, body: string, x: number, y: number) {
    if (this.isOpen) {
      this.worldTipKey = '';
      return;
    }
    if (key !== this.worldTipKey) {
      this.worldTipKey = key;
      this.worldTip.replaceChildren(el('strong', title), el('span', meta, 'tip-meta'), el('p', body));
    }
    this.worldTip.hidden = false;
    const width = this.worldTip.offsetWidth, height = this.worldTip.offsetHeight;
    this.worldTip.style.left = `${Math.max(8, Math.min(innerWidth - width - 8, x + 14))}px`;
    this.worldTip.style.top = `${Math.max(8, Math.min(innerHeight - height - 8, y + 16))}px`;
  }

  hideWorldTip() {
    this.worldTipKey = '';
    if (!this.isOpen) this.worldTip.hidden = true;
  }
}

function setSource(picture: HTMLImageElement, source: string) {
  if (picture.src !== source) picture.src = source;
}
