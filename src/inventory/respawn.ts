import { isBodySlot } from './rules';
import { BODY, WEAPONS, type Clothing, type Containers, type Stack } from './types';

/** Tudo o que fica no saco de saque quando o sobrevivente morre: roupa, bolsos e armas. */
export function carriedOnDeath(containers: Containers, clothing: Clothing): Stack[] {
  return [...BODY, ...WEAPONS].flatMap(slot => {
    const garment = isBodySlot(slot) ? clothing[slot] : undefined;
    return [
      ...containers[slot].filter((stack): stack is Stack => !!stack),
      ...(garment ? [{ id: garment, quantity: 1 }] : []),
    ];
  });
}
