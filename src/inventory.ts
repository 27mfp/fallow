import { AMMO_PER_BOX, BODY_SLOTS, ITEMS, isItemId, type BodySlot, type ItemId } from './items';
import type { ItemQuantity } from './recipes';

export interface Stack { id: ItemId; quantity: number }
export interface Vitals { hp: number; stamina: number; hunger: number; thirst: number; energy: number }
type ContainerId = BodySlot | 'safe';
export interface SlotRef { container: ContainerId; index: number }
type Cells = (Stack | null)[];
type Containers = Record<ContainerId, Cells>;
type Clothing = Partial<Record<BodySlot, ItemId>>;

const BODY = Object.keys(BODY_SLOTS) as BodySlot[];
const CONTAINERS: ContainerId[] = [...BODY, 'safe'];
const STARTER_CLOTHING: Clothing = { torso: 'tshirt', legs: 'jeans' };
const FULL_VITALS: Vitals = { hp: 100, stamina: 100, hunger: 100, thirst: 100, energy: 100 };
const SAVE_KEY = 'zona_morta_save_v1';

interface InventoryState {
  stacks: Stack[];
  containers: Containers;
  clothing: Clothing;
  hotbar: (ItemId | null)[];
  equipped: ItemId | null;
  vitals: Vitals;
  ammo: number;
}

export function readStacks(value: unknown): Stack[] {
  return Array.isArray(value) ? value.filter((stack: Partial<Stack> | null): stack is Stack =>
    !!stack && isItemId(stack.id) && Number.isSafeInteger(stack.quantity) &&
    typeof stack.quantity === 'number' && stack.quantity > 0 && stack.quantity <= ITEMS[stack.id].maxStack) : [];
}

function emptyCells(length: number): Cells {
  return Array<null>(length).fill(null);
}

function containersFor(clothing: Clothing): Containers {
  const containers = { safe: emptyCells(2) } as Containers;
  for (const slot of BODY) {
    const id = clothing[slot];
    containers[slot] = emptyCells(id ? ITEMS[id].containerSlots ?? 0 : 0);
  }
  return containers;
}

function copyContainers(containers: Containers): Containers {
  return Object.fromEntries(CONTAINERS.map(slot => [
    slot, containers[slot].map(stack => stack && { ...stack }),
  ])) as Containers;
}

function insert(containers: Containers, { id, quantity }: Stack, order = CONTAINERS) {
  const max = ITEMS[id].maxStack;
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

function stackList(containers: Containers) {
  return CONTAINERS.flatMap(slot => containers[slot].filter((stack): stack is Stack => !!stack));
}

function weightOf(containers: Containers, clothing: Clothing) {
  return stackList(containers).reduce((weight, { id, quantity }) => weight + ITEMS[id].weight * quantity, 0)
    + Object.values(clothing).reduce((weight, id) => weight + ITEMS[id].weight, 0);
}

export class Inventory {
  private clothing: Clothing = { ...STARTER_CLOTHING };
  private containers = containersFor(this.clothing);
  private hotbar: (ItemId | null)[] = Array(5).fill(null);
  readonly migratedOverflow: Stack[] = [];
  equipped: ItemId | null = null;
  vitals = { ...FULL_VITALS };
  ammo = 0;
  revision = 0;

  constructor(saved?: Partial<InventoryState>) {
    if (!saved) {
      this.addItem('knife');
      this.equipWeapon('knife');
      return;
    }
    if (saved.clothing && saved.containers) {
      this.clothing = {};
      for (const slot of BODY) {
        const id = saved.clothing[slot];
        if (isItemId(id) && ITEMS[id].equipSlot === slot) this.clothing[slot] = id;
      }
      this.containers = containersFor(this.clothing);
      for (const slot of CONTAINERS) {
        const entries = saved.containers[slot];
        if (!Array.isArray(entries)) continue;
        entries.forEach((value, index) => {
          const [stack] = readStacks([value]);
          if (stack && index < this.containers[slot].length) this.containers[slot][index] = { ...stack };
        });
      }
    } else {
      const stacks = readStacks(saved.stacks);
      const backpack = stacks.find(stack => stack.id === 'backpack');
      if (backpack) this.clothing.backpack = backpack.id;
      this.containers = containersFor(this.clothing);
      for (const stack of stacks) {
        if (stack === backpack) continue;
        if (!this.addItems([stack])) this.migratedOverflow.push({ ...stack });
      }
    }
    this.hotbar = this.hotbar.map((_, slot) => {
      const id = saved.hotbar?.[slot];
      return isItemId(id) && this.countStored(id) && (ITEMS[id].weapon || ITEMS[id].consume) ? id : null;
    });
    if (isItemId(saved.equipped)) this.equipWeapon(saved.equipped);
    for (const key of Object.keys(FULL_VITALS) as (keyof Vitals)[]) {
      const value = saved.vitals?.[key];
      if (typeof value === 'number' && Number.isFinite(value)) this.vitals[key] = clamp(value);
    }
    if (Number.isSafeInteger(saved.ammo) && saved.ammo! >= 0) this.ammo = saved.ammo!;
  }

  snapshot(): InventoryState {
    const containers = copyContainers(this.containers);
    return {
      stacks: stackList(containers), containers, clothing: { ...this.clothing }, hotbar: [...this.hotbar],
      equipped: this.equipped, vitals: { ...this.vitals }, ammo: this.ammo,
    };
  }

  slot(index: number) { return this.hotbar[index] ?? null; }
  get maxWeight() { return this.clothing.backpack ? 35 : 25; }
  get armor() { return this.clothing.vest === 'armor_vest' ? ITEMS.armor_vest.damageReduction! : 0; }
  get slotCount() { return CONTAINERS.reduce((total, slot) => total + this.containers[slot].length, 0); }
  get occupiedSlots() { return stackList(this.containers).length; }
  equippedClothing(slot: BodySlot) { return this.clothing[slot]; }
  cells(slot: ContainerId): readonly (Readonly<Stack> | null)[] { return this.containers[slot]; }
  stackAt(ref: SlotRef): Readonly<Stack> | null { return this.containers[ref.container][ref.index] ?? null; }
  getTotalWeight() { return weightOf(this.containers, this.clothing); }

  private countStored(id: ItemId) {
    return stackList(this.containers).reduce((count, stack) => count + (stack.id === id ? stack.quantity : 0), 0);
  }

  countItem(id: ItemId) {
    return this.countStored(id) + (Object.values(this.clothing).includes(id) ? 1 : 0);
  }

  addItem(id: ItemId, quantity = 1) {
    return this.addItems([{ id, quantity }]);
  }

  addItems(items: readonly Stack[]) {
    if (items.some(({ quantity }) => !Number.isSafeInteger(quantity) || quantity <= 0)) return false;
    const containers = copyContainers(this.containers);
    if (items.some(stack => insert(containers, stack))) return false;
    if (weightOf(containers, this.clothing) > this.maxWeight + 1e-8) return false;
    this.commit(containers);
    return true;
  }

  firstSlot(id: ItemId): SlotRef | null {
    for (const container of CONTAINERS) {
      const index = this.containers[container].findIndex(stack => stack?.id === id);
      if (index >= 0) return { container, index };
    }
    return null;
  }

  takeOne({ container, index }: SlotRef) {
    const stack = this.containers[container][index];
    if (!stack) return false;
    if (--stack.quantity === 0) this.containers[container][index] = null;
    this.commit(this.containers);
    return true;
  }

  moveSafe(ref: SlotRef) {
    const containers = copyContainers(this.containers);
    const stack = containers[ref.container][ref.index];
    if (!stack) return false;
    containers[ref.container][ref.index] = null;
    if (insert(containers, stack, ref.container === 'safe' ? BODY : ['safe'])) return false;
    this.commit(containers);
    return true;
  }

  changeClothing(slot: BodySlot, ref?: SlotRef, drop?: (stacks: Stack[]) => boolean) {
    const replacement = ref && this.stackAt(ref);
    if (ref && (!replacement || ITEMS[replacement.id].equipSlot !== slot)) return false;
    const previous = this.clothing[slot];
    if (!previous && !replacement) return false;

    const clothing = { ...this.clothing };
    const containers = copyContainers(this.containers);
    if (ref) containers[ref.container][ref.index] = null;
    const displaced = containers[slot].filter((stack): stack is Stack => !!stack);
    if (replacement) clothing[slot] = replacement.id;
    else delete clothing[slot];
    if (previous) displaced.push({ id: previous, quantity: 1 });
    containers[slot] = emptyCells(replacement ? ITEMS[replacement.id].containerSlots! : 0);

    const overflow: Stack[] = [];
    const limit = clothing.backpack ? 35 : 25;
    let weight = weightOf(containers, clothing);
    for (const stack of displaced) {
      const fits = Math.max(0, Math.floor((limit - weight + 1e-8) / ITEMS[stack.id].weight));
      const quantity = Math.min(stack.quantity, fits);
      const inserted = quantity - insert(containers, { ...stack, quantity });
      weight += inserted * ITEMS[stack.id].weight;
      if (inserted < stack.quantity) overflow.push({ ...stack, quantity: stack.quantity - inserted });
    }
    // Ao retirar a mochila, a carga que permanece noutros bolsos também conta.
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
    if (weight > limit + 1e-8 || (overflow.length && !drop?.(overflow))) return false;
    this.clothing = clothing;
    this.commit(containers);
    return true;
  }

  exchange(ingredients: readonly ItemQuantity[], output: ItemQuantity | null) {
    const containers = copyContainers(this.containers);
    const clothing = { ...this.clothing };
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
    if (weightOf(containers, clothing) > (clothing.backpack ? 35 : 25) + 1e-8) return false;
    this.clothing = clothing;
    this.commit(containers);
    return true;
  }

  private commit(containers: Containers) {
    this.containers = containers;
    this.hotbar = this.hotbar.map(id => id && this.countStored(id) ? id : null);
    if (this.equipped && !this.countStored(this.equipped)) this.equipped = null;
    for (const { id } of stackList(containers)) {
      const free = this.hotbar.indexOf(null);
      if (free !== -1 && !this.hotbar.includes(id) && (ITEMS[id].weapon || ITEMS[id].consume)) this.hotbar[free] = id;
    }
    this.revision++;
  }

  equipWeapon(id: ItemId) {
    if (!ITEMS[id].weapon || !this.countStored(id)) return false;
    this.equipped = id;
    if (!this.hotbar.includes(id)) {
      const slot = this.hotbar.findIndex(item => item === null || ITEMS[item].weapon);
      this.hotbar[slot === -1 ? 4 : slot] = id;
    }
    this.revision++;
    return true;
  }

  useItem(id: ItemId, ref = this.firstSlot(id)): string {
    if (!ref || this.stackAt(ref)?.id !== id) return 'Item indisponível.';
    if (id === 'ammo_box') {
      this.takeOne(ref);
      this.ammo += AMMO_PER_BOX;
      return `Caixa aberta · +${AMMO_PER_BOX} balas.`;
    }
    const effects = ITEMS[id].consume;
    if (!effects) return 'Este item não é consumível.';
    const keys = Object.keys(effects) as (keyof typeof effects)[];
    if (keys.every(key => this.vitals[key] >= 100)) return 'Os vitais afetados já estão no máximo.';
    this.takeOne(ref);
    for (const key of keys) this.changeVital(key, effects[key] ?? 0);
    return `Usaste ${ITEMS[id].name.toLowerCase()}.`;
  }

  changeVital(key: keyof Vitals, delta: number) {
    this.vitals[key] = clamp(this.vitals[key] + delta);
  }

  tick(dt: number, sprinting: boolean, recovering: boolean) {
    this.changeVital('hunger', -0.035 * dt);
    this.changeVital('thirst', -(sprinting ? 0.18 : 0.065) * dt);
    this.changeVital('energy', -(sprinting ? 0.1 : 0.023) * dt);
    if (sprinting) this.changeVital('stamina', -19 * dt);
    else if (recovering) this.changeVital('stamina', (this.vitals.energy < 20 ? 7 : 16) * dt);
    if (this.vitals.hunger === 0 || this.vitals.thirst === 0) this.changeVital('hp', -1.5 * dt);
  }

  respawn() {
    const stacks = BODY.flatMap(slot => [
      ...this.containers[slot].filter((stack): stack is Stack => !!stack),
      ...(this.clothing[slot] ? [{ id: this.clothing[slot]!, quantity: 1 }] : []),
    ]);
    const ammo = this.ammo;
    const safe = this.containers.safe;
    this.clothing = { ...STARTER_CLOTHING };
    this.containers = containersFor(this.clothing);
    this.containers.safe = safe;
    this.hotbar.fill(null);
    this.equipped = null;
    this.ammo = 0;
    this.vitals = { ...FULL_VITALS };
    this.commit(this.containers);
    return { stacks, ammo };
  }
}

function clamp(value: number) { return Math.min(100, Math.max(0, value)); }

export interface SaveData {
  inventory: InventoryState;
  pickups: unknown[];
  skills: string;
  stations: unknown;
}

export function loadSave(): Partial<SaveData> {
  if (location.hash.startsWith('#debug')) return {};
  try {
    return JSON.parse(localStorage.getItem(SAVE_KEY) ?? '{}') ?? {};
  } catch {
    return {};
  }
}

export function saveGame(data: SaveData) {
  if (location.hash.startsWith('#debug')) return;
  try {
    localStorage.setItem(SAVE_KEY, JSON.stringify(data));
  } catch {
    // O jogo continua se o armazenamento estiver indisponível.
  }
}

export function resetSave() {
  if (location.hash.startsWith('#debug')) return;
  try {
    localStorage.removeItem(SAVE_KEY);
  } catch {
    // O armazenamento pode estar indisponível.
  }
}
