import type { Models } from './assets';
import { FISTS } from './combat';
import type { Container } from './containers';
import type { Crafting } from './crafting';
import type { Gender } from './entities';
import { button, el, formatNumber, get, image, kg, replaceContents, setPressed, setText } from './dom';
import { getItemIcon, icon, type UiIcon } from './icons';
import { HOTBAR_SIZE, isQuickItem, type ContainerId, type Inventory, type SlotRef, type Stack } from './inventory';
import { BODY_SLOTS, isItemId, ITEMS, WEAPON_SLOTS, type BodySlot, type ItemId, type WeaponSlot } from './items';
import { pickupLabel, type Pickup } from './pickups';
import { STATION_NAMES, type CraftRecipe, type StationKind } from './recipes';
import {
  ATTRIBUTE_SKILLS, getAttributes, SKILL_GROUPS, SKILL_NAMES, xpToNextLevel, type AttributeId, type SkillId,
} from './skills';
import { STATION_ACTIONS, type StationPoint, type StationProp } from './stations';
import { canTransfer, safeToggle, wearTarget, type ItemSource, type ItemTarget } from './transfer';

export type PanelTab = 'inventory' | 'crafting' | 'skills';

export interface PanelActions {
  transfer: (source: ItemSource, target: ItemTarget) => boolean;
  use: (id: ItemId, ref?: SlotRef) => void;
  stow: () => void;
  reload: () => void;
  assign: (index: number, id: ItemId | null) => void;
  dropOne: (ref: SlotRef) => void;
  pickup: (entry: Pickup) => void;
  search: (containerId: string) => void;
  takeAll: (containerId: string) => void;
  station: (kind: StationProp) => void;
  craft: (id: string) => void;
  gender: (gender: Gender) => void;
}

export interface GroundEntry { entry: Pickup; reachable: boolean }

interface Tip { title: string; meta?: string; body?: string; lines?: string[]; hint?: string }
interface MenuEntry { label: string; run: () => void; image?: string; icon?: UiIcon }
interface SlotNode {
  source?: ItemSource;
  /** Destinos por ordem de preferência. */
  targets?: ItemTarget[];
  tip?: Tip;
  click?: () => void;
  menu?: () => MenuEntry[];
}
interface TileOptions extends SlotNode {
  key: string;
  label: string;
  image?: string;
  placeholder?: UiIcon;
  quantity?: number;
  className?: string;
  corner?: string;
}

const BODY_ICONS: Record<BodySlot, UiIcon> = {
  head: 'head', face: 'face', torso: 'torso', vest: 'vest', waist: 'waist', pouch: 'pouch',
  legs: 'legs', feet: 'feet', backpack: 'backpack',
};
const SECTIONS: BodySlot[][] = [
  ['head', 'face'], ['torso'], ['vest'], ['waist', 'pouch'], ['legs'], ['feet'], ['backpack'],
];
const WEAPON_ICONS: Record<WeaponSlot, UiIcon> = { primary1: 'rifle', primary2: 'rifle', holster: 'gun' };
const STATION_ICONS: Record<StationKind, UiIcon> = {
  hand: 'hand', workbench: 'bench', campfire: 'fire', drug_lab: 'flask', garden_plot: 'sprout',
};
const SKILL_ICONS: Record<SkillId, UiIcon> = {
  melee: 'blade', pistols: 'gun', rifles: 'rifle', woodcutting: 'axe', mining: 'pick', mechanics: 'wrench',
  electronics: 'chip', cooking: 'food', farming: 'sprout', medicine: 'cross', lockpicking: 'key', trading: 'coin',
  endurance: 'bolt',
};
const ATTRIBUTE_NAMES: Record<AttributeId, string> = { FOR: 'Força', AGI: 'Agilidade', VIT: 'Vitalidade', INT: 'Inteligência' };
const CATEGORY_NAMES = {
  weapon: 'Arma', consumable: 'Consumível', material: 'Material', loot: 'Saque', clothing: 'Vestuário',
};
const PANELS: Record<PanelTab, string> = { inventory: 'equipment-panel', crafting: 'recipe-panel', skills: 'skill-panel' };
const TAB_ICONS: Record<PanelTab, UiIcon> = { inventory: 'hand', crafting: 'craft', skills: 'star' };
const GENDERS: readonly Gender[] = ['male', 'female'];
const TABS = Object.keys(PANELS) as PanelTab[];

/** Painel de três zonas: corpo e contentores, chão à volta e equipamento ativo. */
export class InventoryPanel {
  models: Models | null = null;
  tab: PanelTab = 'inventory';
  private root = get('inventory');
  private tooltip = get('item-tooltip');
  private menu = get('context-menu');
  private nodes = new WeakMap<Element, SlotNode>();
  private collapsed = new Set<ContainerId>();
  private station: StationKind = 'hand';
  private nearby: readonly StationPoint[] = [];
  private ground: GroundEntry[] = [];
  private storage: Container[] = [];
  /** Móvel aberto com [E]. Fica no topo da coluna central. */
  private pinned: string | null = null;
  /** Móvel com o conteúdo à vista. */
  private opened: string | null = null;
  private drag: ItemSource | null = null;
  private dropElement: Element | null = null;
  private hovered: HTMLElement | null = null;
  private inventoryKey = '';
  private groundKey = '';
  private craftKey = '';

  constructor(private inventory: Inventory, private crafting: Crafting, private actions: PanelActions) {
    for (const tab of TABS) {
      const control = get(`show-${tab}`);
      control.prepend(icon(TAB_ICONS[tab]));
      control.addEventListener('click', () => this.show(tab));
    }
    for (const gender of GENDERS) get(`gender-${gender}`).addEventListener('click', () => this.actions.gender(gender));
    get('inventory-close').append(icon('close'));
    this.mark(get('ground-zone'), { targets: [{ kind: 'ground' }] });
    this.listen();
  }

  setGender(gender: Gender) {
    for (const name of GENDERS) setPressed(get(`gender-${name}`), name === gender);
  }

  get isOpen() { return !this.root.hidden; }

  open(tab: PanelTab, station?: StationKind) {
    const wasOpen = this.isOpen;
    this.root.hidden = false;
    if (station) this.station = station;
    this.show(tab);
    // As setas partem daqui para os slots. O Tab está reservado para fechar.
    if (!wasOpen) this.root.focus({ preventScroll: true });
  }

  openContainer(id: string) {
    this.pinned = id;
    this.opened = id;
    get('nearby-list').scrollTop = 0;
    this.open('inventory');
  }

  close() {
    this.pinned = null;
    this.opened = null;
    this.endDrag();
    this.closeMenu();
    this.hideTip();
    this.root.hidden = true;
  }

  private show(tab: PanelTab) {
    this.tab = tab;
    for (const name of TABS) {
      get(PANELS[name]).hidden = name !== tab;
      setPressed(get(`show-${name}`), name === tab);
    }
    this.closeMenu();
    this.hideTip();
    this.renderTab();
  }

  update(nearby: readonly StationPoint[], ground: GroundEntry[], storage: Container[]) {
    // Trocar os elementos a meio de um arrasto cancelava-o.
    if (!this.isOpen || this.drag) return;
    this.nearby = nearby;
    this.ground = ground;
    this.storage = [...storage].sort((a, b) => Number(b.id === this.pinned) - Number(a.id === this.pinned));
    const stations = nearby.map(point => point.kind).join('/');
    const inventoryKey = `${this.inventory.revision}:${this.inventory.ammo}`;
    const stackKey = (stacks: Stack[]) => stacks.map(stack => `${stack.id}${stack.quantity}`).join();
    const groundKey = [
      stations, this.opened,
      ...ground.map(({ entry, reachable }) => `${entry.id}:${reachable}:${entry.ammo ?? 0}:${stackKey(entry.stacks)}`),
      ...this.storage.map(({ id, searched, items }) => `${id}:${searched}:${stackKey(items)}`),
    ].join('/');
    const craftKey = `${stations}:${this.crafting.revision}`;
    const inventoryChanged = inventoryKey !== this.inventoryKey;
    if (inventoryChanged) this.renderBody();
    if (groundKey !== this.groundKey) this.renderGround();
    if (inventoryChanged || craftKey !== this.craftKey) this.renderTab();
    this.inventoryKey = inventoryKey;
    this.groundKey = groundKey;
    this.craftKey = craftKey;
    if (this.hovered && !this.hovered.isConnected) this.hideTip();
  }

  /** Teclas 1 a 6 sobre um item atribuem-no a esse atalho. */
  assignHovered(index: number) {
    const source = this.hovered?.isConnected ? this.nodes.get(this.hovered)?.source : undefined;
    return !!source && this.transferIfValid(source, { kind: 'hotbar', index });
  }

  // ── Slots, arrasto e teclado ─────────────────────────────────────────────

  private mark(element: HTMLElement, node: SlotNode) {
    this.nodes.set(element, node);
    element.dataset.node = '';
    if (node.source) element.draggable = true;
  }

  private find<T>(start: EventTarget | null, pick: (node: SlotNode) => T | null | undefined) {
    let element = start instanceof Element ? start.closest<HTMLElement>('[data-node]') : null;
    while (element) {
      const value = pick(this.nodes.get(element) ?? {});
      if (value) return { element, value };
      element = element.parentElement?.closest<HTMLElement>('[data-node]') ?? null;
    }
    return null;
  }

  private tile(options: TileOptions) {
    const { key, label, quantity = 1, className = '', corner } = options;
    const tile = el('div', '', `tile ${className}`.trim());
    tile.dataset.action = key;
    this.mark(tile, options);
    if (options.source || options.click || options.menu) {
      tile.setAttribute('role', 'button');
      tile.tabIndex = 0;
      tile.setAttribute('aria-label', quantity > 1 ? `${label}, ${quantity} unidades` : label);
    } else {
      tile.classList.add('empty');
    }
    if (options.source) tile.classList.add(`item-${ITEMS[options.source.id].category}`);
    if (options.image) tile.append(image(options.image));
    else if (options.placeholder) tile.append(icon(options.placeholder, 'placeholder'));
    if (corner) tile.append(el('kbd', corner));
    if (quantity > 1) tile.append(el('span', `×${quantity}`, 'quantity'));
    return tile;
  }

  private icon(id: string) { return getItemIcon(id, this.models); }

  private itemTip(source: ItemSource): Tip {
    const item = ITEMS[source.id];
    const lines: string[] = [];
    if (item.weapon) lines.push(`Dano ${weaponDamage(item.weapon)} · Alcance ${formatNumber(item.weapon.range)} m`);
    if (item.containerSlots) lines.push(`${item.containerSlots} slots`);
    if (item.damageReduction) lines.push(`−${Math.round(item.damageReduction * 100)}% de dano recebido`);
    if (item.carryBonus) lines.push(`+${kg(item.carryBonus)} de peso máximo`);
    if (item.speedBonus) lines.push(`+${Math.round(item.speedBonus * 100)}% de velocidade`);
    const hint = this.primary(source)?.label;
    return {
      title: item.name,
      meta: `${CATEGORY_NAMES[item.category]} · ${kg(item.weight * source.quantity)}${source.quantity > 1 ? ` (${kg(item.weight)} cada)` : ''}`,
      body: item.description, lines, hint: hint && `Duplo clique · ${hint}`,
    };
  }

  private itemTile(source: ItemSource, options: Omit<TileOptions, 'label' | 'source' | 'image'>) {
    return this.tile({
      quantity: source.quantity, image: this.icon(source.id), tip: this.itemTip(source),
      menu: () => this.menuFor(source), ...options, source, label: ITEMS[source.id].name,
    });
  }

  private cell(container: ContainerId, index: number, options: Partial<TileOptions> = {}) {
    const ref = { container, index };
    const stack = this.inventory.stackAt(ref);
    const base = { key: `${container}-${index}`, targets: [{ kind: 'cell', ref }] satisfies ItemTarget[], ...options };
    if (!stack) return this.tile({ ...base, label: 'Vazio', click: undefined });
    const hands = this.inventory.handsRef();
    const active = hands?.container === container && hands.index === index;
    const source: ItemSource = { kind: 'cell', ref, ...stack };
    const tip = options.click && { ...this.itemTip(source), hint: active ? undefined : 'Clique · Pôr nas mãos' };
    const tile = this.itemTile(source, tip ? { ...base, tip } : base);
    tile.classList.toggle('active', active);
    return tile;
  }

  private transferIfValid(source: ItemSource, target: ItemTarget) {
    return canTransfer(source, target, this.inventory) && this.actions.transfer(source, target);
  }

  /** Ação do duplo clique e primeira entrada do menu. */
  private primary(source: ItemSource): MenuEntry | null {
    const { id } = source;
    const send = (label: string, target: ItemTarget, name: UiIcon) =>
      ({ label, icon: name, run: () => { this.transferIfValid(source, target); } });
    if (source.kind === 'hotbar') return null;
    if (source.kind === 'ground' || source.kind === 'storage') return send('Apanhar', { kind: 'pockets' }, 'ground');
    if (source.kind === 'body') return send('Desequipar', { kind: 'pockets' }, 'close');
    const wear = wearTarget(id);
    if (wear) return send('Equipar', wear, 'torso');
    if (ITEMS[id].weapon) {
      const hands = this.inventory.handsRef();
      return hands?.container === source.ref.container && hands.index === source.ref.index
        ? { label: 'Guardar', icon: 'holster', run: this.actions.stow }
        : send('Pôr nas mãos', { kind: 'hands' }, 'hand');
    }
    if (ITEMS[id].consume || id === 'ammo_box') {
      return { label: id === 'ammo_box' ? 'Abrir caixa' : 'Usar', icon: 'use', run: () => this.actions.use(id, source.ref) };
    }
    const target = safeToggle(source);
    return send(target.kind === 'pockets' ? 'Mover para os bolsos' : 'Mover para o seguro', target, 'safe');
  }

  private menuFor(source: ItemSource): MenuEntry[] {
    const entries: MenuEntry[] = [];
    const add = (entry: MenuEntry | null) => {
      if (entry && !entries.some(({ label }) => label === entry.label)) entries.push(entry);
    };
    const send = (label: string, target: ItemTarget | null, name: UiIcon) => {
      if (target && canTransfer(source, target, this.inventory)) {
        add({ label, icon: name, run: () => { this.actions.transfer(source, target); } });
      }
    };
    add(this.primary(source));
    if (source.kind === 'ground' || source.kind === 'storage') {
      send('Equipar', wearTarget(source.id), 'torso');
      send('Pôr nas mãos', { kind: 'hands' }, 'hand');
      send('Apanhar para o seguro', { kind: 'container', container: 'safe' }, 'safe');
      return entries;
    }
    const target = safeToggle(source);
    send(target.kind === 'pockets' ? 'Mover para os bolsos' : 'Mover para o seguro', target, 'safe');
    const open = this.storage.find(({ id }) => id === this.opened);
    if (open) send(`Guardar em ${open.label}`, { kind: 'storage', container: open.id }, 'safe');
    if (source.kind === 'cell' && isQuickItem(source.id)) {
      const free = Array.from({ length: HOTBAR_SIZE }, (_, i) => i).find(i => !this.inventory.slot(i));
      if (free !== undefined && !this.hasShortcut(source.id)) send(`Atribuir ao atalho ${free + 1}`, { kind: 'hotbar', index: free }, 'grid');
    }
    if (source.kind === 'cell' && source.quantity > 1) {
      add({ label: 'Largar 1', icon: 'ground', run: () => this.actions.dropOne(source.ref) });
    }
    send(source.quantity > 1 ? `Largar ${source.quantity}` : 'Largar', { kind: 'ground' }, 'ground');
    return entries;
  }

  private hasShortcut(id: ItemId) {
    return Array.from({ length: HOTBAR_SIZE }, (_, i) => this.inventory.slot(i)).includes(id);
  }

  private shortcutMenu(index: number): MenuEntry[] {
    const current = this.inventory.slot(index);
    const entries: MenuEntry[] = this.inventory.quickItems().filter(id => id !== current).map(id => ({
      label: ITEMS[id].name, image: this.icon(id), run: () => this.actions.assign(index, id),
    }));
    if (current) entries.push({ label: 'Retirar atalho', icon: 'close', run: () => this.actions.assign(index, null) });
    return entries;
  }

  private listen() {
    this.root.addEventListener('dragstart', event => {
      const hit = this.find(event.target, node => node.source);
      if (!hit || !event.dataTransfer) return;
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', ITEMS[hit.value.id].name);
      const picture = hit.element.querySelector('img');
      if (picture) event.dataTransfer.setDragImage(picture, picture.width / 2, picture.height / 2);
      this.closeMenu();
      this.hideTip();
      this.drag = hit.value;
      this.root.classList.add('dragging');
      hit.element.classList.add('drag-source');
      for (const element of [this.root, ...this.root.querySelectorAll<HTMLElement>('[data-node]')]) {
        const targets = this.nodes.get(element)?.targets;
        if (targets?.some(target => canTransfer(hit.value, target, this.inventory))) element.classList.add('can-drop');
      }
    });
    this.root.addEventListener('dragover', event => {
      const hit = this.dropTarget(event.target);
      this.highlight(hit?.element ?? null);
      if (!hit) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
    });
    this.root.addEventListener('dragleave', event => {
      if (!(event.relatedTarget instanceof Node) || !this.root.contains(event.relatedTarget)) this.highlight(null);
    });
    this.root.addEventListener('drop', event => {
      const source = this.drag;
      const hit = this.dropTarget(event.target);
      event.preventDefault();
      this.endDrag();
      if (source && hit) this.actions.transfer(source, hit.value);
    });
    this.root.addEventListener('dragend', () => this.endDrag());

    this.root.addEventListener('click', event => {
      const hit = this.find(event.target, node => node.click);
      if (hit) hit.value();
    });
    this.root.addEventListener('dblclick', event => {
      const hit = this.find(event.target, node => node.source);
      // Nos slots de arma e atalhos o primeiro clique já atuou.
      if (!hit || this.nodes.get(hit.element)?.click || (event.target as Element).closest('button')) return;
      this.hideTip();
      this.primary(hit.value)?.run();
    });
    this.root.addEventListener('contextmenu', event => {
      event.preventDefault();
      const hit = this.find(event.target, node => node.menu);
      if (hit) this.openMenu(hit.value(), hit.element, event.clientX, event.clientY);
      else this.closeMenu();
    });
    this.root.addEventListener('pointerover', event => this.hover(event.target));
    this.root.addEventListener('pointerleave', () => this.hideTip());
    this.root.addEventListener('focusin', event => {
      if (event.target instanceof Element && event.target.matches(':focus-visible')) this.hover(event.target);
    });
    this.root.addEventListener('scroll', () => { this.hideTip(); this.closeMenu(); }, true);
    addEventListener('pointerdown', event => {
      if (!(event.target instanceof Node && this.menu.contains(event.target))) this.closeMenu();
    }, true);
    this.root.addEventListener('keydown', event => this.navigate(event, this.root));
    this.menu.addEventListener('keydown', event => this.navigate(event, this.menu));
    this.menu.addEventListener('contextmenu', event => event.preventDefault());
  }

  private dropTarget(start: EventTarget | null) {
    const source = this.drag;
    return source && this.find(start, node => node.targets?.find(target => canTransfer(source, target, this.inventory)));
  }

  private highlight(element: Element | null) {
    if (element === this.dropElement) return;
    this.dropElement?.classList.remove('drop-over');
    element?.classList.add('drop-over');
    this.dropElement = element;
  }

  private endDrag() {
    this.drag = null;
    this.highlight(null);
    this.root.classList.remove('dragging');
    for (const element of this.root.querySelectorAll('.can-drop, .drag-source')) {
      element.classList.remove('can-drop', 'drag-source');
    }
  }

  /** Enter ou Espaço abre as opções. As setas procuram o controlo mais próximo nessa direção. */
  private navigate(event: KeyboardEvent, scope: HTMLElement) {
    const current = event.target instanceof HTMLElement ? event.target : scope;
    if ((event.key === 'Enter' || event.key === ' ') && current.matches('.tile')) {
      event.preventDefault();
      const node = this.nodes.get(current);
      const box = current.getBoundingClientRect();
      if (node?.click) node.click();
      else if (node?.menu) this.openMenu(node.menu(), current, box.left + box.width / 2, box.bottom, true);
      return;
    }
    const direction = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[event.key];
    if (!direction) return;
    event.preventDefault();
    const [dx, dy] = direction;
    const from = current === scope ? { x: 0, y: 0 } : centre(current);
    let best: HTMLElement | null = null;
    let distance = Infinity;
    for (const control of scope.querySelectorAll<HTMLElement>('button:not(:disabled), [role="button"]')) {
      if (control === current || !control.offsetParent) continue;
      const to = centre(control);
      const along = (to.x - from.x) * dx + (to.y - from.y) * dy;
      const across = Math.abs((to.x - from.x) * dy) + Math.abs((to.y - from.y) * dx);
      if (along < 2 && current !== scope) continue;
      const score = along + across * 2.5;
      if (score >= distance) continue;
      best = control;
      distance = score;
    }
    best?.focus();
  }

  // ── Dica e menu de opções ────────────────────────────────────────────────

  private hover(target: EventTarget | null) {
    if (this.drag || !this.menu.hidden) return;
    const hit = this.find(target, node => node.tip);
    if (hit?.element === this.hovered) return;
    if (!hit) {
      this.hideTip();
      return;
    }
    const { title, meta, body, lines = [], hint } = hit.value;
    this.hovered = hit.element;
    const parts = [el('strong', title)];
    if (meta) parts.push(el('span', meta, 'tip-meta'));
    if (body) parts.push(el('p', body));
    for (const text of lines) parts.push(el('span', text, 'tip-line'));
    if (hint) parts.push(el('span', hint, 'tip-hint'));
    this.tooltip.replaceChildren(...parts);
    this.tooltip.hidden = false;
    const anchor = hit.element.getBoundingClientRect();
    // Fora do painel, para não tapar os slots vizinhos.
    const zone = (hit.element.closest('.side-panel, #ground-panel') ?? hit.element).getBoundingClientRect();
    const right = zone.right + 8 + this.tooltip.offsetWidth < innerWidth;
    place(this.tooltip, right ? zone.right + 8 : zone.left - 8 - this.tooltip.offsetWidth, anchor.top);
  }

  private hideTip() {
    this.hovered = null;
    this.tooltip.hidden = true;
  }

  private openMenu(entries: MenuEntry[], anchor: HTMLElement, x: number, y: number, focus = false) {
    this.hideTip();
    const returnFocus = anchor.dataset.action;
    const controls = entries.map(entry => {
      const control = button('', () => {
        this.closeMenu();
        entry.run();
        const next = returnFocus && Array.from(this.root.querySelectorAll<HTMLElement>('[data-action]'))
          .find(element => element.dataset.action === returnFocus && element.tabIndex >= 0);
        (next || this.root).focus({ preventScroll: true });
      });
      control.setAttribute('role', 'menuitem');
      if (entry.image) control.append(image(entry.image));
      else if (entry.icon) control.append(icon(entry.icon));
      control.append(el('span', entry.label));
      return control;
    });
    this.menu.replaceChildren(...controls.length ? controls : [el('p', 'Sem armas nem consumíveis para atribuir.')]);
    this.menu.hidden = false;
    place(this.menu, x, y);
    if (focus) controls[0]?.focus();
  }

  private closeMenu() { this.menu.hidden = true; }

  // ── Esquerda: corpo e contentores ────────────────────────────────────────

  private renderBody() {
    const { inventory } = this;
    const weight = inventory.getTotalWeight();
    setText(get('panel-load'), `${formatNumber(weight)} / ${kg(inventory.maxWeight)} · ${inventory.occupiedSlots}/${inventory.slotCount} slots`);
    const meter = get<HTMLMeterElement>('panel-weight');
    meter.max = inventory.maxWeight;
    meter.value = weight;
    meter.classList.toggle('low', weight > inventory.maxWeight * 0.85);
    replaceContents(get('body-sections'), SECTIONS.map(slots => this.renderSection(slots)));
    replaceContents(get('safe-section'), [this.renderSafe()]);
  }

  private renderSection(slots: BodySlot[]) {
    const containers = slots.filter(slot => this.inventory.cells(slot).length);
    const section = el('section', '', 'body-section');
    section.classList.toggle('vacant', slots.every(slot => !this.inventory.equippedClothing(slot)));
    section.setAttribute('aria-label', slots.map(slot => BODY_SLOTS[slot]).join(' e '));
    this.mark(section, {
      targets: [
        ...slots.map(slot => ({ kind: 'body', slot }) satisfies ItemTarget),
        ...containers.map(container => ({ kind: 'container', container }) satisfies ItemTarget),
      ],
    });
    const row = el('div', '', 'gear-row');
    row.append(...slots.map(slot => this.gearCard(slot)));
    section.append(row, ...containers.filter(slot => !this.collapsed.has(slot)).map(slot => this.grid(slot)));
    return section;
  }

  private gearCard(slot: BodySlot) {
    const id = this.inventory.equippedClothing(slot);
    const cells = this.inventory.cells(slot);
    const card = el('div', '', id ? 'gear-card' : 'gear-card vacant');
    const targets: ItemTarget[] = [{ kind: 'body', slot }];
    const source: ItemSource | null = id ? { kind: 'body', slot, id, quantity: 1 } : null;
    card.append(source
      ? this.itemTile(source, { key: `gear-${slot}`, targets, className: 'gear' })
      : this.tile({ key: `gear-${slot}`, label: BODY_SLOTS[slot], targets, placeholder: BODY_ICONS[slot], className: 'gear' }));

    const text = [el('small', BODY_SLOTS[slot]), el('strong', id ? ITEMS[id].name : 'Vazio')];
    if (cells.length) {
      const toggle = this.collapseToggle(slot, text);
      toggle.append(el('span', `${kg(this.inventory.weightIn([slot]))} · ${cells.filter(Boolean).length}/${cells.length}`, 'gear-meta'));
      card.append(toggle);
    } else {
      const label = el('div', '', 'gear-text');
      label.append(...text);
      card.append(label);
    }
    if (id) {
      const remove = button('', () => { this.actions.transfer(source!, { kind: 'pockets' }); }, `unequip-${slot}`);
      remove.className = 'icon-button';
      remove.title = 'Desequipar';
      remove.setAttribute('aria-label', `Desequipar · ${ITEMS[id].name}`);
      remove.append(icon('close'));
      card.append(remove);
    }
    return card;
  }

  private collapseToggle(slot: ContainerId, text: HTMLElement[]) {
    const open = !this.collapsed.has(slot);
    const toggle = button('', () => {
      if (!this.collapsed.delete(slot)) this.collapsed.add(slot);
      this.renderBody();
    }, `toggle-${slot}`);
    toggle.className = 'gear-text';
    toggle.setAttribute('aria-expanded', String(open));
    toggle.append(...text, icon('chevron', 'chevron'));
    return toggle;
  }

  private grid(container: ContainerId) {
    const grid = el('div', '', 'cells');
    grid.append(...this.inventory.cells(container).map((_, index) => this.cell(container, index)));
    return grid;
  }

  private renderSafe() {
    const cells = this.inventory.cells('safe');
    const section = el('section', '', 'body-section safe');
    section.setAttribute('aria-label', 'Contentor seguro');
    this.mark(section, { targets: [{ kind: 'container', container: 'safe' }] });
    const card = el('div', '', 'gear-card');
    const emblem = el('span', '', 'emblem');
    emblem.append(icon('safe'));
    const toggle = this.collapseToggle('safe', [el('small', 'Protegido na morte'), el('strong', 'Contentor seguro')]);
    toggle.append(el('span', `${kg(this.inventory.weightIn(['safe']))} · ${cells.filter(Boolean).length}/${cells.length}`, 'gear-meta'));
    card.append(emblem, toggle);
    section.append(card);
    if (!this.collapsed.has('safe')) section.append(this.grid('safe'));
    return section;
  }

  // ── Centro: móveis, chão e estações ──────────────────────────────────────

  private renderGround() {
    const { ground } = this;
    const loose = ground.filter(({ entry }) => !entry.bag);
    const bags = ground.filter(({ entry }) => entry.bag);
    const [first, ...others] = this.storage.map(entry => this.containerCard(entry));
    const content: HTMLElement[] = [];
    if (first) content.push(first);
    if (this.nearby.length) {
      const row = el('div', '', 'station-row');
      for (const kind of new Set(this.nearby.map(point => point.kind))) {
        const control = button('', () => this.actions.station(kind), `station-${kind}`);
        control.append(image(this.icon(kind)), el('span', STATION_ACTIONS[kind]));
        row.append(control);
      }
      content.push(row);
    }
    if (loose.length) {
      const grid = el('div', '', 'cells');
      grid.append(...loose.map(({ entry, reachable }) => this.groundTile(entry, 0, reachable)));
      content.push(grid);
    }
    for (const { entry, reachable } of bags) {
      const bag = el('section', '', 'ground-bag');
      const header = el('header');
      const title = el('div', '', 'gear-text');
      title.append(el('strong', pickupLabel(entry)));
      if (entry.ammo) title.append(el('span', `${entry.ammo} balas`, 'gear-meta'));
      header.append(image(this.icon('loot_bag')), title,
        button(reachable ? 'Apanhar tudo' : 'Sem acesso', () => this.actions.pickup(entry), `take-${entry.id}`, !reachable));
      const grid = el('div', '', 'cells');
      grid.append(...entry.stacks.map((_, index) => this.groundTile(entry, index, reachable)));
      bag.append(header, grid);
      content.push(bag);
    }
    content.push(...others);
    const count = loose.length + bags.reduce((total, { entry }) => total + entry.stacks.length, 0)
      + this.storage.reduce((total, { searched, items }) => total + (searched ? items.length : 0), 0);
    setText(get('ground-count'), count === 1 ? '1 item' : `${count} itens`);
    if (!ground.length && !this.storage.length) content.push(el('p', 'Nada no chão. Arrasta para aqui o que quiseres largar.', 'empty-copy'));
    replaceContents(get('nearby-list'), content);
  }

  /** Cabeçalho com o nome do móvel. Clicar mostra ou esconde o conteúdo. */
  private containerCard(entry: Container) {
    const { id, label, items, searched, slots } = entry;
    const open = id === this.opened;
    const card = el('section', '', open ? 'ground-bag container open' : 'ground-bag container');
    card.setAttribute('aria-label', label);
    this.mark(card, { targets: [{ kind: 'storage', container: id }] });
    const header = el('header');
    const toggle = button('', () => {
      this.opened = open ? null : id;
      if (open) this.renderGround();
      else this.actions.search(id);
    }, `container-${id}`);
    toggle.className = 'gear-text';
    toggle.setAttribute('aria-expanded', String(open));
    const status = !searched ? 'Por revistar' : items.length ? `${items.length}/${slots} slots` : 'Vazio';
    toggle.append(el('small', status), el('strong', label), icon('chevron', 'chevron'));
    header.append(image(this.icon(entry.kind)), toggle);
    if (open && items.length) header.append(button('Apanhar tudo', () => this.actions.takeAll(id), `take-${id}`));
    card.append(header);
    if (open) {
      const grid = el('div', '', 'cells');
      for (let index = 0; index < slots; index++) {
        const stack = items[index];
        const key = `storage-${id}-${index}`;
        grid.append(stack ? this.itemTile({ kind: 'storage', container: id, index, ...stack }, { key })
          : this.tile({ key, label: 'Vazio' }));
      }
      card.append(grid);
    }
    return card;
  }

  private groundTile(entry: Pickup, index: number, reachable: boolean) {
    const source: ItemSource = { kind: 'ground', entry: entry.id, index, ...entry.stacks[index] };
    const key = `ground-${entry.id}-${index}`;
    if (reachable) return this.itemTile(source, { key });
    const tile = this.tile({
      key, label: ITEMS[source.id].name, image: this.icon(source.id), quantity: source.quantity, className: 'unreachable',
      tip: { ...this.itemTip(source), hint: 'Sem acesso a partir daqui' },
    });
    tile.append(icon('lock', 'badge'));
    return tile;
  }

  // ── Direita: mãos, crafting e skills ─────────────────────────────────────

  private renderTab() {
    if (this.tab === 'inventory') this.renderEquipment();
    else if (this.tab === 'crafting') this.renderCrafting();
    else this.renderSkills();
  }

  private renderEquipment() {
    const weapons = el('div', '', 'weapon-slots');
    for (const slot of Object.keys(WEAPON_SLOTS) as WeaponSlot[]) {
      const holder = el('div', '', 'weapon-slot');
      const stack = this.inventory.stackAt({ container: slot, index: 0 });
      holder.append(el('small', WEAPON_SLOTS[slot]), this.cell(slot, 0, {
        placeholder: WEAPON_ICONS[slot],
        click: stack ? () => {
          if (this.inventory.equipped !== stack.id) {
            this.transferIfValid({ kind: 'cell', ref: { container: slot, index: 0 }, ...stack }, { kind: 'hands' });
          }
        } : undefined,
      }));
      weapons.append(holder);
    }
    const shortcuts = el('div', '', 'shortcuts');
    for (let index = 0; index < HOTBAR_SIZE; index++) shortcuts.append(this.shortcutTile(index));
    replaceContents(get('equipment-panel'), [
      heading('Nas mãos'), this.handsCard(), heading('Armas', 'Clica para empunhar'), weapons,
      heading('Atalhos', '1–6 sobre um item atribui'), shortcuts,
    ]);
  }

  private shortcutTile(index: number) {
    const id = this.inventory.slot(index);
    const options = {
      key: `shortcut-${index}`, corner: String(index + 1), targets: [{ kind: 'hotbar', index }] satisfies ItemTarget[],
      menu: () => this.shortcutMenu(index),
      click: () => {
        const tile = get('equipment-panel').querySelector<HTMLElement>(`[data-action="shortcut-${index}"]`)!;
        const box = tile.getBoundingClientRect();
        this.openMenu(this.shortcutMenu(index), tile, box.left, box.bottom + 4, tile.matches(':focus-visible'));
      },
    };
    if (!id) return this.tile({ ...options, label: `Atalho ${index + 1}, vazio` });
    const quantity = ITEMS[id].weapon ? 1 : this.inventory.countItem(id);
    const tile = this.itemTile({ kind: 'hotbar', index, id, quantity }, options);
    tile.classList.toggle('active', id === this.inventory.equipped);
    return tile;
  }

  private handsCard() {
    const { inventory } = this;
    const id = inventory.equipped;
    const ref = inventory.handsRef();
    const weapon = (id && ITEMS[id].weapon) || FISTS;
    const card = el('section', '', 'hands-card');
    const targets: ItemTarget[] = [{ kind: 'hands' }];
    this.mark(card, { targets });
    card.append(id && ref
      ? this.itemTile({ kind: 'cell', ref, id, quantity: 1 }, { key: 'hands', targets, className: 'hands' })
      : this.tile({ key: 'hands', label: 'Punhos', targets, placeholder: 'fist', className: 'hands' }));
    const info = el('div', '', 'hands-info');
    info.append(el('strong', id ? ITEMS[id].name : 'Punhos'),
      el('small', weapon.kind === 'ranged' ? 'Arma de fogo' : 'Corpo a corpo'));
    const stats = el('dl');
    const stat = (name: string, value: string) => {
      const row = el('div');
      row.append(el('dt', name), el('dd', value));
      stats.append(row);
    };
    stat('Dano', weaponDamage(weapon));
    stat('Alcance', `${formatNumber(weapon.range)} m`);
    if (weapon.kind === 'ranged') stat('Balas', String(inventory.ammo));
    else stat('Arco', `${weapon.arcDeg}°`);
    info.append(stats);
    card.append(info);
    if (id) {
      const controls = el('div', '', 'hands-actions');
      if (weapon.kind === 'ranged') {
        const boxes = inventory.countItem('ammo_box');
        const reload = button('', this.actions.reload, 'reload', !boxes);
        reload.append(el('kbd', 'R'), el('span', boxes ? 'Recarregar' : 'Sem caixas'));
        controls.append(reload);
      }
      controls.append(button('Guardar', this.actions.stow, 'stow'));
      card.append(controls);
    }
    return card;
  }

  private renderCrafting() {
    const near = (station: StationKind) => station !== 'hand' && this.nearby.some(point => point.kind === station);
    replaceContents(get('station-filters'), (Object.keys(STATION_NAMES) as StationKind[]).map(station => {
      const filter = button('', () => {
        this.station = station;
        get('recipe-list').scrollTop = 0;
        this.renderCrafting();
      }, `filter-${station}`);
      filter.append(icon(STATION_ICONS[station]), el('span', STATION_NAMES[station]));
      filter.classList.toggle('near', near(station));
      if (near(station)) filter.setAttribute('aria-label', `${STATION_NAMES[station]}, ao alcance`);
      setPressed(filter, station === this.station);
      return filter;
    }));
    const reachable = this.station === 'hand' || near(this.station);
    const rows: HTMLElement[] = this.crafting.recipes(this.station).map(recipe => this.recipeCard(recipe, reachable));
    if (!reachable) rows.unshift(el('p', `Aproxima-te da estação para fabricar: ${STATION_NAMES[this.station]}.`, 'station-note'));
    replaceContents(get('recipe-list'), rows);
  }

  private recipeCard(recipe: CraftRecipe, reachable: boolean) {
    const { check, reason } = this.crafting.check(recipe, this.nearby);
    const card = el('article', '', 'recipe');
    const { itemId, qty } = recipe.output;
    const product = el('div', '', 'tile product');
    product.append(image(this.icon(itemId)));
    if (qty > 1) product.append(el('span', `×${qty}`, 'quantity'));
    if (recipe.upgradeTarget) product.append(icon('craft', 'badge'));
    this.mark(product, { tip: { title: recipe.name, body: recipe.description, meta: recipe.upgradeTarget ? 'Melhoria de estação' : 'Produto' } });

    const list = el('ul', '', 'requirements');
    const requirement = (label: string, ready: boolean, content: (Element | string)[], tip: string) => {
      const chip = el('li', '', ready ? 'ready' : 'missing');
      chip.append(...content);
      chip.setAttribute('aria-label', `${label}, ${ready ? 'disponível' : 'em falta'}`);
      this.mark(chip, { tip: { title: label, meta: tip } });
      list.append(chip);
    };
    const itemName = (id: string) => isItemId(id) ? ITEMS[id].name : id;
    for (const { itemId, qty } of recipe.ingredients) {
      const missing = check.missingIngredients.find(entry => entry.itemId === itemId)?.qty ?? 0;
      requirement(itemName(itemId), !missing, [image(this.icon(itemId)), `${qty - missing}/${qty}`], `Ingrediente · tens ${qty - missing} de ${qty}`);
    }
    for (const tool of recipe.tools ?? []) {
      const ready = !check.missingTools.includes(tool);
      requirement(itemName(tool), ready, [image(this.icon(tool)), icon(ready ? 'use' : 'close')], 'Ferramenta · não é consumida');
    }
    const { level } = this.crafting.skills.skills[recipe.skill];
    requirement(SKILL_NAMES[recipe.skill], !check.missingSkill,
      [icon(SKILL_ICONS[recipe.skill]), `${level}/${recipe.minSkillLevel}`], `Skill · nível ${level}, pede ${recipe.minSkillLevel}`);
    if (recipe.blueprintRequired) {
      requirement('Projeto técnico', !check.missingBlueprint, [image(this.icon('blueprint')), icon(check.missingBlueprint ? 'close' : 'use')], 'Projeto necessário');
    }

    const body = el('div', '', 'recipe-body');
    body.append(el('h3', recipe.name), list);
    if (reachable && reason) body.append(el('p', reason, 'recipe-note'));
    const craft = button('Fabricar', () => this.actions.craft(recipe.id), recipe.id, !check.ok || !!reason);
    craft.setAttribute('aria-label', `Fabricar · ${recipe.name}`);
    card.append(product, body, craft);
    return card;
  }

  private renderSkills() {
    const state = this.crafting.skills;
    const attributes = el('div', '', 'attributes');
    for (const [id, value] of Object.entries(getAttributes(state)) as [AttributeId, number][]) {
      const badge = el('div');
      badge.append(el('small', id), el('strong', formatNumber(value)));
      this.mark(badge, { tip: { title: ATTRIBUTE_NAMES[id], meta: 'Média das skills', body: ATTRIBUTE_SKILLS[id].map(skill => SKILL_NAMES[skill]).join(', ') } });
      attributes.append(badge);
    }
    const groups = Object.entries(SKILL_GROUPS).flatMap(([name, skills]) => [heading(name), ...skills.map(id => {
      const { level, xp } = state.skills[id];
      const max = xpToNextLevel(level);
      const row = el('div', '', 'skill');
      const bar = el('progress');
      bar.max = max || 1;
      bar.value = max ? xp : 1;
      bar.setAttribute('aria-label', `XP · ${SKILL_NAMES[id]}`);
      row.append(icon(SKILL_ICONS[id]), el('strong', SKILL_NAMES[id]),
        el('small', max ? `${formatNumber(xp)} / ${max} XP` : 'Nível máximo'), el('span', String(level), 'skill-level'), bar);
      return row;
    })]);
    replaceContents(get('skill-panel'), [attributes, ...groups]);
  }
}

function heading(title: string, note = '') {
  const element = el('h3', title, 'group-title');
  if (note) element.append(el('small', note));
  return element;
}

function weaponDamage(weapon: typeof FISTS) {
  return weapon.kind === 'ranged' && weapon.pellets ? `${weapon.damage} ×${weapon.pellets}` : String(weapon.damage);
}

function centre(element: Element) {
  const box = element.getBoundingClientRect();
  return { x: box.left + box.width / 2, y: box.top + box.height / 2 };
}

function place(element: HTMLElement, x: number, y: number) {
  element.style.left = `${Math.max(8, Math.min(x, innerWidth - element.offsetWidth - 8))}px`;
  element.style.top = `${Math.max(8, Math.min(y, innerHeight - element.offsetHeight - 8))}px`;
}
