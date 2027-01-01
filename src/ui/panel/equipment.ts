import { FISTS } from '../../combat';
import { button, el, formatNumber, get, image, replaceContents } from '../../dom';
import { HOTBAR_SIZE } from '../../inventory';
import { ITEMS, WEAPON_SLOTS, type WeaponSlot } from '../../items';
import type { ItemTarget } from '../../transfer';
import { effectiveRange, WEAPON_MOD_INFO } from '../../weaponMods';
import { icon } from '../icons/ui-glyphs';
import type { PanelRenderContext } from './context';
import { heading, weaponDamage } from './format';
import { WEAPON_ICONS } from './types';

export function renderEquipment(ctx: PanelRenderContext) {
  const weapons = el('div', '', 'weapon-slots');
  for (const slot of Object.keys(WEAPON_SLOTS) as WeaponSlot[]) {
    const holder = el('div', '', 'weapon-slot');
    const stack = ctx.inventory.stackAt({ container: slot, index: 0 });
    holder.append(el('small', WEAPON_SLOTS[slot]), ctx.slots.cell(slot, 0, {
      placeholder: WEAPON_ICONS[slot],
      click: stack ? () => {
        if (ctx.inventory.equipped !== stack.id) {
          ctx.slots.transferIfValid({ kind: 'cell', ref: { container: slot, index: 0 }, ...stack }, { kind: 'hands' });
        }
      } : undefined,
    }));
    weapons.append(holder);
  }
  const shortcuts = el('div', '', 'shortcuts');
  for (let index = 0; index < HOTBAR_SIZE; index++) shortcuts.append(shortcutTile(ctx, index));
  replaceContents(get('equipment-panel'), [
    heading('In hands'), handsCard(ctx), heading('Weapons', 'Click to equip'), weapons,
    heading('Shortcuts', '1–6 over an item assigns it'), shortcuts,
  ]);
}

function shortcutTile(ctx: PanelRenderContext, index: number) {
  const id = ctx.inventory.slot(index);
  const options = {
    key: `shortcut-${index}`, corner: String(index + 1), targets: [{ kind: 'hotbar', index }] satisfies ItemTarget[],
    menu: () => ctx.slots.shortcutMenu(index),
    click: () => {
      const tile = get('equipment-panel').querySelector<HTMLElement>(`[data-action="shortcut-${index}"]`)!;
      const box = tile.getBoundingClientRect();
      ctx.openMenu(ctx.slots.shortcutMenu(index), tile, box.left, box.bottom + 4, tile.matches(':focus-visible'));
    },
  };
  if (!id) return ctx.slots.tile({ ...options, label: `Shortcut ${index + 1}, empty` });
  const quantity = ITEMS[id].weapon ? 1 : ctx.inventory.countItem(id);
  const tile = ctx.slots.itemTile({ kind: 'hotbar', index, id, quantity }, options);
  tile.classList.toggle('active', id === ctx.inventory.equipped);
  return tile;
}

function handsCard(ctx: PanelRenderContext) {
  const { inventory, actions } = ctx;
  const id = inventory.equipped;
  const ref = inventory.handsRef();
  const weapon = (id && ITEMS[id].weapon) || FISTS;
  const mods = inventory.installedMods(id);
  const card = el('section', '', 'hands-card');
  const targets: ItemTarget[] = [{ kind: 'hands' }];
  ctx.slots.mark(card, { targets });
  card.append(id && ref
    ? ctx.slots.itemTile({ kind: 'cell', ref, id, quantity: 1 }, { key: 'hands', targets, className: 'hands' })
    : ctx.slots.tile({ key: 'hands', label: 'Fists', targets, placeholder: 'fist', className: 'hands' }));
  const info = el('div', '', 'hands-info');
  info.append(el('strong', id ? ITEMS[id].name : 'Fists'),
    el('small', weapon.kind === 'ranged' ? 'Firearm' : 'Melee'));
  const stats = el('dl');
  const stat = (name: string, value: string) => {
    const row = el('div');
    row.append(el('dt', name), el('dd', value));
    stats.append(row);
  };
  stat('Damage', weaponDamage(weapon));
  stat('Range', `${formatNumber(effectiveRange(weapon, mods))} m`);
  if (weapon.kind === 'ranged') stat('Ammo', String(inventory.ammo));
  else stat('Arc', `${weapon.arcDeg}°`);
  info.append(stats);
  if (mods.length) {
    const list = el('div', '', 'weapon-mods');
    list.setAttribute('aria-label', 'Installed mods');
    for (const mod of mods) {
      const chip = el('span', '', 'weapon-mod');
      chip.title = WEAPON_MOD_INFO[mod].effect;
      chip.append(image(ctx.icon(mod)), el('span', WEAPON_MOD_INFO[mod].name));
      list.append(chip);
    }
    info.append(list);
  }
  card.append(info);
  if (id) {
    const controls = el('div', '', 'hands-actions');
    if (weapon.kind === 'ranged') {
      const boxes = inventory.countItem('ammo_box');
      const reload = button('', actions.reload, 'reload', !boxes);
      reload.append(icon('reload'), el('span', boxes ? 'Reload' : 'No boxes'), el('kbd', 'R'));
      reload.setAttribute('aria-label', boxes ? 'Reload · R' : 'Reload · no ammo boxes');
      reload.title = boxes ? 'Reload · R' : 'No ammo boxes';
      controls.append(reload);
    }
    const stow = button('', actions.stow, 'stow');
    stow.append(icon('holster'), el('span', 'Stow'));
    stow.setAttribute('aria-label', 'Stow weapon');
    stow.title = 'Stow weapon';
    controls.append(stow);
    card.append(controls);
  }
  return card;
}
