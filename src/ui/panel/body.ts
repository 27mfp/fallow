import { button, el, formatNumber, get, kg, replaceContents, setText } from '../../dom';
import { BODY_SLOTS, ITEMS, type BodySlot } from '../../items';
import type { ContainerId } from '../../inventory';
import type { ItemTarget } from '../../transfer';
import { icon } from '../icons/ui-glyphs';
import type { PanelRenderContext } from './context';
import { BODY_ICONS, SECTIONS } from './types';

export function renderBody(ctx: PanelRenderContext) {
  const { inventory } = ctx;
  const weight = inventory.getTotalWeight();
  setText(get('panel-load'), `${formatNumber(weight)} / ${kg(inventory.maxWeight)} · ${inventory.occupiedSlots}/${inventory.slotCount} slots`);
  const meter = get<HTMLMeterElement>('panel-weight');
  meter.max = inventory.maxWeight;
  meter.value = weight;
  meter.classList.toggle('low', weight > inventory.maxWeight * 0.85);
  const worn = SECTIONS
    .map(slots => slots.filter(slot => inventory.equippedClothing(slot)))
    .filter(slots => slots.length);
  const sections = worn.length ? worn.map(slots => renderSection(ctx, slots)) : [emptyGear()];
  const body = get('body-sections');
  // Dropping clothing on the body panel still equips hidden slots.
  ctx.slots.mark(body, {
    targets: SECTIONS.flat().map(slot => ({ kind: 'body', slot }) satisfies ItemTarget),
  });
  replaceContents(body, sections);
  replaceContents(get('safe-section'), [renderSafe(ctx)]);
}

function emptyGear() {
  const empty = el('div', '', 'gear-empty');
  empty.append(icon('torso'), el('span', 'No clothing worn'));
  return empty;
}

function renderSection(ctx: PanelRenderContext, slots: BodySlot[]) {
  const { inventory, slots: builder } = ctx;
  const containers = slots.filter(slot => inventory.cells(slot).length);
  const section = el('section', '', 'body-section');
  section.setAttribute('aria-label', slots.map(slot => BODY_SLOTS[slot]).join(' and '));
  builder.mark(section, {
    targets: [
      ...slots.map(slot => ({ kind: 'body', slot }) satisfies ItemTarget),
      ...containers.map(container => ({ kind: 'container', container }) satisfies ItemTarget),
    ],
  });
  const row = el('div', '', 'gear-row');
  row.append(...slots.map(slot => gearCard(ctx, slot)));
  section.append(row, ...containers.filter(slot => !ctx.state.collapsed.has(slot)).map(slot => grid(ctx, slot)));
  return section;
}

function gearCard(ctx: PanelRenderContext, slot: BodySlot) {
  const { inventory, slots: builder, actions } = ctx;
  const id = inventory.equippedClothing(slot);
  const cells = inventory.cells(slot);
  const card = el('div', '', id ? 'gear-card' : 'gear-card vacant');
  const targets: ItemTarget[] = [{ kind: 'body', slot }];
  const source = id ? { kind: 'body' as const, slot, id, quantity: 1 } : null;
  card.append(source
    ? builder.itemTile(source, { key: `gear-${slot}`, targets, className: 'gear' })
    : builder.tile({ key: `gear-${slot}`, label: BODY_SLOTS[slot], targets, placeholder: BODY_ICONS[slot], className: 'gear' }));

  const text = [el('small', BODY_SLOTS[slot]), el('strong', id ? ITEMS[id].name : 'Empty')];
  if (cells.length) {
    const toggle = collapseToggle(ctx, slot, text);
    toggle.append(el('span', `${kg(inventory.weightIn([slot]))} · ${cells.filter(Boolean).length}/${cells.length}`, 'gear-meta'));
    card.append(toggle);
  } else {
    const label = el('div', '', 'gear-text');
    label.append(...text);
    card.append(label);
  }
  if (id) {
    const remove = button('', () => { actions.transfer(source!, { kind: 'pockets' }); }, `unequip-${slot}`);
    remove.className = 'icon-button';
    remove.title = 'Unequip';
    remove.setAttribute('aria-label', `Unequip · ${ITEMS[id].name}`);
    remove.append(icon('close'));
    card.append(remove);
  }
  return card;
}

function collapseToggle(ctx: PanelRenderContext, slot: ContainerId, text: HTMLElement[]) {
  const open = !ctx.state.collapsed.has(slot);
  const toggle = button('', () => ctx.toggleCollapse(slot), `toggle-${slot}`);
  toggle.className = 'gear-text';
  toggle.setAttribute('aria-expanded', String(open));
  toggle.append(...text, icon('chevron', 'chevron'));
  return toggle;
}

function grid(ctx: PanelRenderContext, container: ContainerId) {
  const grid = el('div', '', 'cells');
  grid.append(...ctx.inventory.cells(container).map((_, index) => ctx.slots.cell(container, index)));
  return grid;
}

function renderSafe(ctx: PanelRenderContext) {
  const cells = ctx.inventory.cells('safe');
  const section = el('section', '', 'body-section safe');
  section.setAttribute('aria-label', 'Safe container');
  ctx.slots.mark(section, { targets: [{ kind: 'container', container: 'safe' }] });
  const card = el('div', '', 'gear-card');
  const emblem = el('span', '', 'emblem');
  emblem.append(icon('safe'));
  const toggle = collapseToggle(ctx, 'safe', [el('small', 'Safe on death'), el('strong', 'Safe container')]);
  toggle.append(el('span', `${kg(ctx.inventory.weightIn(['safe']))} · ${cells.filter(Boolean).length}/${cells.length}`, 'gear-meta'));
  card.append(emblem, toggle);
  section.append(card);
  if (!ctx.state.collapsed.has('safe')) section.append(grid(ctx, 'safe'));
  return section;
}
