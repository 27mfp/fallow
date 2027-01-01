import type { Models } from '../assets';
import type { Container } from '../containers';
import type { Crafting } from '../crafting';
import type { Gender } from '../entities';
import { button, get, setPressed } from '../dom';
import type { Inventory, ContainerId } from '../inventory';
import type { ItemCategory } from '../items';
import { getItemIcon } from './icons/item-thumbnails';
import { icon } from './icons/ui-glyphs';
import { renderBody } from './panel/body';
import type { PanelRenderContext } from './panel/context';
import { renderCrafting } from './panel/crafting';
import { renderEquipment } from './panel/equipment';
import { renderGround } from './panel/ground';
import { PanelInteractions } from './panel/interactions';
import { renderSkills } from './panel/skills';
import { SlotBuilder } from './panel/slots';
import { PanelState } from './panel/state';
import {
  CATEGORY_ICONS, CATEGORY_NAMES, GENDERS, PANELS, TABS, TAB_ICONS, type GroundEntry, type PanelActions, type PanelTab,
} from './panel/types';
import type { StationKind } from '../recipes';
import type { StationPoint } from '../stations';

/** Three-zone panel: body and containers, ground around you and active gear. */
export class InventoryPanel {
  models: Models | null = null;
  private root = get('inventory');
  private tooltip = get('item-tooltip');
  private menu = get('context-menu');
  private state = new PanelState();
  private slots: SlotBuilder;
  private interactions: PanelInteractions;
  private ctx: PanelRenderContext;
  private inventoryKey = '';
  private groundKey = '';
  private craftKey = '';

  constructor(private inventory: Inventory, private crafting: Crafting, private actions: PanelActions) {
    this.slots = new SlotBuilder(inventory, actions, this.state, id => this.icon(id));
    this.interactions = new PanelInteractions(
      this.root, this.tooltip, this.menu, this.state, this.slots, inventory, actions,
    );
    this.ctx = {
      inventory, crafting, actions, state: this.state, slots: this.slots,
      icon: id => this.icon(id),
      toggleCollapse: slot => this.toggleCollapse(slot),
      openMenu: (entries, anchor, x, y, focus) => this.interactions.openMenu(entries, anchor, x, y, focus),
      hideTip: () => this.interactions.hideTip(),
      search: id => actions.search(id),
      renderBody: () => this.renderBody(),
      renderGround: () => this.renderGround(),
      renderCrafting: () => this.renderCrafting(),
      selectStation: station => this.selectStation(station),
    };
    for (const tab of TABS) {
      const control = get(`show-${tab}`);
      control.prepend(icon(TAB_ICONS[tab]));
      control.addEventListener('click', () => this.show(tab));
    }
    for (const gender of GENDERS) get(`gender-${gender}`).addEventListener('click', () => this.actions.gender(gender));
    get('inventory-close').append(icon('close'));
    this.buildFilters();
    const sort = get('sort-pockets');
    sort.replaceChildren(icon('sort'));
    sort.setAttribute('aria-label', 'Sort pockets');
    sort.title = 'Sort pockets · merge stacks';
    sort.addEventListener('click', () => actions.sort());
    const search = get<HTMLInputElement>('item-search');
    const searchBox = search.closest('.search-box');
    if (searchBox) searchBox.prepend(icon('search'));
    else search.before(icon('search'));
    search.addEventListener('input', () => {
      this.state.query = search.value;
      this.applyFilter();
    });
    this.slots.mark(get('ground-zone'), { targets: [{ kind: 'ground' }] });
    this.interactions.listen();
  }

  private buildFilters() {
    const options: { id: ItemCategory | 'all'; label: string }[] = [
      { id: 'all', label: 'All' },
      ...Object.entries(CATEGORY_NAMES).map(([id, label]) => ({ id: id as keyof typeof CATEGORY_NAMES, label })),
    ];
    const host = get('item-filters');
    host.replaceChildren(...options.map(option => {
      const control = button('', () => {
        this.state.category = option.id;
        this.applyFilter();
      }, `filter-${option.id}`);
      const label = option.id === 'all' ? 'All items' : `Filter: ${option.label}`;
      control.append(icon(CATEGORY_ICONS[option.id]));
      control.setAttribute('aria-label', label);
      control.title = option.label;
      setPressed(control, option.id === this.state.category);
      return control;
    }));
  }

  private applyFilter() {
    for (const chip of get('item-filters').querySelectorAll<HTMLElement>('button')) {
      setPressed(chip, chip.dataset.action === `filter-${this.state.category}`);
    }
    this.renderBody();
    this.renderGround();
  }

  get tab() { return this.state.tab; }
  get isOpen() { return !this.root.hidden; }

  private icon(id: string) { return getItemIcon(id, this.models); }

  setGender(gender: Gender) {
    for (const name of GENDERS) setPressed(get(`gender-${name}`), name === gender);
  }

  open(tab: PanelTab, station?: StationKind) {
    const wasOpen = this.isOpen;
    this.root.hidden = false;
    if (station) this.state.station = station;
    this.show(tab);
    // Arrow keys start here and move to the slots. Tab is reserved for closing.
    if (!wasOpen) this.root.focus({ preventScroll: true });
  }

  openContainer(id: string) {
    this.state.pinned = id;
    this.state.opened = id;
    get('nearby-list').scrollTop = 0;
    this.open('inventory');
  }

  close() {
    this.state.pinned = null;
    this.state.opened = null;
    this.interactions.endDrag();
    this.interactions.closeMenu();
    this.interactions.hideTip();
    this.root.hidden = true;
  }

  private show(tab: PanelTab) {
    this.state.tab = tab;
    for (const name of TABS) {
      get(PANELS[name]).hidden = name !== tab;
      setPressed(get(`show-${name}`), name === tab);
    }
    this.interactions.closeMenu();
    this.interactions.hideTip();
    this.renderTab();
  }

  update(nearby: readonly StationPoint[], ground: GroundEntry[], storage: Container[]) {
    // Replacing elements mid-drag used to cancel the drag.
    if (!this.isOpen || this.interactions.isDragging) return;
    this.state.nearby = nearby;
    this.state.ground = ground;
    this.state.storage = [...storage].sort((a, b) => Number(b.id === this.state.pinned) - Number(a.id === this.state.pinned));
    const stations = nearby.map(point => point.kind).join('/');
    const inventoryKey = `${this.inventory.revision}:${this.inventory.ammo}`;
    const stackKey = (stacks: { id: string; quantity: number }[]) => stacks.map(stack => `${stack.id}${stack.quantity}`).join();
    const groundKey = [
      stations, this.state.opened,
      ...ground.map(({ entry, reachable }) => `${entry.id}:${reachable}:${entry.ammo ?? 0}:${stackKey(entry.stacks)}`),
      ...this.state.storage.map(({ id, searched, items }) => `${id}:${searched}:${stackKey(items)}`),
    ].join('/');
    const craftKey = `${stations}:${this.crafting.revision}`;
    const inventoryChanged = inventoryKey !== this.inventoryKey;
    if (inventoryChanged) this.renderBody();
    if (groundKey !== this.groundKey) this.renderGround();
    if (inventoryChanged || craftKey !== this.craftKey) this.renderTab();
    this.inventoryKey = inventoryKey;
    this.groundKey = groundKey;
    this.craftKey = craftKey;
    if (this.state.hovered && !this.state.hovered.isConnected) this.interactions.hideTip();
  }

  /** Keys 1 to 6 over an item assign it to that shortcut. */
  assignHovered(index: number) {
    const hovered = this.state.hovered;
    const source = hovered?.isConnected ? this.slots.nodeOf(hovered)?.source : undefined;
    return !!source && this.slots.transferIfValid(source, { kind: 'hotbar', index });
  }

  private toggleCollapse(slot: ContainerId) {
    if (!this.state.collapsed.delete(slot)) this.state.collapsed.add(slot);
    this.renderBody();
  }

  private selectStation(station: StationKind) {
    this.state.station = station;
    get('recipe-list').scrollTop = 0;
    this.renderCrafting();
  }

  private renderBody() { renderBody(this.ctx); }
  private renderGround() { renderGround(this.ctx); }
  private renderCrafting() { renderCrafting(this.ctx); }

  private renderTab() {
    if (this.state.tab === 'inventory') renderEquipment(this.ctx);
    else if (this.state.tab === 'crafting') this.renderCrafting();
    else renderSkills(this.ctx);
  }
}

export type { GroundEntry, PanelActions, PanelTab };
