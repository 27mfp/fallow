import type { Gender } from '../entities';
import type { ItemId } from '../items';
import { GENDER_KEY, LEGACY_GENDER_KEY, LEGACY_SAVE_KEY, SAVE_KEY, type InventoryState } from './types';

export type SaveZone = 'hub' | 'raid';

export interface SaveMeta {
  createdAt: number;
  updatedAt: number;
  playTimeMs?: number;
}

export interface SaveData {
  inventory: InventoryState;
  pickups?: unknown[];
  skills: string;
  stations: unknown;
  accessories: ItemId[];
  containers?: unknown[];
  quests?: unknown;
  market?: unknown;
  production?: unknown;
  meta?: SaveMeta;
  seed?: number;
  zone?: SaveZone;
  raidNumber?: number;
  unlockedDoors?: string[];
  raidElapsed?: number;
}

export function loadSave(): Partial<SaveData> {
  if (location.hash.startsWith('#debug')) return {};
  try {
    return JSON.parse(localStorage.getItem(SAVE_KEY) ?? localStorage.getItem(LEGACY_SAVE_KEY) ?? '{}') ?? {};
  } catch {
    return {};
  }
}

export function saveGame(data: SaveData) {
  if (location.hash.startsWith('#debug')) return;
  try {
    localStorage.setItem(SAVE_KEY, JSON.stringify(data));
  } catch {
    // The game continues if storage is unavailable.
  }
}

export function resetSave() {
  if (location.hash.startsWith('#debug')) return;
  try {
    localStorage.removeItem(SAVE_KEY);
    localStorage.removeItem(LEGACY_SAVE_KEY);
  } catch {
    // Storage may be unavailable.
  }
}

/** Player preference, saved separately from progress. */
export function loadGender(): Gender {
  if (location.hash.startsWith('#debug')) return 'male';
  try {
    return (localStorage.getItem(GENDER_KEY) ?? localStorage.getItem(LEGACY_GENDER_KEY)) === 'female' ? 'female' : 'male';
  } catch {
    return 'male';
  }
}

export function saveGender(gender: Gender) {
  if (location.hash.startsWith('#debug')) return;
  try {
    localStorage.setItem(GENDER_KEY, gender);
  } catch {
    // The choice is kept until the end of the session.
  }
}
