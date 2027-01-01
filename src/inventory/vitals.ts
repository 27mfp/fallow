import { AMMO_PER_BOX, ITEMS, type ItemId } from '../items';
import { clamp } from './rules';
import type { Vitals } from './types';

export function changeVital(vitals: Vitals, key: keyof Vitals, delta: number) {
  vitals[key] = clamp(vitals[key] + delta);
}

/** Consumes an already validated item, applying the effect to vitals or opening the ammo box. */
export function useInventoryItem(
  id: ItemId, vitals: Vitals, remove: () => void, addAmmo: (amount: number) => void,
): string {
  if (id === 'ammo_box') {
    remove();
    addAmmo(AMMO_PER_BOX);
    return `Ammo box opened · +${AMMO_PER_BOX} ammo.`;
  }
  const effects = ITEMS[id].consume;
  if (!effects) return 'This item is not consumable.';
  const keys = Object.keys(effects) as (keyof typeof effects)[];
  if (keys.every(key => vitals[key] >= 100)) return 'The affected vitals are already full.';
  remove();
  for (const key of keys) changeVital(vitals, key, effects[key] ?? 0);
  return `You used ${ITEMS[id].name.toLowerCase()}.`;
}

export function tickVitals(vitals: Vitals, dt: number, sprinting: boolean, recovering: boolean) {
  changeVital(vitals, 'hunger', -0.035 * dt);
  changeVital(vitals, 'thirst', -(sprinting ? 0.18 : 0.065) * dt);
  changeVital(vitals, 'energy', -(sprinting ? 0.1 : 0.023) * dt);
  if (sprinting) changeVital(vitals, 'stamina', -19 * dt);
  else if (recovering) changeVital(vitals, 'stamina', (vitals.energy < 20 ? 7 : 16) * dt);
  if (vitals.hunger === 0 || vitals.thirst === 0) changeVital(vitals, 'hp', -1.5 * dt);
}
