import type { Object3D } from 'three';
import { hasClearPath, type RectCollider } from './collision';
import { readStacks, type Inventory, type Stack } from './inventory';
import { ITEMS } from './items';

type Point = { x: number; z: number };

interface ContainerDef {
  label: string;
  slots: number;
  /** Conteúdos possíveis, distribuídos pela ordem de colocação no mapa. */
  loot: readonly (readonly Stack[])[];
}

/** Móveis com conteúdo. A chave é também o nome do modelo `.glb`. */
const CATALOG = {
  fridge: { label: 'Frigorífico', slots: 8, loot: [
    [{ id: 'water_bottle', quantity: 2 }, { id: 'food_can', quantity: 1 }, { id: 'cooked_meal', quantity: 1 }],
    [{ id: 'water_bottle', quantity: 1 }, { id: 'alcohol_bottle', quantity: 1 }, { id: 'food_can', quantity: 2 }],
  ] },
  stove: { label: 'Fogão', slots: 4, loot: [
    [{ id: 'cooked_meal', quantity: 1 }],
    [{ id: 'food_can', quantity: 1 }, { id: 'cloth_rags', quantity: 1 }],
  ] },
  kitchen_counter: { label: 'Bancada de Cozinha', slots: 6, loot: [
    [{ id: 'knife', quantity: 1 }, { id: 'food_can', quantity: 1 }, { id: 'cloth_rags', quantity: 2 }],
    [{ id: 'alcohol_bottle', quantity: 1 }, { id: 'duct_tape', quantity: 1 }, { id: 'water_bottle', quantity: 1 }],
  ] },
  washing_machine: { label: 'Máquina de Lavar', slots: 4, loot: [
    [{ id: 'jeans', quantity: 1 }, { id: 'cloth_rags', quantity: 2 }],
    [{ id: 'tshirt', quantity: 1 }, { id: 'cloth_rags', quantity: 3 }],
  ] },
  dresser_poor: { label: 'Cómoda', slots: 8, loot: [
    [{ id: 'tshirt', quantity: 1 }, { id: 'belt', quantity: 1 }, { id: 'cloth_rags', quantity: 3 }, { id: 'bandage', quantity: 1 }],
    [{ id: 'jeans', quantity: 1 }, { id: 'beanie', quantity: 1 }, { id: 'cloth_rags', quantity: 2 }],
    [{ id: 'small_bag', quantity: 1 }, { id: 'cloth_rags', quantity: 2 }, { id: 'bandage', quantity: 1 }],
  ] },
  cash_register_counter: { label: 'Caixa Registadora', slots: 4, loot: [
    [{ id: 'crypto_coin', quantity: 3 }, { id: 'key', quantity: 1 }, { id: 'circuit_board', quantity: 1 }, { id: 'scrap_parts', quantity: 2 }],
  ] },
  store_fridge: { label: 'Arca Refrigerada', slots: 8, loot: [
    [{ id: 'water_bottle', quantity: 3 }, { id: 'food_can', quantity: 1 }],
    [{ id: 'alcohol_bottle', quantity: 2 }, { id: 'water_bottle', quantity: 1 }],
  ] },
  store_shelf: { label: 'Prateleira de Loja', slots: 8, loot: [
    [{ id: 'food_can', quantity: 3 }, { id: 'seeds_pack', quantity: 2 }],
    [{ id: 'duct_tape', quantity: 2 }, { id: 'nails_box', quantity: 1 }, { id: 'flashlight', quantity: 1 }],
  ] },
  tool_cabinet: { label: 'Armário de Ferramentas', slots: 8, loot: [
    [{ id: 'hammer', quantity: 1 }, { id: 'nails_box', quantity: 2 }, { id: 'duct_tape', quantity: 1 }],
    [{ id: 'wrench', quantity: 1 }, { id: 'scrap_parts', quantity: 3 }, { id: 'steel_pipe', quantity: 1 }],
    [{ id: 'duct_tape', quantity: 1 }, { id: 'wire_spool', quantity: 1 }, { id: 'nails_box', quantity: 1 }],
  ] },
  metal_shelf: { label: 'Estante Metálica', slots: 10, loot: [
    [{ id: 'wood_planks', quantity: 4 }, { id: 'rope', quantity: 1 }, { id: 'fuel_can', quantity: 1 }],
    [{ id: 'small_bag', quantity: 1 }, { id: 'book', quantity: 1 }, { id: 'battery', quantity: 1 }],
  ] },
  filing_cabinet: { label: 'Arquivo', slots: 6, loot: [
    [{ id: 'book', quantity: 1 }, { id: 'key', quantity: 1 }, { id: 'blueprint', quantity: 1 }],
  ] },
  safe: { label: 'Cofre', slots: 6, loot: [
    [{ id: 'blueprint', quantity: 1 }, { id: 'gpu', quantity: 1 }, { id: 'ammo_box', quantity: 2 }, { id: 'lockpick_set', quantity: 1 }],
  ] },
  vending_machine: { label: 'Máquina de Venda', slots: 6, loot: [
    [{ id: 'water_bottle', quantity: 2 }, { id: 'food_can', quantity: 2 }],
    [{ id: 'water_bottle', quantity: 3 }, { id: 'food_can', quantity: 1 }],
  ] },
  medical_cabinet: { label: 'Armário Médico', slots: 6, loot: [
    [{ id: 'bandage', quantity: 3 }, { id: 'medkit', quantity: 1 }, { id: 'alcohol_bottle', quantity: 1 }],
  ] },
  gun_rack: { label: 'Armeiro', slots: 6, loot: [
    [{ id: 'shotgun', quantity: 1 }, { id: 'ammo_box', quantity: 2 }],
  ] },
} satisfies Record<string, ContainerDef>;

export type ContainerKind = keyof typeof CATALOG;
export const CONTAINER_KINDS = Object.keys(CATALOG) as ContainerKind[];

export interface Container extends Point {
  id: string;
  kind: ContainerKind;
  label: string;
  slots: number;
  ry: number;
  items: Stack[];
  searched: boolean;
  /** Meio da face da frente, de onde se alcança o conteúdo. */
  front: Point;
}

interface SavedContainer { id: string; items: Stack[]; searched: boolean }

/** Distância a que o [E] abre um móvel, em metros. */
const REACH = 2.4;
/** Alcance da proximidade mostrada no inventário, igual ao dos itens no chão. */
const NEARBY_RADIUS = 3;

/** Móveis com conteúdo dentro dos edifícios. O mapa trata da posição e do modelo. */
export class Containers {
  private entries = new Map<string, Container>();
  private saved = new Map<string, Partial<SavedContainer>>();
  private placed = new Map<ContainerKind, number>();

  constructor(private colliders: RectCollider[], saved?: unknown) {
    if (!Array.isArray(saved)) return;
    for (const data of saved as (Partial<SavedContainer> | null)[]) {
      if (typeof data?.id === 'string') this.saved.set(data.id, data);
    }
  }

  /** Regista um móvel já colocado. Sem save desse móvel, recebe o saque inicial. */
  add(id: string, kind: ContainerKind, model: Object3D, depth: number) {
    const { label, slots, loot }: ContainerDef = CATALOG[kind];
    const nth = this.placed.get(kind) ?? 0;
    this.placed.set(kind, nth + 1);
    const { x, z } = model.position;
    const ry = model.rotation.y;
    const saved = this.saved.get(id);
    const items = Array.isArray(saved?.items) ? readStacks(saved.items).slice(0, slots) : loot[nth % loot.length];
    this.entries.set(id, {
      id, kind, label, slots, x, z, ry,
      items: items.map(stack => ({ ...stack })),
      searched: saved?.searched === true,
      front: { x: x - Math.sin(ry) * depth, z: z - Math.cos(ry) * depth },
    });
  }

  get(id: string) { return this.entries.get(id); }

  /** Móveis ao alcance, do mais próximo para o mais distante. As paredes bloqueiam o acesso. */
  nearby(pos: Point, maxDist = NEARBY_RADIUS) {
    return [...this.entries.values()]
      .map(entry => ({ entry, distance: Math.hypot(entry.x - pos.x, entry.z - pos.z) }))
      .filter(({ entry, distance }) => distance <= maxDist && this.reachable(pos, entry))
      .sort((a, b) => a.distance - b.distance)
      .map(({ entry }) => entry);
  }

  /** O móvel mais próximo com conteúdo ou, se não houver, o vazio mais próximo. */
  nearest(pos: Point, maxDist = REACH) {
    const entries = this.nearby(pos, maxDist);
    return entries.find(entry => entry.items.length) ?? entries[0] ?? null;
  }

  private reachable(pos: Point, entry: Container) {
    return hasClearPath(pos, entry.front, this.colliders.filter(collider => collider.label !== entry.id));
  }

  /** Retira unidades de uma pilha. Sem quantidade, retira-a inteira. */
  take(containerId: string, index: number, qty?: number): Stack | null {
    const items = this.entries.get(containerId)?.items;
    const stack = items?.[index];
    if (!items || !stack) return null;
    const quantity = Math.min(qty ?? stack.quantity, stack.quantity);
    if (!Number.isSafeInteger(quantity) || quantity <= 0) return null;
    stack.quantity -= quantity;
    if (!stack.quantity) items.splice(index, 1);
    return { id: stack.id, quantity };
  }

  /** Passa para o inventário as pilhas que couberem e devolve-as. */
  takeAll(containerId: string, inv: Pick<Inventory, 'collect'>): Stack[] {
    const entry = this.entries.get(containerId);
    if (!entry) return [];
    // A roupa entra primeiro porque os bolsos dão espaço ao resto.
    const order = [...entry.items].sort((a, b) => (ITEMS[b.id].containerSlots ?? 0) - (ITEMS[a.id].containerSlots ?? 0));
    const taken = order.filter(stack => inv.collect([stack]));
    entry.items = entry.items.filter(stack => !taken.includes(stack));
    return taken;
  }

  /** Guarda tudo ou nada, juntando pilhas iguais. */
  deposit(containerId: string, ...stacks: Stack[]) {
    const entry = this.entries.get(containerId);
    if (!entry) return false;
    const items = entry.items.map(stack => ({ ...stack }));
    for (const { id, quantity } of stacks) {
      const max = ITEMS[id].maxStack;
      let rest = quantity;
      for (const stack of items) {
        if (stack.id !== id) continue;
        const amount = Math.min(rest, max - stack.quantity);
        stack.quantity += amount;
        rest -= amount;
      }
      for (; rest > 0; rest -= max) items.push({ id, quantity: Math.min(rest, max) });
    }
    if (items.length > entry.slots) return false;
    entry.items = items;
    return true;
  }

  markSearched(containerId: string) {
    const entry = this.entries.get(containerId);
    if (entry) entry.searched = true;
  }

  /** Dados para o save do jogo. */
  save(): SavedContainer[] {
    return this.state().map(({ id, items, searched }) => ({ id, items, searched }));
  }

  /** Cópia do estado completo, para inspeção. */
  state(): Container[] {
    return [...this.entries.values()].map(entry => ({
      ...entry, front: { ...entry.front }, items: entry.items.map(stack => ({ ...stack })),
    }));
  }
}

export function containerPrompt({ label, items }: Container) {
  return items.length ? `Abrir ${label}` : `${label} (vazio)`;
}
