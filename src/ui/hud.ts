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
import type { RaidClock } from '../game/raidTimer';

const VITALS: Record<keyof Vitals, [string, UiIcon]> = {
  hp: ['Health', 'heart'], stamina: ['Stamina', 'bolt'], hunger: ['Hunger', 'food'], thirst: ['Thirst', 'drop'], energy: ['Energy', 'moon'],
};
const LOW_VITAL = 25;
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
  private muted = false;
  private lastMuted: boolean | null = null;

  constructor(
    private inventory: Inventory, crafting: Crafting, market: BlackMarket, actions: HudActions, questLog: QuestLog,
  ) {
    this.panel = new InventoryPanel(inventory, crafting, actions);
    this.marketPanel = new MarketPanel(inventory, market, { buy: actions.marketBuy, sell: actions.marketSell });
    for (const [id, [label, name]] of Object.entries(VITALS) as [keyof Vitals, [string, UiIcon]][]) {
      const row = el('div', '', `vital vital-${id}`);
      const value = el('span', '', 'vital-value');
      const bar = el('meter');
      bar.max = 100;
      bar.setAttribute('aria-label', label);
      row.title = label;
      row.append(icon(name), bar, value);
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
    get('inventory-toggle').addEventListener('click', () => actions.toggle());
    get('crafting-toggle').addEventListener('click', () => actions.toggle('crafting'));
    get('inventory-close').addEventListener('click', () => actions.toggle());
    get('flashlight-toggle').addEventListener('click', actions.flashlight);
    get('sound-toggle').addEventListener('click', actions.mute);
    this.help = new HelpPanel({ toggleHelp: () => this.toggleHelp(), toggleMute: actions.mute, isMuted: () => this.muted });
    this.quests = new QuestJournal(questLog, this.root, () => this.toggleQuests());
    this.raidStatus.id = 'raid-status';
    this.raidStatus.hidden = true;
    this.root.append(this.raidStatus);
    this.root.hidden = false;
  }

  get isOpen() { return this.panel.isOpen; }
  get isHelpOpen() { return this.help.isOpen; }
  get isQuestsOpen() { return this.quests.isOpen; }
  get isMarketOpen() { return this.marketPanel.isOpen; }
  get isModalOpen() { return this.panel.isOpen || this.help.isOpen || this.quests.isOpen || this.marketPanel.isOpen; }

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
    this.raidStatus.classList.toggle('open', clock.windowOpen);
    const text = `Raid ${Math.max(1, raidNumber)} · ${clock.label()}`;
    if (this.raidStatus.textContent !== text) this.raidStatus.textContent = text;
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
    get('armor-badge').hidden = !inventory.armor;
    setText(get('armor'), `${Math.round(inventory.armor * 100)}%`);
  }

  private updateHotbar() {
    const { equipped } = this.inventory;
    setText(get('equipped'), equipped ? ITEMS[equipped].name : 'Fists');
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
