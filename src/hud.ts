import { formatClock, type AtmosphereState } from './atmosphere';
import type { Crafting } from './crafting';
import type { Inventory, SlotRef, Vitals } from './inventory';
import { BODY_SLOTS, ITEMS, isItemId, type BodySlot, type ItemId } from './items';
import { pickupLabel, type Pickup } from './pickups';
import { STATION_NAMES, type StationKind } from './recipes';
import { getAttributes, SKILL_IDS, SKILL_NAMES, xpToNextLevel } from './skills';
import type { StationPoint } from './stations';

const VITAL_LABELS: Record<keyof Vitals, string> = {
  hp: 'Vida', stamina: 'Stamina', hunger: 'Fome', thirst: 'Sede', energy: 'Energia',
};
const PHASES = { madrugada: 'Madrugada', manha: 'Manhã', dia: 'Dia', entardecer: 'Entardecer', noite: 'Noite' };
const WEATHER = { limpo: 'Limpo', nublado: 'Nublado', chuva: 'Chuva', tempestade: 'Tempestade' };
const number = new Intl.NumberFormat('pt-PT', { maximumFractionDigits: 2 });
const kg = (weight: number) => `${number.format(weight)} kg`;
const bodySlots = Object.keys(BODY_SLOTS) as BodySlot[];

function get<T extends HTMLElement = HTMLElement>(id: string) {
  return document.getElementById(id) as T;
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, value = '', className = '') {
  const element = document.createElement(tag);
  if (value) element.textContent = value;
  if (className) element.className = className;
  return element;
}

function button(label: string, action: () => void, key?: string, disabled = false) {
  const element = el('button', label);
  element.type = 'button';
  element.disabled = disabled;
  if (key) element.dataset.action = key;
  element.addEventListener('click', action);
  return element;
}

function setText(element: HTMLElement, value: string) {
  if (element.textContent !== value) element.textContent = value;
}

function pressed(element: HTMLElement, state: boolean) {
  const value = String(state);
  if (element.getAttribute('aria-pressed') !== value) element.setAttribute('aria-pressed', value);
}

function replaceContents(container: HTMLElement, children: (HTMLElement | DocumentFragment)[]) {
  const focused = document.activeElement;
  const action = focused instanceof HTMLElement && container.contains(focused) ? focused.dataset.action : undefined;
  const scroll = container.scrollTop;
  container.replaceChildren(...children);
  container.scrollTop = scroll;
  if (action) {
    const target = Array.from(container.querySelectorAll<HTMLButtonElement>('button'))
      .find(control => control.dataset.action === action && !control.disabled);
    (target ?? get('inventory-close')).focus({ preventScroll: true });
  }
}

export type PanelTab = 'inventory' | 'crafting';
interface HudActions {
  slot: (index: number) => void;
  equip: (ref: SlotRef) => void;
  unequip: (slot: BodySlot) => void;
  use: (id: ItemId, ref?: SlotRef) => void;
  drop: (ref: SlotRef) => void;
  moveSafe: (ref: SlotRef) => void;
  pickup: (entry: Pickup) => void;
  toggle: (tab?: PanelTab) => void;
  craft: (id: string) => void;
  flashlight: () => void;
  mute: () => void;
}

export class Hud {
  private root = get('hud');
  private panel = get('inventory');
  private prompt = get('interaction');
  private messages = get('toasts');
  private slots: HTMLButtonElement[] = [];
  private vitals = new Map<keyof Vitals, { bar: HTMLMeterElement; value: HTMLElement }>();
  private lastRevision = -1;
  private panelRevision = -1;
  private craftRevision = -1;
  private groundKey = '';
  private stationKey = '';
  private station: StationKind = 'hand';
  private tab: PanelTab = 'inventory';
  private section: 'recipes' | 'skills' = 'recipes';
  private selected: SlotRef | null = null;
  private nearby: readonly StationPoint[] = [];

  constructor(private inventory: Inventory, private crafting: Crafting, private actions: HudActions) {
    const stats = get('vitals');
    for (const [id, label] of Object.entries(VITAL_LABELS) as [keyof Vitals, string][]) {
      const row = el('div', '', `vital vital-${id}`);
      const value = el('span', '', 'vital-value');
      const bar = el('meter');
      bar.max = 100;
      bar.setAttribute('aria-label', label);
      row.append(el('span', label), value, bar);
      stats.append(row);
      this.vitals.set(id, { bar, value });
    }
    for (let i = 0; i < 5; i++) {
      const slot = button('', () => actions.slot(i));
      slot.append(el('kbd', String(i + 1)), el('span', '', 'slot-name'), el('span', '', 'slot-quantity'));
      get('hotbar').append(slot);
      this.slots.push(slot);
    }
    get('inventory-toggle').addEventListener('click', () => actions.toggle('inventory'));
    get('crafting-toggle').addEventListener('click', () => actions.toggle('crafting'));
    get('inventory-close').addEventListener('click', () => actions.toggle());
    get('flashlight-toggle').addEventListener('click', actions.flashlight);
    get('sound-toggle').addEventListener('click', actions.mute);
    get('show-recipes').addEventListener('click', () => this.showSection('recipes'));
    get('show-skills').addEventListener('click', () => this.showSection('skills'));
    this.root.hidden = false;
  }

  get isOpen() { return !this.panel.hidden; }

  open(tab: PanelTab, station?: StationKind) {
    const wasOpen = this.isOpen;
    this.tab = tab;
    this.panel.hidden = false;
    this.root.classList.add('inventory-open');
    this.panelRevision = -1;
    this.groundKey = '';
    if (station) this.station = station;
    if (tab === 'crafting') this.showSection('recipes');
    this.updateExpanded();
    if (tab === 'crafting') get('show-recipes').focus();
    else if (!wasOpen) get('inventory-close').focus();
    return true;
  }

  toggle(tab?: PanelTab) {
    if (!this.isOpen || (tab && tab !== this.tab)) return this.open(tab ?? 'inventory');
    this.panel.hidden = true;
    this.root.classList.remove('inventory-open');
    this.updateExpanded();
    get(this.tab === 'crafting' ? 'crafting-toggle' : 'inventory-toggle').focus();
    return false;
  }

  private updateExpanded() {
    for (const tab of ['inventory', 'crafting'] as const) {
      get(`${tab}-toggle`).setAttribute('aria-expanded', String(this.isOpen && tab === this.tab));
    }
  }

  private showSection(section: 'recipes' | 'skills') {
    this.section = section;
    get('recipe-panel').hidden = section !== 'recipes';
    get('skill-panel').hidden = section !== 'skills';
    pressed(get('show-recipes'), section === 'recipes');
    pressed(get('show-skills'), section === 'skills');
    this.renderCrafting();
  }

  update(prompt: string | null, damage: number, atmosphere: AtmosphereState, muted: boolean) {
    this.prompt.hidden = !prompt || this.isOpen;
    if (prompt) setText(this.prompt.lastElementChild as HTMLElement, prompt);
    get('damage').style.opacity = String(damage);
    setText(get('conditions'), `${formatClock(atmosphere.timeOfDay)} · ${PHASES[atmosphere.phase]} · ${WEATHER[atmosphere.weather]}`);
    pressed(get('flashlight-toggle'), atmosphere.flashlightEnabled);
    pressed(get('sound-toggle'), !muted);
    for (const [id, { bar, value }] of this.vitals) {
      const next = Math.ceil(this.inventory.vitals[id]);
      if (bar.value !== next) bar.value = next;
      setText(value, String(next));
    }
    const equipped = this.inventory.equipped;
    const ranged = equipped && ITEMS[equipped].weapon?.kind === 'ranged';
    setText(get('ammo'), ranged ? `Balas ${this.inventory.ammo} · [R] Recarregar` : `Balas ${this.inventory.ammo}`);
    if (this.lastRevision === this.inventory.revision) return;
    this.lastRevision = this.inventory.revision;
    const weight = `${number.format(this.inventory.getTotalWeight())} / ${kg(this.inventory.maxWeight)}`;
    const slots = `${this.inventory.occupiedSlots} / ${this.inventory.slotCount}`;
    setText(get('carry-weight'), weight);
    setText(get('carry-slots'), slots);
    setText(get('panel-weight'), `${weight} · ${slots} slots ocupados`);
    get('armor-row').hidden = !this.inventory.armor;
    setText(get('armor'), `−${this.inventory.armor * 100}% dano`);
    setText(get('equipped'), equipped ? ITEMS[equipped].name : 'Punhos');
    for (const [index, slot] of this.slots.entries()) {
      const id = this.inventory.slot(index);
      pressed(slot, Boolean(id && id === equipped));
      slot.disabled = !id;
      setText(slot.querySelector('.slot-name')!, id ? ITEMS[id].name : 'Vazio');
      setText(slot.querySelector('.slot-quantity')!, id && !ITEMS[id].weapon ? `×${this.inventory.countItem(id)}` : '');
    }
  }

  updatePanel(nearby: readonly StationPoint[], ground: { entry: Pickup; reachable: boolean }[]) {
    if (!this.isOpen) return;
    this.nearby = nearby;
    const stationKey = nearby.map(point => point.kind).sort().join('/');
    const groundKey = ground.map(({ entry, reachable }) => `${entry.id}:${reachable}`).join('/');
    const itemsChanged = this.panelRevision !== this.inventory.revision;
    if (itemsChanged) this.renderGear();
    if (itemsChanged || groundKey !== this.groundKey) this.renderGround(ground);
    if (itemsChanged || stationKey !== this.stationKey || this.craftRevision !== this.crafting.revision) this.renderCrafting();
    this.panelRevision = this.inventory.revision;
    this.craftRevision = this.crafting.revision;
    this.stationKey = stationKey;
    this.groundKey = groundKey;
  }

  toast(message: string) {
    if (this.messages.lastElementChild?.textContent === message) return;
    const element = el('div', message);
    this.messages.append(element);
    if (this.messages.children.length > 3) this.messages.firstElementChild?.remove();
    setTimeout(() => element.remove(), 3300);
  }

  private renderGround(ground: { entry: Pickup; reachable: boolean }[]) {
    const rows = ground.map(({ entry, reachable }) => {
      const row = el('article', '', 'ground-item');
      const label = pickupLabel(entry);
      const name = el('div');
      name.append(el('h3', label));
      if (entry.bag) {
        const stacks = entry.stacks.map(stack => `${ITEMS[stack.id].name} ×${stack.quantity}`);
        if (entry.ammo) stacks.push(`${entry.ammo} balas`);
        name.append(el('p', stacks.join(' · ')));
      } else {
        const stack = entry.stacks[0];
        name.append(el('p', kg(ITEMS[stack.id].weight * stack.quantity)));
      }
      const take = button(reachable ? 'Apanhar' : 'Sem acesso', () => this.actions.pickup(entry), `take-${entry.id}`, !reachable);
      take.setAttribute('aria-label', `${take.textContent} · ${label}`);
      row.append(name, take);
      return row;
    });
    replaceContents(get('nearby-list'), rows.length ? rows : [el('p', 'Sem itens ao alcance.', 'empty-copy')]);
  }

  private renderGear() {
    const body = bodySlots.map(slot => {
      const id = this.inventory.equippedClothing(slot);
      const row = el('div', '', 'body-slot');
      row.append(el('span', BODY_SLOTS[slot], 'body-label'));
      row.append(el('strong', id ? ITEMS[id].name : 'Livre'));
      if (id) {
        const remove = button('Desequipar', () => this.actions.unequip(slot), `unequip-${slot}`);
        remove.setAttribute('aria-label', `Desequipar · ${ITEMS[id].name}`);
        row.append(el('small', `${ITEMS[id].containerSlots} slots`), remove);
      }
      return row;
    });
    replaceContents(get('body-slots'), body);

    const groups = [...bodySlots, 'safe' as const].flatMap(container => {
      const cells = this.inventory.cells(container);
      if (!cells.length) return [];
      const group = el('section', '', container === 'safe' ? 'container safe-container' : 'container');
      const header = el('h3');
      const garment = container === 'safe' ? undefined : this.inventory.equippedClothing(container);
      header.append(el('span', garment ? ITEMS[garment].name : 'Contentor seguro'));
      header.append(el('small', `${cells.filter(Boolean).length} / ${cells.length}`));
      const grid = el('div', '', 'cells');
      for (const [index, stack] of cells.entries()) {
        if (!stack) {
          const cell = el('span', '', 'cell empty');
          cell.setAttribute('aria-hidden', 'true');
          grid.append(cell);
          continue;
        }
        const cell = button('', () => {
          this.selected = { container, index };
          this.renderGear();
        }, `${container}-${index}`);
        cell.className = `cell item-${ITEMS[stack.id].category}`;
        cell.title = ITEMS[stack.id].name;
        pressed(cell, this.selected?.container === container && this.selected.index === index);
        cell.append(el('span', ITEMS[stack.id].name), el('small', `×${stack.quantity}`));
        grid.append(cell);
      }
      group.append(header, grid);
      return [group];
    });
    replaceContents(get('containers'), groups);
    this.renderDetail();
  }

  private renderDetail() {
    const detail = get('item-detail');
    const ref = this.selected;
    const stack = ref && this.inventory.stackAt(ref);
    detail.hidden = !stack;
    if (!ref || !stack) {
      this.selected = null;
      detail.replaceChildren();
      return;
    }
    const item = ITEMS[stack.id];
    const controls = el('div', '', 'detail-actions');
    const act = (label: string, action: () => void) => controls.append(button(label, action, label));
    if (item.equipSlot || item.weapon) act('Equipar', () => this.actions.equip(ref));
    if (item.consume || stack.id === 'ammo_box') act('Usar', () => this.actions.use(stack.id, ref));
    act(ref.container === 'safe' ? 'Mover para bolsos' : 'Mover para seguro', () => this.actions.moveSafe(ref));
    act('Largar', () => this.actions.drop(ref));
    replaceContents(detail, [el('h3', item.name), el('p', `${item.description} · ${kg(item.weight * stack.quantity)}`), controls]);
  }

  private renderCrafting() {
    if (this.section === 'skills') {
      this.renderSkills();
      return;
    }
    const filters = (Object.keys(STATION_NAMES) as StationKind[]).map(station => {
      const close = station !== 'hand' && this.nearby.some(point => point.kind === station);
      const filter = button(STATION_NAMES[station], () => {
        this.station = station;
        get('recipe-list').scrollTop = 0;
        this.renderCrafting();
      }, station);
      filter.classList.toggle('near-station', close);
      if (close) filter.setAttribute('aria-label', `${STATION_NAMES[station]} · ao alcance`);
      pressed(filter, station === this.station);
      return filter;
    });
    replaceContents(get('station-filters'), filters);

    const rows = this.crafting.recipes(this.station).map(recipe => {
      const row = el('article', '', 'recipe');
      const { check, reason } = this.crafting.check(recipe, this.nearby);
      const requirements = el('ul', '', 'requirements');
      for (const { itemId, qty } of recipe.ingredients) {
        const available = qty - (check.missingIngredients.find(item => item.itemId === itemId)?.qty ?? 0);
        const title = isItemId(itemId) ? ITEMS[itemId].name : itemId;
        requirements.append(el('li', `${title} ${available}/${qty}`, available >= qty ? 'ready' : 'missing'));
      }
      for (const tool of recipe.tools ?? []) {
        const title = isItemId(tool) ? ITEMS[tool].name : tool;
        requirements.append(el('li', `Ferramenta · ${title}`, check.missingTools.includes(tool) ? 'missing' : 'ready'));
      }
      const skill = this.crafting.skills.skills[recipe.skill];
      requirements.append(el('li', `${SKILL_NAMES[recipe.skill]} ${skill.level}/${recipe.minSkillLevel}`, check.missingSkill ? 'missing' : 'ready'));
      if (recipe.blueprintRequired) requirements.append(el('li', 'Projeto técnico', check.missingBlueprint ? 'missing' : 'ready'));
      const craft = button('Fabricar', () => this.actions.craft(recipe.id), recipe.id, !check.ok || !!reason);
      craft.setAttribute('aria-label', `Fabricar · ${recipe.name}`);
      const heading = el('h3', recipe.name);
      if (recipe.upgradeTarget) heading.classList.add('upgrade-title');
      row.append(heading, el('p', recipe.description), requirements);
      if (reason) row.append(el('p', reason, 'recipe-note'));
      row.append(craft);
      return row;
    });
    replaceContents(get('recipe-list'), rows);
  }

  private renderSkills() {
    const state = this.crafting.skills;
    const attributes = el('div', '', 'attributes');
    for (const [id, value] of Object.entries(getAttributes(state))) {
      const stat = el('div');
      stat.append(el('span', id), el('strong', number.format(value)));
      attributes.append(stat);
    }
    const rows = SKILL_IDS.map(id => {
      const { level, xp } = state.skills[id];
      const max = xpToNextLevel(level);
      const row = el('div', '', 'skill');
      const bar = el('progress');
      bar.max = max || 1;
      bar.value = max ? xp : 1;
      bar.setAttribute('aria-label', `XP · ${SKILL_NAMES[id]}`);
      row.append(el('strong', SKILL_NAMES[id]), el('span', `Nível ${level}`), bar,
        el('small', max ? `${number.format(xp)} / ${max} XP` : 'Nível máximo'));
      return row;
    });
    replaceContents(get('skill-panel'), [attributes, ...rows]);
  }
}
