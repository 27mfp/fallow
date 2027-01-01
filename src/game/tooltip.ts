import { ITEMS } from '../items';
import { screenRay } from '../scene';
import type { Hud } from '../ui/hud';
import type { World } from '../world';
import type { Vec2 } from './types';

/** Tooltip for the ground item under the cursor, or nothing if out of reach. */
export function hoverPickupAt(world: World | null, pos: Vec2, hud: Hud, canvas: HTMLCanvasElement, x: number, y: number) {
  if (!world || hud.isOpen) {
    hud.hideWorldTip();
    canvas.style.cursor = '';
    return;
  }
  const hit = screenRay(x, y);
  const candidate = hit ? world.pickups.pickAt(hit.x, hit.z) : null;
  const entry = candidate && world.pickups.reachable(pos, candidate) ? candidate : null;
  if (!entry) {
    hud.hideWorldTip();
    canvas.style.cursor = '';
    return;
  }
  canvas.style.cursor = 'pointer';
  if (entry.bag || !entry.stacks.length) {
    const ammo = entry.ammo ? ` · ${entry.ammo} ammo` : '';
    hud.showWorldTip(`bag:${entry.id}`, 'Loot bag', `${entry.stacks.length} stacks${ammo}`,
      'Pick up the bag to collect the contents.', x, y);
    return;
  }
  const first = entry.stacks[0];
  const item = ITEMS[first.id];
  const meta = [`×${first.quantity}`, `${item.weight.toFixed(2)} kg`];
  if (item.weapon) {
    const weapon = item.weapon;
    meta.push(`Damage ${weapon.damage} · Range ${weapon.range} m`);
    if (weapon.kind === 'ranged') {
      meta.push(`${weapon.ammoCost} ammo`);
      if (weapon.pellets && weapon.pellets > 1) meta.push(`${weapon.pellets} pellets`);
    }
  }
  if (item.containerSlots) meta.push(`${item.containerSlots} slots`);
  if (item.damageReduction) meta.push(`-${Math.round(item.damageReduction * 100)}% damage`);
  if (item.carryBonus) meta.push(`+${item.carryBonus} kg`);
  if (item.speedBonus) meta.push(`+${Math.round(item.speedBonus * 100)}% speed`);
  if (item.consume) {
    const effect = item.consume;
    const parts: string[] = [];
    if (effect.hp) parts.push(`+${effect.hp} health`);
    if (effect.hunger) parts.push(`+${effect.hunger} hunger`);
    if (effect.thirst) parts.push(`+${effect.thirst} thirst`);
    if (effect.energy) parts.push(`+${effect.energy} energy`);
    if (parts.length) meta.push(parts.join(' · '));
  }
  hud.showWorldTip(`${entry.id}:${first.id}:${first.quantity}`, item.name, meta.join(' · '), item.description, x, y);
}
