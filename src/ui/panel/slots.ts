import { image, el, kg, formatNumber } from '../../dom';
import { HOTBAR_SIZE, isQuickItem, type Inventory } from '../../inventory';
import { ITEMS } from '../../items';
import type { ContainerId } from '../../inventory';
import { canTransfer, safeToggle, wearTarget, type ItemSource, type ItemTarget } from '../../transfer';
import { effectiveRange, isWeaponMod, WEAPON_MOD_INFO } from '../../weaponMods';
import { icon as svgIcon, type UiIcon } from '../icons/ui-glyphs';
import { weaponDamage } from './format';
import type { PanelState } from './state';
import { CATEGORY_NAMES, type MenuEntry, type PanelActions, type SlotNode, type TileOptions } from './types';

function normalize(value: string) {
  return value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
}

/** Constrói tiles, dicas e menus de opções a partir do inventário. */
export class SlotBuilder {
  private nodes = new WeakMap<Element, SlotNode>();

  constructor(
    private inventory: Inventory,
    private actions: PanelActions,
    private state: PanelState,
    readonly itemIcon: (id: string) => string,
  ) {}

  mark(element: HTMLElement, node: SlotNode) {
    this.nodes.set(element, node);
    element.dataset.node = '';
    if (node.source) element.draggable = true;
  }

  nodeOf(element: Element) {
    return this.nodes.get(element);
  }

  find<T>(start: EventTarget | null, pick: (node: SlotNode) => T | null | undefined) {
    let element = start instanceof Element ? start.closest<HTMLElement>('[data-node]') : null;
    while (element) {
      const value = pick(this.nodes.get(element) ?? {});
      if (value) return { element, value };
      element = element.parentElement?.closest<HTMLElement>('[data-node]') ?? null;
    }
    return null;
  }

  transferIfValid(source: ItemSource, target: ItemTarget) {
    return canTransfer(source, target, this.inventory) && this.actions.transfer(source, target);
  }

  tile(options: TileOptions) {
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
    if (options.source) {
      tile.classList.add(`item-${ITEMS[options.source.id].category}`);
      if (!this.matchesFilter(options.source.id)) tile.classList.add('filtered-out');
    }
    if (options.image) tile.append(image(options.image));
    else if (options.placeholder) tile.append(svgIcon(options.placeholder, 'placeholder'));
    if (corner) tile.append(el('kbd', corner));
    if (quantity > 1) tile.append(el('span', `×${quantity}`, 'quantity'));
    return tile;
  }

  private matchesFilter(id: ItemSource['id']) {
    const { query, category } = this.state;
    if (category !== 'all' && ITEMS[id].category !== category) return false;
    const term = normalize(query.trim());
    if (!term) return true;
    return normalize(`${ITEMS[id].name} ${ITEMS[id].description}`).includes(term);
  }

  itemTip(source: ItemSource) {
    const item = ITEMS[source.id];
    const lines: string[] = [];
    const mods = item.weapon ? this.inventory.installedMods(source.id) : [];
    if (item.weapon) lines.push(`Dano ${weaponDamage(item.weapon)} · Alcance ${formatNumber(effectiveRange(item.weapon, mods))} m`);
    if (isWeaponMod(source.id)) {
      lines.push(WEAPON_MOD_INFO[source.id].effect);
      lines.push('Install on the equipped firearm.');
    }
    if (mods.length) {
      lines.push(`Installed mods: ${mods.map(mod => WEAPON_MOD_INFO[mod].name).join(', ')}`);
      for (const mod of mods) lines.push(`${WEAPON_MOD_INFO[mod].name}: ${WEAPON_MOD_INFO[mod].effect}`);
    }
    const equipped = this.inventory.equipped;
    if (item.weapon && equipped && equipped !== source.id && ITEMS[equipped].weapon) {
      const other = ITEMS[equipped].weapon!;
      const otherMods = this.inventory.installedMods(equipped);
      const delta = (label: string, from: number, to: number, suffix = '') => {
        const diff = to - from;
        const sign = diff > 0 ? '+' : diff < 0 ? '−' : '';
        lines.push(`${label} ${formatNumber(from)} → ${formatNumber(to)}${suffix} (${sign}${formatNumber(Math.abs(diff))}${suffix})`);
      };
      lines.push(`Equipado: ${ITEMS[equipped].name}`);
      delta('Dano', other.damage, item.weapon.damage);
      delta('Alcance', effectiveRange(other, otherMods), effectiveRange(item.weapon, mods), ' m');
    }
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

  itemTile(source: ItemSource, options: Omit<TileOptions, 'label' | 'source' | 'image'>) {
    return this.tile({
      quantity: source.quantity, image: this.itemIcon(source.id), tip: this.itemTip(source),
      menu: () => this.menuFor(source), ...options, source, label: ITEMS[source.id].name,
    });
  }

  cell(container: ContainerId, index: number, options: Partial<TileOptions> = {}) {
    const ref = { container, index };
    const stack = this.inventory.stackAt(ref);
    const base = { key: `${container}-${index}`, targets: [{ kind: 'cell', ref }] satisfies ItemTarget[], ...options };
    if (!stack) return this.tile({ ...base, label: 'Vazio', click: undefined });
    const hands = this.inventory.handsRef();
    const active = hands != null && hands.container === container && hands.index === index;
    const source: ItemSource = { kind: 'cell', ref, ...stack };
    const tip = options.click && { ...this.itemTip(source), hint: active ? undefined : 'Clique · Pôr nas mãos' };
    const tile = this.itemTile(source, tip ? { ...base, tip } : base);
    tile.classList.toggle('active', active);
    return tile;
  }

  /** Ação do duplo clique e primeira entrada do menu. */
  primary(source: ItemSource): MenuEntry | null {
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
    if (isWeaponMod(id)) {
      return {
        label: `Install ${WEAPON_MOD_INFO[id].name.toLowerCase()}`,
        icon: 'use',
        run: () => this.actions.use(id, source.ref),
      };
    }
    if (ITEMS[id].consume || id === 'ammo_box') {
      return { label: id === 'ammo_box' ? 'Abrir caixa' : 'Usar', icon: 'use', run: () => this.actions.use(id, source.ref) };
    }
    const target = safeToggle(source);
    return send(target.kind === 'pockets' ? 'Mover para os bolsos' : 'Mover para o seguro', target, 'safe');
  }

  menuFor(source: ItemSource): MenuEntry[] {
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
    const open = this.state.storage.find(({ id }) => id === this.state.opened);
    if (open) send(`Guardar em ${open.label}`, { kind: 'storage', container: open.id }, 'safe');
    if (source.kind === 'cell' && isQuickItem(source.id)) {
      const free = Array.from({ length: HOTBAR_SIZE }, (_, i) => i).find(i => !this.inventory.slot(i));
      if (free !== undefined && !this.hasShortcut(source.id)) send(`Atribuir ao atalho ${free + 1}`, { kind: 'hotbar', index: free }, 'grid');
    }
    if (source.kind === 'cell' && source.quantity > 1) {
      add({ label: 'Dividir metade', icon: 'grid', run: () => this.actions.split(source.ref) });
      add({ label: 'Largar 1', icon: 'ground', run: () => this.actions.dropOne(source.ref) });
    }
    send(source.quantity > 1 ? `Largar ${source.quantity}` : 'Largar', { kind: 'ground' }, 'ground');
    return entries;
  }

  private hasShortcut(id: ItemSource['id']) {
    return Array.from({ length: HOTBAR_SIZE }, (_, i) => this.inventory.slot(i)).includes(id);
  }

  shortcutMenu(index: number): MenuEntry[] {
    const current = this.inventory.slot(index);
    const entries: MenuEntry[] = this.inventory.quickItems().filter(id => id !== current).map(id => ({
      label: ITEMS[id].name, image: this.itemIcon(id), run: () => this.actions.assign(index, id),
    }));
    if (current) entries.push({ label: 'Retirar atalho', icon: 'close', run: () => this.actions.assign(index, null) });
    return entries;
  }
}
