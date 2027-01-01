import { isBodySlot } from './rules';
import { BODY, WEAPONS, type Clothing, type Containers, type Stack } from './types';

/** Everything left in the loot bag when the survivor dies: clothing, pockets and weapons. */
export function carriedOnDeath(containers: Containers, clothing: Clothing): Stack[] {
  return [...BODY, ...WEAPONS].flatMap(slot => {
    const garment = isBodySlot(slot) ? clothing[slot] : undefined;
    return [
      ...containers[slot].filter((stack): stack is Stack => !!stack),
      ...(garment ? [{ id: garment, quantity: 1 }] : []),
    ];
  });
}
