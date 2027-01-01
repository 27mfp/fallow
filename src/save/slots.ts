import type { ItemId } from '../items';
import { containersFor, createInitialInventory } from '../inventory/rules';
import type { SaveData, SaveMeta, SaveZone } from '../inventory/save';
import {
  FULL_VITALS, LEGACY_SAVE_KEY, SAVE_KEY, type Clothing, type Containers, type InventoryState,
} from '../inventory/types';

export const SLOT_IDS = [1, 2, 3] as const;
export type SlotId = (typeof SLOT_IDS)[number];
export const SESSION_KEY = 'fallow_session_v1';
export const DEFAULT_SEED = 1;

export type OutfitId = 'casual' | 'worker' | 'field';

export interface Outfit {
  id: OutfitId;
  name: string;
  description: string;
  clothing: Readonly<Clothing>;
}

export const OUTFITS: readonly Outfit[] = [
  {
    id: 'casual',
    name: 'Casual',
    description: 'T-shirt, jeans and a backpack. Light clothes with plenty of room.',
    clothing: { torso: 'tshirt', legs: 'jeans', backpack: 'backpack' },
  },
  {
    id: 'worker',
    name: 'Worker',
    description: 'Tactical jacket, jeans and a backpack. More pockets for a heavier start.',
    clothing: { torso: 'tactical_jacket', legs: 'jeans', backpack: 'backpack' },
  },
  {
    id: 'field',
    name: 'Field',
    description: 'Tactical jacket, police pants and a small bag. Many pockets, less bag space.',
    clothing: { torso: 'tactical_jacket', legs: 'police_pants', backpack: 'small_bag' },
  },
];

export const DEFAULT_OUTFIT: OutfitId = 'casual';

export interface SlotSummary {
  slot: SlotId;
  exists: boolean;
  seed?: number;
  zone?: SaveZone;
  raidNumber?: number;
  createdAt?: number;
  updatedAt?: number;
  equipped?: ItemId | null;
  items?: number;
}

export interface SaveSession {
  slot: SlotId;
}

export function slotKey(slot: SlotId) {
  return `fallow_slot_${slot}`;
}

function isSlotId(value: unknown): value is SlotId {
  return value === 1 || value === 2 || value === 3;
}

function parseSave(raw: string | null): Partial<SaveData> | null {
  if (!raw) return null;
  try {
    const parsed: unknown = JSON.parse(raw);
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed as Partial<SaveData> : null;
  } catch {
    return null;
  }
}

function readSlotRaw(slot: SlotId): Partial<SaveData> | null {
  try {
    return parseSave(localStorage.getItem(slotKey(slot)));
  } catch {
    return null;
  }
}

function finiteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function normalizeMeta(raw: Partial<SaveData>, fallbackCreatedAt: number): SaveMeta {
  const meta = raw.meta && typeof raw.meta === 'object' ? raw.meta : null;
  const createdAt = finiteNumber(meta?.createdAt) ? meta.createdAt : fallbackCreatedAt;
  const updatedAt = finiteNumber(meta?.updatedAt) ? meta.updatedAt : createdAt;
  const playTimeMs = finiteNumber(meta?.playTimeMs) ? meta.playTimeMs : undefined;
  return playTimeMs === undefined ? { createdAt, updatedAt } : { createdAt, updatedAt, playTimeMs };
}

function normalizeSave(raw: Partial<SaveData>, now: number): SaveData {
  const inventory = raw.inventory && typeof raw.inventory === 'object'
    ? raw.inventory
    : createInitialInventory() as InventoryState;
  return {
    inventory,
    pickups: Array.isArray(raw.pickups) ? raw.pickups : [],
    skills: typeof raw.skills === 'string' ? raw.skills : '',
    stations: raw.stations ?? {},
    accessories: Array.isArray(raw.accessories) ? raw.accessories : [],
    containers: Array.isArray(raw.containers) ? raw.containers : [],
    quests: raw.quests,
    market: raw.market,
    production: raw.production,
    meta: normalizeMeta(raw, now),
    seed: finiteNumber(raw.seed) ? raw.seed : DEFAULT_SEED,
    zone: raw.zone === 'raid' ? 'raid' : 'hub',
    raidNumber: finiteNumber(raw.raidNumber) ? raw.raidNumber : 0,
  };
}

function countItems(inventory: InventoryState | undefined) {
  if (!inventory || typeof inventory !== 'object') return 0;
  let count = 0;
  if (inventory.containers && typeof inventory.containers === 'object') {
    for (const cells of Object.values(inventory.containers)) {
      if (!Array.isArray(cells)) continue;
      for (const cell of cells) {
        if (cell && typeof cell.quantity === 'number' && cell.quantity > 0) count += cell.quantity;
      }
    }
  } else if (Array.isArray(inventory.stacks)) {
    for (const stack of inventory.stacks) {
      if (stack && typeof stack.quantity === 'number' && stack.quantity > 0) count += stack.quantity;
    }
  }
  if (inventory.clothing && typeof inventory.clothing === 'object') {
    count += Object.values(inventory.clothing).filter(Boolean).length;
  }
  return count;
}

export function createNewSave(seed: number, outfit: OutfitId = DEFAULT_OUTFIT): SaveData {
  const now = Date.now();
  const selected = OUTFITS.find(entry => entry.id === outfit) ?? OUTFITS[0];
  const clothing: Clothing = { ...selected.clothing };
  const containers = containersFor(clothing);
  containers.holster[0] = { id: 'knife', quantity: 1 };
  containers.safe[0] = { id: 'bandage', quantity: 1 };
  containers.safe[1] = { id: 'water_bottle', quantity: 1 };
  const inventory: InventoryState = {
    stacks: [],
    containers: containers as Containers,
    clothing,
    hotbar: ['knife', 'bandage', 'water_bottle'],
    equipped: 'knife',
    vitals: { ...FULL_VITALS },
    ammo: 0,
  };
  return {
    inventory,
    pickups: [],
    skills: '',
    stations: {},
    accessories: [],
    containers: [],
    meta: { createdAt: now, updatedAt: now },
    seed,
    zone: 'hub',
    raidNumber: 0,
  };
}

export function listSlots(): SlotSummary[] {
  return SLOT_IDS.map(slot => {
    const raw = readSlotRaw(slot);
    if (!raw) return { slot, exists: false };
    const now = Date.now();
    const meta = normalizeMeta(raw, now);
    return {
      slot,
      exists: true,
      seed: finiteNumber(raw.seed) ? raw.seed : DEFAULT_SEED,
      zone: raw.zone === 'raid' ? 'raid' : 'hub',
      raidNumber: finiteNumber(raw.raidNumber) ? raw.raidNumber : 0,
      createdAt: meta.createdAt,
      updatedAt: meta.updatedAt,
      equipped: raw.inventory?.equipped ?? null,
      items: countItems(raw.inventory),
    };
  });
}

export function slotExists(slot: SlotId) {
  return readSlotRaw(slot) !== null;
}

export function loadSlot(slot: SlotId): Partial<SaveData> | null {
  return readSlotRaw(slot);
}

export function saveSlot(slot: SlotId, data: SaveData): SaveData | null {
  try {
    const existing = readSlotRaw(slot);
    const now = Date.now();
    const meta: SaveMeta = {
      createdAt: data.meta?.createdAt ?? existing?.meta?.createdAt ?? now,
      updatedAt: now,
    };
    const playTimeMs = finiteNumber(data.meta?.playTimeMs) ? data.meta.playTimeMs : undefined;
    if (playTimeMs !== undefined) meta.playTimeMs = playTimeMs;
    const stored: SaveData = { ...data, meta };
    localStorage.setItem(slotKey(slot), JSON.stringify(stored));
    return stored;
  } catch {
    return null;
  }
}

export function deleteSlot(slot: SlotId) {
  try {
    localStorage.removeItem(slotKey(slot));
  } catch {
    // Storage may be unavailable.
  }
}

export function latestSlot(): SlotId | null {
  const existing = listSlots().filter(entry => entry.exists);
  if (!existing.length) return null;
  existing.sort((a, b) => (b.updatedAt ?? 0) - (a.updatedAt ?? 0) || b.slot - a.slot);
  return existing[0].slot;
}

/**
 * Copies an old single-file save into slot 1 when no slot has a save yet.
 * The old key is kept so older builds can still read it.
 */
export function migrateLegacySave(): SlotId | null {
  try {
    const newKeyRaw = localStorage.getItem(SAVE_KEY);
    const oldKeyRaw = localStorage.getItem(LEGACY_SAVE_KEY);
    const raw = newKeyRaw ?? oldKeyRaw;
    if (!raw) return null;
    if (!newKeyRaw && oldKeyRaw) localStorage.setItem(SAVE_KEY, oldKeyRaw);
    if (SLOT_IDS.some(slot => readSlotRaw(slot) !== null)) return null;
    const parsed = parseSave(raw);
    if (!parsed) return null;
    const now = Date.now();
    saveSlot(1, normalizeSave(parsed, now));
    return 1;
  } catch {
    return null;
  }
}

export function loadSession(): SaveSession | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SaveSession>;
    return isSlotId(parsed.slot) ? { slot: parsed.slot } : null;
  } catch {
    return null;
  }
}

export function saveSession(slot: SlotId) {
  try {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({ slot } satisfies SaveSession));
  } catch {
    // The session falls back to the menu when storage is unavailable.
  }
}

export function clearSession() {
  try {
    sessionStorage.removeItem(SESSION_KEY);
  } catch {
    // Storage may be unavailable.
  }
}
