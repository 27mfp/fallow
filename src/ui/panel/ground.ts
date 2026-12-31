import type { Container } from '../../containers';
import { button, el, get, image, replaceContents, setText } from '../../dom';
import { ITEMS } from '../../items';
import { pickupLabel, type Pickup } from '../../pickups';
import { STATION_ACTIONS } from '../../stations';
import { icon } from '../icons/ui-glyphs';
import type { PanelRenderContext } from './context';

export function renderGround(ctx: PanelRenderContext) {
  const { ground, storage, nearby } = ctx.state;
  const loose = ground.filter(({ entry }) => !entry.bag);
  const bags = ground.filter(({ entry }) => entry.bag);
  const [first, ...others] = storage.map(entry => containerCard(ctx, entry));
  const content: HTMLElement[] = [];
  if (first) content.push(first);
  if (nearby.length) {
    const row = el('div', '', 'station-row');
    for (const kind of new Set(nearby.map(point => point.kind))) {
      const control = button('', () => ctx.actions.station(kind), `station-${kind}`);
      control.append(image(ctx.icon(kind)), el('span', STATION_ACTIONS[kind]));
      row.append(control);
    }
    content.push(row);
  }
  if (loose.length) {
    const grid = el('div', '', 'cells');
    grid.append(...loose.map(({ entry, reachable }) => groundTile(ctx, entry, 0, reachable)));
    content.push(grid);
  }
  for (const { entry, reachable } of bags) {
    const bag = el('section', '', 'ground-bag');
    const header = el('header');
    const title = el('div', '', 'gear-text');
    title.append(el('strong', pickupLabel(entry)));
    if (entry.ammo) title.append(el('span', `${entry.ammo} balas`, 'gear-meta'));
    header.append(image(ctx.icon('loot_bag')), title,
      button(reachable ? 'Apanhar tudo' : 'Sem acesso', () => ctx.actions.pickup(entry), `take-${entry.id}`, !reachable));
    const grid = el('div', '', 'cells');
    grid.append(...entry.stacks.map((_, index) => groundTile(ctx, entry, index, reachable)));
    bag.append(header, grid);
    content.push(bag);
  }
  content.push(...others);
  const count = loose.length + bags.reduce((total, { entry }) => total + entry.stacks.length, 0)
    + storage.reduce((total, { searched, items }) => total + (searched ? items.length : 0), 0);
  setText(get('ground-count'), count === 1 ? '1 item' : `${count} itens`);
  if (!ground.length && !storage.length) content.push(el('p', 'Nada no chão. Arrasta para aqui o que quiseres largar.', 'empty-copy'));
  replaceContents(get('nearby-list'), content);
}

/** Cabeçalho com o nome do móvel. Clicar mostra ou esconde o conteúdo. */
function containerCard(ctx: PanelRenderContext, entry: Container) {
  const { id, label, items, searched, slots } = entry;
  const open = id === ctx.state.opened;
  const card = el('section', '', open ? 'ground-bag container open' : 'ground-bag container');
  card.setAttribute('aria-label', label);
  ctx.slots.mark(card, { targets: [{ kind: 'storage', container: id }] });
  const header = el('header');
  const toggle = button('', () => {
    ctx.state.opened = open ? null : id;
    if (open) ctx.renderGround();
    else ctx.search(id);
  }, `container-${id}`);
  toggle.className = 'gear-text';
  toggle.setAttribute('aria-expanded', String(open));
  const status = !searched ? 'Por revistar' : items.length ? `${items.length}/${slots} slots` : 'Vazio';
  toggle.append(el('small', status), el('strong', label), icon('chevron', 'chevron'));
  header.append(image(ctx.icon(entry.kind)), toggle);
  if (open && items.length) header.append(button('Apanhar tudo', () => ctx.actions.takeAll(id), `take-${id}`));
  card.append(header);
  if (open) {
    const grid = el('div', '', 'cells');
    for (let index = 0; index < slots; index++) {
      const stack = items[index];
      const key = `storage-${id}-${index}`;
      grid.append(stack ? ctx.slots.itemTile({ kind: 'storage', container: id, index, ...stack }, { key })
        : ctx.slots.tile({ key, label: 'Vazio' }));
    }
    card.append(grid);
  }
  return card;
}

function groundTile(ctx: PanelRenderContext, entry: Pickup, index: number, reachable: boolean) {
  const source = { kind: 'ground' as const, entry: entry.id, index, ...entry.stacks[index] };
  const key = `ground-${entry.id}-${index}`;
  if (reachable) return ctx.slots.itemTile(source, { key });
  const tile = ctx.slots.tile({
    key, label: ITEMS[source.id].name, image: ctx.slots.itemIcon(source.id), quantity: source.quantity, className: 'unreachable',
    tip: { ...ctx.slots.itemTip(source), hint: 'Sem acesso a partir daqui' },
  });
  tile.append(icon('lock', 'badge'));
  return tile;
}
