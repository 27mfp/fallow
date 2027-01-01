import type { Gender } from '../entities';
import type { ItemId } from '../items';
import { GENDER_KEY, SAVE_KEY, type InventoryState } from './types';

export interface SaveData {
  inventory: InventoryState;
  pickups: unknown[];
  skills: string;
  stations: unknown;
  accessories: ItemId[];
  containers: unknown[];
  quests?: unknown;
  market?: unknown;
  production?: unknown;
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
