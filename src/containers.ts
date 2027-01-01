import type { Object3D } from 'three';
import { hasClearPath, type RectCollider } from './collision';
import { readStacks, type Inventory, type Stack } from './inventory';
import { ITEMS } from './items';
import { KEY_TIER_NAMES, type KeyTier } from './raid/loot';

type Point = { x: number; z: number };

interface ContainerDef {
  label: string;
  slots: number;
  /** Possible contents, distributed in map placement order. */
  loot: readonly (readonly Stack[])[];
}

/** Furniture with contents. The key is also the `.glb` model name. */
const CATALOG = {
  fridge: { label: 'Fridge', slots: 8, loot: [
    [{ id: 'water_bottle', quantity: 2 }, { id: 'food_can', quantity: 1 }, { id: 'cooked_meal', quantity: 1 }],
    [{ id: 'water_bottle', quantity: 1 }, { id: 'alcohol_bottle', quantity: 1 }, { id: 'food_can', quantity: 2 }],
  ] },
  stove: { label: 'Stove', slots: 4, loot: [
    [{ id: 'cooked_meal', quantity: 1 }],
    [{ id: 'food_can', quantity: 1 }, { id: 'cloth_rags', quantity: 1 }],
  ] },
  kitchen_counter: { label: 'Kitchen Counter', slots: 6, loot: [
    [{ id: 'knife', quantity: 1 }, { id: 'food_can', quantity: 1 }, { id: 'cloth_rags', quantity: 2 }],
    [{ id: 'alcohol_bottle', quantity: 1 }, { id: 'duct_tape', quantity: 1 }, { id: 'water_bottle', quantity: 1 }],
  ] },
  washing_machine: { label: 'Washing Machine', slots: 4, loot: [
    [{ id: 'jeans', quantity: 1 }, { id: 'cloth_rags', quantity: 2 }],
    [{ id: 'tshirt', quantity: 1 }, { id: 'cloth_rags', quantity: 3 }],
  ] },
  dresser_poor: { label: 'Dresser', slots: 8, loot: [
    [{ id: 'tshirt', quantity: 1 }, { id: 'belt', quantity: 1 }, { id: 'cloth_rags', quantity: 3 }, { id: 'bandage', quantity: 1 }],
    [{ id: 'jeans', quantity: 1 }, { id: 'beanie', quantity: 1 }, { id: 'cloth_rags', quantity: 2 }],
    [{ id: 'small_bag', quantity: 1 }, { id: 'cloth_rags', quantity: 2 }, { id: 'bandage', quantity: 1 }],
  ] },
  cash_register_counter: { label: 'Cash Register', slots: 4, loot: [
    [{ id: 'crypto_coin', quantity: 3 }, { id: 'key', quantity: 1 }, { id: 'circuit_board', quantity: 1 }, { id: 'scrap_parts', quantity: 2 }],
  ] },
  store_fridge: { label: 'Store Fridge', slots: 8, loot: [
    [{ id: 'water_bottle', quantity: 3 }, { id: 'food_can', quantity: 1 }],
    [{ id: 'alcohol_bottle', quantity: 2 }, { id: 'water_bottle', quantity: 1 }],
  ] },
  store_shelf: { label: 'Store Shelf', slots: 8, loot: [
    [{ id: 'food_can', quantity: 3 }, { id: 'seeds_pack', quantity: 2 }],
    [{ id: 'duct_tape', quantity: 2 }, { id: 'nails_box', quantity: 1 }, { id: 'flashlight', quantity: 1 }],
  ] },
  tool_cabinet: { label: 'Tool Cabinet', slots: 8, loot: [
    [{ id: 'hammer', quantity: 1 }, { id: 'nails_box', quantity: 2 }, { id: 'duct_tape', quantity: 1 }],
    [{ id: 'wrench', quantity: 1 }, { id: 'scrap_parts', quantity: 3 }, { id: 'steel_pipe', quantity: 1 }],
    [{ id: 'duct_tape', quantity: 1 }, { id: 'wire_spool', quantity: 1 }, { id: 'nails_box', quantity: 1 }],
  ] },
  metal_shelf: { label: 'Metal Shelf', slots: 10, loot: [
    [{ id: 'wood_planks', quantity: 4 }, { id: 'rope', quantity: 1 }, { id: 'fuel_can', quantity: 1 }],
    [{ id: 'small_bag', quantity: 1 }, { id: 'book', quantity: 1 }, { id: 'battery', quantity: 1 }],
  ] },
  filing_cabinet: { label: 'Filing Cabinet', slots: 6, loot: [
    [{ id: 'book', quantity: 1 }, { id: 'key', quantity: 1 }, { id: 'blueprint', quantity: 1 }],
  ] },
  safe: { label: 'Safe', slots: 6, loot: [
    [{ id: 'blueprint', quantity: 1 }, { id: 'gpu', quantity: 1 }, { id: 'ammo_box', quantity: 2 }, { id: 'lockpick_set', quantity: 1 }],
  ] },
  vending_machine: { label: 'Vending Machine', slots: 6, loot: [
    [{ id: 'water_bottle', quantity: 2 }, { id: 'food_can', quantity: 2 }],
    [{ id: 'water_bottle', quantity: 3 }, { id: 'food_can', quantity: 1 }],
  ] },
  medical_cabinet: { label: 'Medical Cabinet', slots: 6, loot: [
    [{ id: 'bandage', quantity: 3 }, { id: 'medkit', quantity: 1 }, { id: 'alcohol_bottle', quantity: 1 }],
  ] },
  gun_rack: { label: 'Gun Rack', slots: 6, loot: [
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
  /** Key tier required to unlock this container, when locked. */
  lock?: KeyTier;
  locked?: boolean;
  /** Middle of the front face, where the contents can be reached from. */
  front: Point;
}

interface SavedContainer { id: string; items: Stack[]; searched: boolean; lock?: KeyTier; locked?: boolean }

/** Distance at which [E] opens a piece of furniture, in metres. */
const REACH = 2.4;
/** Range of nearby furniture shown in the inventory, same as ground items. */
const NEARBY_RADIUS = 3;

/** Furniture with contents inside buildings. The map handles position and model. */
export class Containers {
  private entries = new Map<string, Container>();
  private saved = new Map<string, Partial<SavedContainer>>();
  private placed = new Map<ContainerKind, number>();

  constructor(
    private colliders: RectCollider[],
    saved?: unknown,
    private lootOverride?: (id: string, kind: ContainerKind, nth: number) => Stack[],
  ) {
    if (!Array.isArray(saved)) return;
    for (const data of saved as (Partial<SavedContainer> | null)[]) {
      if (typeof data?.id === 'string') this.saved.set(data.id, data);
    }
  }

  /** Registers a placed piece of furniture. Without a save for it, it gets the initial loot. */
  add(id: string, kind: ContainerKind, model: Object3D, depth: number, opts: { lock?: KeyTier; loot?: Stack[] } = {}) {
    const { label, slots, loot }: ContainerDef = CATALOG[kind];
    const nth = this.placed.get(kind) ?? 0;
    this.placed.set(kind, nth + 1);
    const { x, z } = model.position;
    const ry = model.rotation.y;
    const saved = this.saved.get(id);
    const fallback = opts.loot ?? this.lootOverride?.(id, kind, nth) ?? loot[nth % loot.length];
    const items = (Array.isArray(saved?.items) ? readStacks(saved.items) : fallback).slice(0, slots);
    const lock = opts.lock ?? saved?.lock;
    const locked = saved?.locked ?? Boolean(lock);
    this.entries.set(id, {
      id, kind, label, slots, x, z, ry,
      items: items.map(stack => ({ ...stack })),
      searched: saved?.searched === true,
      ...(lock ? { lock, locked } : {}),
      front: { x: x - Math.sin(ry) * depth, z: z - Math.cos(ry) * depth },
    });
  }

  /** Unlocks a locked container once the matching key has been used. */
  unlock(containerId: string) {
    const entry = this.entries.get(containerId);
    if (!entry || !entry.locked) return false;
    entry.locked = false;
    return true;
  }

  get(id: string) { return this.entries.get(id); }

  /** Furniture in reach, from nearest to farthest. Walls block access. */
  nearby(pos: Point, maxDist = NEARBY_RADIUS) {
    return [...this.entries.values()]
      .map(entry => ({ entry, distance: Math.hypot(entry.x - pos.x, entry.z - pos.z) }))
      .filter(({ entry, distance }) => distance <= maxDist && this.reachable(pos, entry))
      .sort((a, b) => a.distance - b.distance)
      .map(({ entry }) => entry);
  }

  /** The nearest piece of furniture with contents or, if none, the nearest empty one. */
  nearest(pos: Point, maxDist = REACH) {
    const entries = this.nearby(pos, maxDist);
    return entries.find(entry => entry.items.length) ?? entries[0] ?? null;
  }

  private reachable(pos: Point, entry: Container) {
    return hasClearPath(pos, entry.front, this.colliders.filter(collider => collider.label !== entry.id));
  }

  /** Removes units from a stack. Without a quantity, removes the whole stack. */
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

  /** Moves the stacks that fit into the inventory and returns them. */
  takeAll(containerId: string, inv: Pick<Inventory, 'collect'>): Stack[] {
    const entry = this.entries.get(containerId);
    if (!entry) return [];
    // Clothing goes in first because the pockets make room for the rest.
    const order = [...entry.items].sort((a, b) => (ITEMS[b.id].containerSlots ?? 0) - (ITEMS[a.id].containerSlots ?? 0));
    const taken = order.filter(stack => inv.collect([stack]));
    entry.items = entry.items.filter(stack => !taken.includes(stack));
    return taken;
  }

  /** Stores all or nothing, merging identical stacks. */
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

  /** Data for the game save. */
  save(): SavedContainer[] {
    return this.state().map(({ id, items, searched, lock, locked }) => ({
      id, items, searched, ...(lock ? { lock, locked } : {}),
    }));
  }

  /** Copy of the full state, for inspection. */
  state(): Container[] {
    return [...this.entries.values()].map(entry => ({
      ...entry, front: { ...entry.front }, items: entry.items.map(stack => ({ ...stack })),
    }));
  }
}

export function containerPrompt({ label, items, locked, lock }: Container) {
  if (locked && lock) return `Unlock ${label} · ${KEY_TIER_NAMES[lock]}`;
  return items.length ? `Open ${label}` : `${label} (empty)`;
}
