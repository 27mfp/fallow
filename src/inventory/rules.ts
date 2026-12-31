import { BODY_SLOTS, ITEMS, WEAPON_SLOTS, isItemId, type BodySlot, type ItemId, type WeaponSlot } from '../items';
import {
  BODY, CONTAINERS, FULL_VITALS, HOTBAR_SIZE, LEGACY_CLOTHING, STORAGE, WEAPONS,
  type Cells, type Clothing, type ContainerId, type Containers, type InventoryState, type Stack,
} from './types';

export function readStacks(value: unknown): Stack[] {
  return Array.isArray(value) ? value.filter((stack: Partial<Stack> | null): stack is Stack =>
    !!stack && isItemId(stack.id) && Number.isSafeInteger(stack.quantity) &&
    typeof stack.quantity === 'number' && stack.quantity > 0 && stack.quantity <= ITEMS[stack.id].maxStack) : [];
}

export function emptyCells(length: number): Cells {
  return Array<null>(length).fill(null);
}

export function containersFor(clothing: Clothing): Containers {
  const containers = { safe: emptyCells(2) } as Containers;
  for (const slot of WEAPONS) containers[slot] = emptyCells(1);
  for (const slot of BODY) {
    const id = clothing[slot];
    containers[slot] = emptyCells(id ? ITEMS[id].containerSlots ?? 0 : 0);
  }
  return containers;
}

export function copyContainers(containers: Containers): Containers {
  return Object.fromEntries(CONTAINERS.map(slot => [
    slot, containers[slot].map(stack => stack && { ...stack }),
  ])) as Containers;
}

function isWeaponSlot(container: ContainerId): container is WeaponSlot {
  return Object.hasOwn(WEAPON_SLOTS, container);
}

/** O coldre só recebe armas curtas. Os ombros recebem qualquer arma. */
export function accepts(container: ContainerId, id: ItemId) {
  if (!isWeaponSlot(container)) return true;
  return container === 'holster' ? !!ITEMS[id].sidearm : !!ITEMS[id].weapon;
}

export function isQuickItem(id: ItemId) { return !!(ITEMS[id].weapon || ITEMS[id].consume); }

/** As armas ocupam primeiro o seu slot e só depois os bolsos. */
export function defaultOrder(id: ItemId): ContainerId[] {
  if (!ITEMS[id].weapon) return STORAGE;
  return ITEMS[id].sidearm ? ['holster', ...STORAGE, 'primary1', 'primary2'] : ['primary1', 'primary2', ...STORAGE];
}

/** Soma um efeito numérico das peças vestidas. */
export function clothingBonus(clothing: Clothing, effect: 'damageReduction' | 'carryBonus' | 'speedBonus') {
  return Object.values(clothing).reduce((total, id) => total + (ITEMS[id][effect] ?? 0), 0);
}

export function weightLimit(clothing: Clothing) {
  return (clothing.backpack ? 35 : 25) + clothingBonus(clothing, 'carryBonus');
}

export function insert(containers: Containers, { id, quantity }: Stack, order = defaultOrder(id)) {
  const max = ITEMS[id].maxStack;
  order = order.filter(slot => accepts(slot, id));
  for (const slot of order) {
    for (const stack of containers[slot]) {
      if (!quantity) return 0;
      if (stack?.id !== id) continue;
      const amount = Math.min(quantity, max - stack.quantity);
      stack.quantity += amount;
      quantity -= amount;
    }
  }
  for (const slot of order) {
    for (let i = 0; quantity && i < containers[slot].length; i++) {
      if (containers[slot][i]) continue;
      const amount = Math.min(quantity, max);
      containers[slot][i] = { id, quantity: amount };
      quantity -= amount;
    }
  }
  return quantity;
}

export function stackList(containers: Containers) {
  return CONTAINERS.flatMap(slot => containers[slot].filter((stack): stack is Stack => !!stack));
}

export function weightOf(containers: Containers, clothing: Clothing) {
  return stackList(containers).reduce((weight, { id, quantity }) => weight + ITEMS[id].weight * quantity, 0)
    + Object.values(clothing).reduce((weight, id) => weight + ITEMS[id].weight, 0);
}

/** Novo jogo: roupa interior, faca nas mãos e provisões no contentor seguro. */
export function createInitialInventory(): Partial<InventoryState> {
  return {
    clothing: {},
    containers: {
      ...containersFor({}),
      holster: [{ id: 'knife', quantity: 1 }],
      safe: [{ id: 'bandage', quantity: 1 }, { id: 'water_bottle', quantity: 1 }],
    },
    hotbar: ['knife', 'bandage', 'water_bottle'],
    equipped: 'knife',
  };
}

export function isBodySlot(slot: ContainerId): slot is BodySlot { return Object.hasOwn(BODY_SLOTS, slot); }
export function clamp(value: number) { return Math.min(100, Math.max(0, value)); }
