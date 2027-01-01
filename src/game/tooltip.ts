import { ITEMS } from '../items';
import { screenRay } from '../scene';
import type { Hud } from '../ui/hud';
import type { World } from '../world';
import type { Vec2 } from './types';

/** Dica do item no chão sob o cursor, ou nada se estiver fora de alcance. */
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
    const ammo = entry.ammo ? ` · ${entry.ammo} balas` : '';
    hud.showWorldTip(`bag:${entry.id}`, 'Saco de saque', `${entry.stacks.length} pilhas${ammo}`,
      'Apanha o saco para recolher o conteúdo.', x, y);
    return;
  }
  const first = entry.stacks[0];
  const item = ITEMS[first.id];
  const meta = [`×${first.quantity}`, `${item.weight.toFixed(2)} kg`];
  if (item.weapon) {
    const weapon = item.weapon;
    meta.push(`Dano ${weapon.damage} · Alcance ${weapon.range} m`);
    if (weapon.kind === 'ranged') {
      meta.push(`${weapon.ammoCost} bala(s)`);
      if (weapon.pellets && weapon.pellets > 1) meta.push(`${weapon.pellets} chumbos`);
    }
  }
  if (item.containerSlots) meta.push(`${item.containerSlots} slots`);
  if (item.damageReduction) meta.push(`-${Math.round(item.damageReduction * 100)}% dano`);
  if (item.carryBonus) meta.push(`+${item.carryBonus} kg`);
  if (item.speedBonus) meta.push(`+${Math.round(item.speedBonus * 100)}% velocidade`);
  if (item.consume) {
    const effect = item.consume;
    const parts: string[] = [];
    if (effect.hp) parts.push(`+${effect.hp} vida`);
    if (effect.hunger) parts.push(`+${effect.hunger} fome`);
    if (effect.thirst) parts.push(`+${effect.thirst} sede`);
    if (effect.energy) parts.push(`+${effect.energy} energia`);
    if (parts.length) meta.push(parts.join(' · '));
  }
  hud.showWorldTip(`${entry.id}:${first.id}:${first.quantity}`, item.name, meta.join(' · '), item.description, x, y);
}
