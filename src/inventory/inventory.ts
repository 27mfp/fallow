import { ITEMS, isItemId, type BodySlot, type ItemId } from '../items';
import type { ItemQuantity } from '../recipes';
import { isWeaponMod, normalizeWeaponMods, WEAPON_MOD_INFO, type WeaponModId } from '../weaponMods';
import { planClothingChange, planExchange } from './clothing';
import { carriedOnDeath } from './respawn';
import { changeVital as applyVitalChange, tickVitals, useInventoryItem } from './vitals';
import {
  accepts, clamp, clothingBonus, containersFor, copyContainers, createInitialInventory, emptyCells,
  insert, isBodySlot, isQuickItem, readStacks, stackList, weightLimit, weightOf,
} from './rules';
import {
  BODY, CONTAINERS, FULL_VITALS, HOTBAR_SIZE, LEGACY_CLOTHING, STORAGE, WEAPONS,
  type Clothing, type ContainerId, type Containers, type InventoryState, type SlotRef, type Stack, type Vitals,
} from './types';

export class Inventory {
  private clothing: Clothing = {};
  private containers = containersFor(this.clothing);
  private hotbar: (ItemId | null)[] = Array(HOTBAR_SIZE).fill(null);
  /** Items already seen, so the automatic shortcut does not restore what the player removed. */
  private known = new Set<ItemId>();
  /** Installed mods per firearm id. Kept while the firearm stays in the inventory. */
  private mods: Partial<Record<ItemId, WeaponModId[]>> = {};
  readonly migratedOverflow: Stack[] = [];
  equipped: ItemId | null = null;
  vitals = { ...FULL_VITALS };
  ammo = 0;
  revision = 0;

  constructor(state?: Partial<InventoryState>) {
    const saved = state ?? createInitialInventory();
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
          if (stack && index < this.containers[slot].length && accepts(slot, stack.id)) this.containers[slot][index] = { ...stack };
        });
      }
    } else {
      const stacks = readStacks(saved.stacks);
      const backpack = stacks.find(stack => stack.id === 'backpack');
      this.clothing = { ...LEGACY_CLOTHING };
      if (backpack) this.clothing.backpack = backpack.id;
      this.containers = containersFor(this.clothing);
      for (const stack of stacks) {
        if (stack === backpack) continue;
        if (!this.addItems([stack])) this.migratedOverflow.push({ ...stack });
      }
    }
    this.hotbar = this.hotbar.map((_, slot) => {
      const id = saved.hotbar?.[slot];
      return isItemId(id) && this.countStored(id) && isQuickItem(id) ? id : null;
    });
    this.known = new Set(stackList(this.containers).map(stack => stack.id));
    const { equipped } = saved;
    if (isItemId(equipped) && ITEMS[equipped].weapon && this.countStored(equipped)) this.equipped = equipped;
    for (const key of Object.keys(FULL_VITALS) as (keyof Vitals)[]) {
      const value = saved.vitals?.[key];
      if (typeof value === 'number' && Number.isFinite(value)) this.vitals[key] = clamp(value);
    }
    if (Number.isSafeInteger(saved.ammo) && saved.ammo! >= 0) this.ammo = saved.ammo!;
    if (saved.weaponMods && typeof saved.weaponMods === 'object') {
      for (const [id, value] of Object.entries(saved.weaponMods)) {
        if (!isItemId(id) || ITEMS[id].weapon?.kind !== 'ranged' || !this.countStored(id)) continue;
        const mods = normalizeWeaponMods(value);
        if (mods.length) this.mods[id] = mods;
      }
    }
  }

  snapshot(): InventoryState {
    const containers = copyContainers(this.containers);
    const weaponMods: Partial<Record<ItemId, WeaponModId[]>> = {};
    for (const [id, mods] of Object.entries(this.mods) as [ItemId, WeaponModId[]][]) {
      weaponMods[id] = [...mods];
    }
    return {
      stacks: stackList(containers), containers, clothing: { ...this.clothing }, hotbar: [...this.hotbar],
      equipped: this.equipped, vitals: { ...this.vitals }, ammo: this.ammo, weaponMods,
    };
  }

  slot(index: number) { return this.hotbar[index] ?? null; }
  get maxWeight() { return weightLimit(this.clothing); }
  get armor() { return clothingBonus(this.clothing, 'damageReduction'); }
  get speedMultiplier() { return 1 + clothingBonus(this.clothing, 'speedBonus'); }
  get slotCount() { return STORAGE.reduce((total, slot) => total + this.containers[slot].length, 0); }
  get occupiedSlots() { return STORAGE.reduce((total, slot) => total + this.containers[slot].filter(Boolean).length, 0); }
  equippedClothing(slot: BodySlot) { return this.clothing[slot]; }
  wornItems() { return Object.values(this.clothing); }
  cells(slot: ContainerId): readonly (Readonly<Stack> | null)[] { return this.containers[slot]; }
  stackAt(ref: SlotRef): Readonly<Stack> | null { return this.containers[ref.container][ref.index] ?? null; }
  /** Worn pieces in these slots, with their contents. */
  weightIn(slots: readonly ContainerId[]) {
    return slots.reduce((total, slot) => {
      const garment = isBodySlot(slot) ? this.clothing[slot] : undefined;
      return this.containers[slot].reduce((sum, stack) => sum + (stack ? ITEMS[stack.id].weight * stack.quantity : 0),
        total + (garment ? ITEMS[garment].weight : 0));
    }, 0);
  }

  getTotalWeight() { return weightOf(this.containers, this.clothing); }

  private countStored(id: ItemId) {
    return stackList(this.containers).reduce((count, stack) => count + (stack.id === id ? stack.quantity : 0), 0);
  }

  countItem(id: ItemId) {
    return this.countStored(id) + (Object.values(this.clothing).includes(id) ? 1 : 0);
  }

  /** Units stored in containers, not counting worn clothing. */
  storedCount(id: ItemId) {
    return this.countStored(id);
  }

  addItems(items: readonly Stack[]) {
    if (items.some(({ quantity }) => !Number.isSafeInteger(quantity) || quantity <= 0)) return false;
    const containers = copyContainers(this.containers);
    if (items.some(stack => insert(containers, stack))) return false;
    return this.commitWithin(containers);
  }

  /** Picks up all or nothing. Wears pieces whose body slot is free and stores the rest. */
  collect(items: readonly Stack[]) {
    const clothing = { ...this.clothing };
    const containers = copyContainers(this.containers);
    const rest = items.filter(({ id }) => {
      const slot = ITEMS[id].equipSlot;
      if (!slot || clothing[slot]) return true;
      clothing[slot] = id;
      containers[slot] = emptyCells(ITEMS[id].containerSlots ?? 0);
      return false;
    });
    if (rest.some(stack => insert(containers, stack))) return false;
    if (weightOf(containers, clothing) > weightLimit(clothing) + 1e-8) return false;
    this.clothing = clothing;
    this.commit(containers);
    return true;
  }

  /** Stores an item from outside in a container, preferably in the given cell. */
  addTo(stack: Stack, container: ContainerId, index?: number) {
    const containers = copyContainers(this.containers);
    if (index !== undefined && containers[container][index] === null && accepts(container, stack.id)) {
      containers[container][index] = { ...stack };
    } else if (insert(containers, stack, [container])) return false;
    return this.commitWithin(containers);
  }

  private commitWithin(containers: Containers) {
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

  /** Cell of the held weapon. Prefers the weapon slot when there are two identical ones. */
  handsRef(): SlotRef | null {
    if (!this.equipped) return null;
    const container = WEAPONS.find(slot => this.containers[slot][0]?.id === this.equipped);
    return container ? { container, index: 0 } : this.firstSlot(this.equipped);
  }

  takeOne({ container, index }: SlotRef) {
    const stack = this.containers[container][index];
    if (!stack) return false;
    if (--stack.quantity === 0) this.containers[container][index] = null;
    this.commit(this.containers);
    return true;
  }

  takeStack({ container, index }: SlotRef) {
    if (!this.containers[container][index]) return false;
    this.containers[container][index] = null;
    this.commit(this.containers);
    return true;
  }

  /** Moves, merges identical stacks or swaps the contents of two cells. */
  move(from: SlotRef, to: SlotRef) {
    if (from.container === to.container && from.index === to.index) return false;
    const containers = copyContainers(this.containers);
    const stack = containers[from.container][from.index];
    if (!stack || to.index >= containers[to.container].length || !accepts(to.container, stack.id)) return false;
    const target = containers[to.container][to.index];
    if (target?.id === stack.id && ITEMS[stack.id].maxStack > 1) {
      const amount = Math.min(stack.quantity, ITEMS[stack.id].maxStack - target.quantity);
      if (!amount) return false;
      target.quantity += amount;
      stack.quantity -= amount;
      if (!stack.quantity) containers[from.container][from.index] = null;
    } else {
      if (target && !accepts(from.container, target.id)) return false;
      containers[to.container][to.index] = stack;
      containers[from.container][from.index] = target;
    }
    this.commit(containers);
    return true;
  }

  /** With no destination, stores in the worn clothing's pockets. */
  moveTo(ref: SlotRef, destination?: ContainerId) {
    const containers = copyContainers(this.containers);
    const stack = containers[ref.container][ref.index];
    if (!stack || ref.container === destination) return false;
    containers[ref.container][ref.index] = null;
    const order = destination ? [destination] : BODY.filter(slot => slot !== ref.container);
    if (insert(containers, stack, order)) return false;
    this.commit(containers);
    return true;
  }

  /**
   * Wears the piece given in `from` (inventory) or `item` (ground), or removes the slot.
   * The previous piece goes to `into`, to the pockets or, with `discard`, to the ground with its contents.
   */
  changeClothing(slot: BodySlot, { from, item, into, discard, drop }: {
    from?: SlotRef; item?: ItemId; into?: ContainerId; discard?: boolean; drop?: (stacks: Stack[]) => boolean;
  } = {}) {
    const plan = planClothingChange(this.containers, this.clothing, slot, { from, item, into, discard });
    if (!plan || (plan.overflow.length && !drop?.(plan.overflow))) return false;
    this.clothing = plan.clothing;
    this.commit(plan.containers);
    return true;
  }

  exchange(ingredients: readonly ItemQuantity[], output: ItemQuantity | null) {
    const plan = planExchange(this.containers, this.clothing, ingredients, output);
    if (!plan) return false;
    this.clothing = plan.clothing;
    this.commit(plan.containers);
    return true;
  }

  private commit(containers: Containers) {
    this.containers = containers;
    this.hotbar = this.hotbar.map(id => id && this.countStored(id) ? id : null);
    if (this.equipped && !this.countStored(this.equipped)) this.equipped = null;
    for (const id of Object.keys(this.mods) as ItemId[]) {
      if (!this.countStored(id)) delete this.mods[id];
    }
    for (const { id } of stackList(containers)) {
      const free = this.hotbar.indexOf(null);
      if (free !== -1 && !this.known.has(id) && !this.hotbar.includes(id) && isQuickItem(id)) this.hotbar[free] = id;
    }
    this.known = new Set(stackList(containers).map(stack => stack.id));
    this.revision++;
  }

  equipWeapon(id: ItemId) {
    if (!ITEMS[id].weapon || !this.countStored(id)) return false;
    this.equipped = id;
    const free = this.hotbar.indexOf(null);
    if (free !== -1 && !this.hotbar.includes(id)) this.hotbar[free] = id;
    this.revision++;
    return true;
  }

  stowWeapon() {
    if (!this.equipped) return false;
    this.equipped = null;
    this.revision++;
    return true;
  }

  /** Assigns a shortcut. If the item already has another, the two swap places. */
  assignSlot(index: number, id: ItemId | null) {
    if (index < 0 || index >= HOTBAR_SIZE || (id && (!isQuickItem(id) || !this.countStored(id)))) return false;
    const previous = id ? this.hotbar.indexOf(id) : -1;
    if (previous !== -1) this.hotbar[previous] = this.hotbar[index];
    this.hotbar[index] = id;
    this.revision++;
    return true;
  }

  /** Carried items that can occupy a shortcut. */
  quickItems() {
    return [...new Set(stackList(this.containers).map(stack => stack.id))].filter(isQuickItem);
  }

  /** Merges identical stacks and sorts the pockets by category and name, without touching the safe container. */
  sortPockets() {
    const containers = copyContainers(this.containers);
    const stacks: Stack[] = [];
    for (const slot of BODY) {
      for (const stack of containers[slot]) if (stack) stacks.push({ ...stack });
      containers[slot] = emptyCells(containers[slot].length);
    }
    if (!stacks.length) return false;
    const rank = { weapon: 0, clothing: 1, consumable: 2, material: 3, loot: 4 } as const;
    stacks.sort((a, b) => rank[ITEMS[a.id].category] - rank[ITEMS[b.id].category]
      || ITEMS[a.id].name.localeCompare(ITEMS[b.id].name, 'en') || a.id.localeCompare(b.id));
    const merged: Stack[] = [];
    for (const stack of stacks) {
      const max = ITEMS[stack.id].maxStack;
      let quantity = stack.quantity;
      for (const target of merged) {
        if (target.id !== stack.id || target.quantity >= max) continue;
        const amount = Math.min(quantity, max - target.quantity);
        target.quantity += amount;
        quantity -= amount;
        if (!quantity) break;
      }
      if (quantity) merged.push({ id: stack.id, quantity });
    }
    if (merged.some(stack => insert(containers, stack, BODY))) return false;
    this.commit(containers);
    return true;
  }

  /** Splits a stack in half into the first compatible free space. */
  splitHalf({ container, index }: SlotRef) {
    const current = this.containers[container][index];
    if (!current || current.quantity < 2) return false;
    const amount = Math.floor(current.quantity / 2);
    const containers = copyContainers(this.containers);
    const source = containers[container][index]!;
    const order = container === 'safe' ? ['safe' as const] : [container, ...BODY.filter(slot => slot !== container)];
    let placed = false;
    for (const slot of order) {
      if (!accepts(slot, source.id)) continue;
      const cells = containers[slot];
      const free = cells.findIndex(cell => cell === null);
      if (free === -1) continue;
      cells[free] = { id: source.id, quantity: amount };
      placed = true;
      break;
    }
    if (!placed) return false;
    source.quantity -= amount;
    this.commit(containers);
    return true;
  }

  installedMods(id: ItemId | null): WeaponModId[] {
    return id && this.mods[id] ? [...this.mods[id]!] : [];
  }

  /** Use one mod item to install it on the equipped firearm. */
  installMod(mod: WeaponModId, ref = this.firstSlot(mod)): string {
    if (!ref || this.stackAt(ref)?.id !== mod) return 'Item unavailable.';
    const equipped = this.equipped;
    if (!equipped) return 'Equip a firearm first.';
    const weapon = ITEMS[equipped].weapon;
    if (!weapon) return 'Equip a firearm first.';
    if (weapon.kind !== 'ranged') return 'This mod only fits firearms.';
    const mods = this.mods[equipped] ?? [];
    if (mods.includes(mod)) return `${WEAPON_MOD_INFO[mod].name} is already installed.`;
    if (!this.takeOne(ref)) return 'Item unavailable.';
    this.mods[equipped] = [...mods, mod];
    this.revision++;
    return `${WEAPON_MOD_INFO[mod].name} installed.`;
  }

  useItem(id: ItemId, ref = this.firstSlot(id)): string {
    if (!ref || this.stackAt(ref)?.id !== id) return 'Item unavailable.';
    const target = ref;
    if (isWeaponMod(id)) return this.installMod(id, target);
    return useInventoryItem(id, this.vitals, () => { this.takeOne(target); }, amount => { this.ammo += amount; });
  }

  changeVital(key: keyof Vitals, delta: number) {
    applyVitalChange(this.vitals, key, delta);
  }

  tick(dt: number, sprinting: boolean, recovering: boolean) {
    tickVitals(this.vitals, dt, sprinting, recovering);
  }

  respawn() {
    const stacks = carriedOnDeath(this.containers, this.clothing);
    const ammo = this.ammo;
    const safe = this.containers.safe;
    this.clothing = {};
    this.containers = containersFor(this.clothing);
    this.containers.safe = safe;
    this.hotbar.fill(null);
    for (const id of this.quickItems()) {
      const free = this.hotbar.indexOf(null);
      if (free === -1) break;
      if (!this.hotbar.includes(id)) this.hotbar[free] = id;
    }
    this.equipped = null;
    this.ammo = 0;
    this.vitals = { ...FULL_VITALS };
    this.commit(this.containers);
    return { stacks, ammo };
  }
}
