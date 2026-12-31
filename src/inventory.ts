import {
  AMMO_PER_BOX, BODY_SLOTS, ITEMS, isItemId, WEAPON_SLOTS, type BodySlot, type ItemId, type WeaponSlot,
} from './items';
import type { Gender } from './entities';
import type { ItemQuantity } from './recipes';

export interface Stack { id: ItemId; quantity: number }
export interface Vitals { hp: number; stamina: number; hunger: number; thirst: number; energy: number }
export type ContainerId = BodySlot | 'safe' | WeaponSlot;
export interface SlotRef { container: ContainerId; index: number }
type Cells = (Stack | null)[];
type Containers = Record<ContainerId, Cells>;
type Clothing = Partial<Record<BodySlot, ItemId>>;

const BODY = Object.keys(BODY_SLOTS) as BodySlot[];
const WEAPONS = Object.keys(WEAPON_SLOTS) as WeaponSlot[];
const STORAGE: ContainerId[] = [...BODY, 'safe'];
const CONTAINERS: ContainerId[] = [...STORAGE, ...WEAPONS];
export const HOTBAR_SIZE = 6;
/** Roupa atribuída aos saves anteriores ao vestuário. */
const LEGACY_CLOTHING: Clothing = { torso: 'tshirt', legs: 'jeans' };
const FULL_VITALS: Vitals = { hp: 100, stamina: 100, hunger: 100, thirst: 100, energy: 100 };
const SAVE_KEY = 'zona_morta_save_v1';
const GENDER_KEY = 'zona_morta_gender_v1';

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
  for (const slot of WEAPONS) containers[slot] = emptyCells(1);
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
function defaultOrder(id: ItemId): ContainerId[] {
  if (!ITEMS[id].weapon) return STORAGE;
  return ITEMS[id].sidearm ? ['holster', ...STORAGE, 'primary1', 'primary2'] : ['primary1', 'primary2', ...STORAGE];
}

/** Soma um efeito numérico das peças vestidas. */
function clothingBonus(clothing: Clothing, effect: 'damageReduction' | 'carryBonus' | 'speedBonus') {
  return Object.values(clothing).reduce((total, id) => total + (ITEMS[id][effect] ?? 0), 0);
}

function weightLimit(clothing: Clothing) {
  return (clothing.backpack ? 35 : 25) + clothingBonus(clothing, 'carryBonus');
}

function insert(containers: Containers, { id, quantity }: Stack, order = defaultOrder(id)) {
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

function stackList(containers: Containers) {
  return CONTAINERS.flatMap(slot => containers[slot].filter((stack): stack is Stack => !!stack));
}

function weightOf(containers: Containers, clothing: Clothing) {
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

export class Inventory {
  private clothing: Clothing = {};
  private containers = containersFor(this.clothing);
  private hotbar: (ItemId | null)[] = Array(HOTBAR_SIZE).fill(null);
  /** Itens já vistos, para o atalho automático não repor o que o jogador retirou. */
  private known = new Set<ItemId>();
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
  }

  snapshot(): InventoryState {
    const containers = copyContainers(this.containers);
    return {
      stacks: stackList(containers), containers, clothing: { ...this.clothing }, hotbar: [...this.hotbar],
      equipped: this.equipped, vitals: { ...this.vitals }, ammo: this.ammo,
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
  /** Peças vestidas nestes slots, com o respetivo conteúdo. */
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

  addItems(items: readonly Stack[]) {
    if (items.some(({ quantity }) => !Number.isSafeInteger(quantity) || quantity <= 0)) return false;
    const containers = copyContainers(this.containers);
    if (items.some(stack => insert(containers, stack))) return false;
    return this.commitWithin(containers);
  }

  /** Apanha tudo ou nada. Veste as peças cujo slot do corpo está livre e guarda o resto. */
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

  /** Guarda um item vindo de fora num contentor, de preferência na célula indicada. */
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

  /** Célula da arma empunhada. Prefere o slot de arma quando há duas iguais. */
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

  /** Move, junta pilhas iguais ou troca o conteúdo de duas células. */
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

  /** Sem destino, guarda nos bolsos da roupa vestida. */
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
   * Veste a peça indicada em `from` (inventário) ou `item` (chão), ou despe o slot.
   * A peça anterior vai para `into`, para os bolsos ou, com `discard`, para o chão com o seu conteúdo.
   */
  changeClothing(slot: BodySlot, { from, item, into, discard, drop }: {
    from?: SlotRef; item?: ItemId; into?: ContainerId; discard?: boolean; drop?: (stacks: Stack[]) => boolean;
  } = {}) {
    const replacement = from ? this.stackAt(from)?.id : item;
    if ((from || item) && (!replacement || ITEMS[replacement].equipSlot !== slot)) return false;
    const previous = this.clothing[slot];
    if (!previous && !replacement) return false;

    const clothing = { ...this.clothing };
    const containers = copyContainers(this.containers);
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
    // Uma peça apanhada do chão não obriga a largar a carga que já transportas.
    if (item && weight > limit + 1e-8) return false;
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
    if (weightOf(containers, clothing) > weightLimit(clothing) + 1e-8) return false;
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

  /** Atribui um atalho. Se o item já tiver outro, os dois trocam de lugar. */
  assignSlot(index: number, id: ItemId | null) {
    if (index < 0 || index >= HOTBAR_SIZE || (id && (!isQuickItem(id) || !this.countStored(id)))) return false;
    const previous = id ? this.hotbar.indexOf(id) : -1;
    if (previous !== -1) this.hotbar[previous] = this.hotbar[index];
    this.hotbar[index] = id;
    this.revision++;
    return true;
  }

  /** Itens transportados que podem ocupar um atalho. */
  quickItems() {
    return [...new Set(stackList(this.containers).map(stack => stack.id))].filter(isQuickItem);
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
    const stacks = [...BODY, ...WEAPONS].flatMap(slot => {
      const garment = isBodySlot(slot) ? this.clothing[slot] : undefined;
      return [
        ...this.containers[slot].filter((stack): stack is Stack => !!stack),
        ...(garment ? [{ id: garment, quantity: 1 }] : []),
      ];
    });
    const ammo = this.ammo;
    const safe = this.containers.safe;
    this.clothing = {};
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

export function isBodySlot(slot: ContainerId): slot is BodySlot { return Object.hasOwn(BODY_SLOTS, slot); }
function clamp(value: number) { return Math.min(100, Math.max(0, value)); }

export interface SaveData {
  inventory: InventoryState;
  pickups: unknown[];
  skills: string;
  stations: unknown;
  accessories: ItemId[];
  containers: unknown[];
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

/** Preferência do jogador, guardada à parte do progresso. */
export function loadGender(): Gender {
  if (location.hash.startsWith('#debug')) return 'male';
  try {
    return localStorage.getItem(GENDER_KEY) === 'female' ? 'female' : 'male';
  } catch {
    return 'male';
  }
}

export function saveGender(gender: Gender) {
  if (location.hash.startsWith('#debug')) return;
  try {
    localStorage.setItem(GENDER_KEY, gender);
  } catch {
    // A escolha mantém-se até ao fim da sessão.
  }
}
