import { ITEMS, isItemId, type BodySlot } from '../items';
import type { ItemQuantity } from '../recipes';
import { copyContainers, defaultOrder, emptyCells, insert, weightLimit, weightOf } from './rules';
import { BODY, CONTAINERS, type Clothing, type ContainerId, type Containers, type SlotRef, type Stack } from './types';

export interface ClothingChangeOptions {
  from?: SlotRef;
  item?: import('../items').ItemId;
  into?: ContainerId;
  discard?: boolean;
}

export interface ClothingPlan {
  containers: Containers;
  clothing: Clothing;
  overflow: Stack[];
}

/** Works out the clothing swap and what overflows, without changing the inventory. */
export function planClothingChange(
  currentContainers: Containers,
  currentClothing: Clothing,
  slot: BodySlot,
  { from, item, into, discard }: ClothingChangeOptions,
): ClothingPlan | false {
  const replacement = from ? currentContainers[from.container][from.index]?.id : item;
  if ((from || item) && (!replacement || ITEMS[replacement].equipSlot !== slot)) return false;
  const previous = currentClothing[slot];
  if (!previous && !replacement) return false;

  const clothing = { ...currentClothing };
  const containers = copyContainers(currentContainers);
  if (from) containers[from.container][from.index] = null;
  let displaced = containers[slot].filter((stack): stack is Stack => !!stack);
  if (replacement) clothing[slot] = replacement;
  else delete clothing[slot];
  containers[slot] = emptyCells(replacement ? ITEMS[replacement].containerSlots ?? 0 : 0);

  const overflow: Stack[] = [];
  if (previous) {
    const garment: Stack = { id: previous, quantity: 1 };
    if (discard) {
      overflow.push(garment, ...displaced);
      displaced = [];
    } else if (into) {
      if (insert(containers, garment, [into])) return false;
    } else displaced.push(garment);
  }
  const limit = weightLimit(clothing);
  let weight = weightOf(containers, clothing);
  for (const stack of displaced) {
    const fits = Math.max(0, Math.floor((limit - weight + 1e-8) / ITEMS[stack.id].weight));
    const quantity = Math.min(stack.quantity, fits);
    const inserted = quantity - insert(containers, { ...stack, quantity }, [slot, ...defaultOrder(stack.id)]);
    weight += inserted * ITEMS[stack.id].weight;
    if (inserted < stack.quantity) overflow.push({ ...stack, quantity: stack.quantity - inserted });
  }
  // A piece picked up from the ground does not force you to drop the load you already carry.
  if (item && weight > limit + 1e-8) return false;
  // When removing the backpack, the load remaining in other pockets also counts.
  for (const container of [...BODY].reverse()) {
    const cells = containers[container];
    for (let index = cells.length - 1; weight > limit + 1e-8 && index >= 0; index--) {
      const stack = cells[index];
      if (!stack) continue;
      overflow.push(stack);
      weight -= ITEMS[stack.id].weight * stack.quantity;
      cells[index] = null;
    }
  }
  if (weight > limit + 1e-8) return false;
  return { containers, clothing, overflow };
}

export interface ExchangePlan {
  containers: Containers;
  clothing: Clothing;
}

/** Consumes ingredients and delivers the result atomically. */
export function planExchange(
  currentContainers: Containers,
  currentClothing: Clothing,
  ingredients: readonly ItemQuantity[],
  output: ItemQuantity | null,
): ExchangePlan | false {
  const containers = copyContainers(currentContainers);
  const clothing = { ...currentClothing };
  for (const { itemId, qty } of ingredients) {
    if (!isItemId(itemId)) return false;
    let remaining = qty;
    for (const slot of CONTAINERS) {
      const cells = containers[slot];
      for (let index = 0; remaining && index < cells.length; index++) {
        const stack = cells[index];
        if (stack?.id !== itemId) continue;
        const amount = Math.min(stack.quantity, remaining);
        remaining -= amount;
        stack.quantity -= amount;
        if (!stack.quantity) cells[index] = null;
      }
    }
    if (!remaining) continue;
    const slot = ITEMS[itemId].equipSlot;
    if (remaining !== 1 || !slot || clothing[slot] !== itemId) return false;
    delete clothing[slot];
  }
  const displaced = BODY.flatMap(slot => {
    if (clothing[slot] || !containers[slot].length) return [];
    const cells = containers[slot];
    containers[slot] = [];
    return cells.filter((stack): stack is Stack => !!stack);
  });
  if (displaced.some(stack => insert(containers, stack))) return false;
  if (output && (!isItemId(output.itemId) || insert(containers, { id: output.itemId, quantity: output.qty }))) return false;
  if (weightOf(containers, clothing) > weightLimit(clothing) + 1e-8) return false;
  return { containers, clothing };
}
