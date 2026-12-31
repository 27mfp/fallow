import { AMMO_PER_BOX, ITEMS, isItemId, type ItemId } from './items';

export interface Stack { id: ItemId; quantity: number }
export interface Vitals { hp: number; stamina: number; hunger: number; thirst: number; energy: number }

const STARTER: Stack[] = [
  { id: 'knife', quantity: 1 }, { id: 'bandage', quantity: 1 },
  { id: 'water_bottle', quantity: 1 }, { id: 'food_can', quantity: 1 },
];
const FULL_VITALS: Vitals = { hp: 100, stamina: 100, hunger: 100, thirst: 100, energy: 100 };
const SAVE_KEY = 'zona_morta_save_v1';

interface InventoryState {
  stacks: Stack[];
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

export class Inventory {
  private stacks: Stack[] = [];
  private hotbar: (ItemId | null)[] = Array(5).fill(null);
  equipped: ItemId | null = null;
  vitals = { ...FULL_VITALS };
  ammo = 0;
  revision = 0;

  constructor(saved?: Partial<InventoryState>) {
    if (!saved) {
      this.addItems(STARTER);
      this.equipWeapon('knife');
      return;
    }
    this.stacks = readStacks(saved.stacks);
    this.hotbar = this.hotbar.map((_, slot) => {
      const id = saved.hotbar?.[slot];
      return isItemId(id) && this.countItem(id) && (ITEMS[id].weapon || ITEMS[id].consume) ? id : null;
    });
    if (isItemId(saved.equipped) && this.countItem(saved.equipped) && ITEMS[saved.equipped].weapon) {
      this.equipped = saved.equipped;
    }
    for (const key of Object.keys(FULL_VITALS) as (keyof Vitals)[]) {
      const value = saved.vitals?.[key];
      if (typeof value === 'number' && Number.isFinite(value)) this.vitals[key] = clamp(value);
    }
    if (Number.isSafeInteger(saved.ammo) && saved.ammo! >= 0) this.ammo = saved.ammo!;
  }

  snapshot(): InventoryState {
    return {
      stacks: this.stacks.map(stack => ({ ...stack })), hotbar: [...this.hotbar],
      equipped: this.equipped, vitals: { ...this.vitals }, ammo: this.ammo,
    };
  }

  slot(index: number) { return this.hotbar[index] ?? null; }
  get maxWeight() { return this.countItem('backpack') ? 35 : 25; }

  getTotalWeight() {
    return this.stacks.reduce((weight, { id, quantity }) => weight + ITEMS[id].weight * quantity, 0);
  }

  countItem(id: ItemId) {
    return this.stacks.reduce((count, stack) => count + (stack.id === id ? stack.quantity : 0), 0);
  }

  hasIngredients(ingredients: Partial<Record<ItemId, number>>) {
    return Object.entries(ingredients).every(([id, quantity]) => isItemId(id) && this.countItem(id) >= quantity);
  }

  addItem(id: ItemId, quantity = 1) {
    return this.addItems([{ id, quantity }]);
  }

  addItems(items: readonly Stack[]) {
    if (items.some(({ quantity }) => !Number.isSafeInteger(quantity) || quantity <= 0)) return false;
    const limit = items.some(item => item.id === 'backpack') ? 35 : this.maxWeight;
    const added = items.reduce((weight, item) => weight + ITEMS[item.id].weight * item.quantity, 0);
    if (this.getTotalWeight() + added > limit + 1e-8) return false;

    for (const { id, quantity } of items) {
      let remaining = quantity;
      const item = ITEMS[id];
      for (const stack of this.stacks) {
        if (stack.id !== id || remaining === 0) continue;
        const amount = Math.min(remaining, item.maxStack - stack.quantity);
        stack.quantity += amount;
        remaining -= amount;
      }
      while (remaining > 0) {
        const amount = Math.min(remaining, item.maxStack);
        this.stacks.push({ id, quantity: amount });
        remaining -= amount;
      }
      const freeSlot = this.hotbar.indexOf(null);
      if (freeSlot !== -1 && !this.hotbar.includes(id) && (item.weapon || item.consume)) this.hotbar[freeSlot] = id;
    }
    this.revision++;
    return true;
  }

  canRemoveItem(id: ItemId, quantity = 1) {
    const count = this.countItem(id);
    if (!Number.isSafeInteger(quantity) || quantity <= 0 || count < quantity) return false;
    return id !== 'backpack' || count > quantity ||
      this.getTotalWeight() - ITEMS[id].weight * quantity <= 25 + 1e-8;
  }

  removeItem(id: ItemId, quantity = 1) {
    if (!this.canRemoveItem(id, quantity)) return false;
    for (const stack of this.stacks) {
      if (stack.id !== id || quantity === 0) continue;
      const amount = Math.min(quantity, stack.quantity);
      stack.quantity -= amount;
      quantity -= amount;
    }
    this.stacks = this.stacks.filter(stack => stack.quantity > 0);
    if (!this.countItem(id)) {
      this.hotbar = this.hotbar.map(value => value === id ? null : value);
      if (this.equipped === id) this.equipped = null;
    }
    this.revision++;
    return true;
  }

  equipWeapon(id: ItemId) {
    if (!ITEMS[id].weapon || !this.countItem(id)) return false;
    this.equipped = id;
    if (!this.hotbar.includes(id)) {
      const slot = this.hotbar.findIndex(item => item === null || ITEMS[item].weapon);
      this.hotbar[slot === -1 ? 4 : slot] = id;
    }
    this.revision++;
    return true;
  }

  useItem(id: ItemId): string {
    if (!this.countItem(id)) return 'Item indisponível.';
    if (id === 'ammo_box') {
      this.removeItem(id);
      this.ammo += AMMO_PER_BOX;
      return `Caixa aberta · +${AMMO_PER_BOX} balas.`;
    }
    const effects = ITEMS[id].consume;
    if (!effects) return 'Este item não é consumível.';
    const keys = Object.keys(effects) as (keyof typeof effects)[];
    if (keys.every(key => this.vitals[key] >= 100)) return 'Os vitais afetados já estão no máximo.';
    this.removeItem(id);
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
    const { stacks, ammo } = this.snapshot();
    this.stacks = [];
    this.hotbar.fill(null);
    this.equipped = null;
    this.ammo = 0;
    this.vitals = { ...FULL_VITALS };
    this.revision++;
    return { stacks, ammo };
  }
}

function clamp(value: number) { return Math.min(100, Math.max(0, value)); }

export interface SaveData {
  inventory: InventoryState;
  pickups: unknown[];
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
