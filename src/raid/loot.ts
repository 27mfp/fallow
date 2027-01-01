import type { Stack } from '../inventory';
import type { ItemId } from '../items';
import { randInt, rngFor, type Random } from './rng';

export type KeyTier = 'green' | 'purple' | 'legendary';

export const KEY_TIERS: readonly KeyTier[] = ['green', 'purple', 'legendary'];

export const KEY_ITEMS: Record<KeyTier, ItemId> = {
  green: 'green_key',
  purple: 'purple_key',
  legendary: 'legendary_key',
};

export const KEY_TIER_NAMES: Record<KeyTier, string> = {
  green: 'Green Key',
  purple: 'Purple Key',
  legendary: 'Legendary Key',
};

export type BuildingRole = 'grocery' | 'pharmacy' | 'hardware' | 'gun_shop' | 'house';

export const BUILDING_ROLES: readonly BuildingRole[] = ['grocery', 'pharmacy', 'hardware', 'gun_shop', 'house'];

export const ROLE_NAMES: Record<BuildingRole, string> = {
  grocery: 'Grocery Store',
  pharmacy: 'Pharmacy',
  hardware: 'Hardware Store',
  gun_shop: 'Gun Shop',
  house: 'House',
};

export type LootArea = 'main' | 'safe' | 'special' | 'vault';

interface LootEntry {
  id: ItemId;
  /** Chance from 0 to 1 that this item appears in a container. */
  chance: number;
  min: number;
  max: number;
}

interface AreaProfile {
  items: readonly LootEntry[];
  keys: Partial<Record<KeyTier, number>>;
}

export interface BuildingProfile {
  role: BuildingRole;
  label: string;
  main: AreaProfile;
  safe: AreaProfile;
  special: AreaProfile;
  vault: AreaProfile;
}

/** Percentages are per container roll; locked areas roll from better tables. */
export const BUILDING_PROFILES: Record<BuildingRole, BuildingProfile> = {
  grocery: {
    role: 'grocery', label: ROLE_NAMES.grocery,
    main: {
      items: [
        { id: 'food_can', chance: 0.62, min: 1, max: 3 }, { id: 'water_bottle', chance: 0.55, min: 1, max: 2 },
        { id: 'cloth_rags', chance: 0.35, min: 1, max: 3 }, { id: 'duct_tape', chance: 0.22, min: 1, max: 1 },
        { id: 'seeds_pack', chance: 0.2, min: 1, max: 2 }, { id: 'cooked_meal', chance: 0.14, min: 1, max: 1 },
      ],
      keys: { green: 0.08, purple: 0.02, legendary: 0.004 },
    },
    safe: {
      items: [
        { id: 'crypto_coin', chance: 0.75, min: 2, max: 6 }, { id: 'ammo_box', chance: 0.35, min: 1, max: 1 },
        { id: 'circuit_board', chance: 0.3, min: 1, max: 2 }, { id: 'cooked_meal', chance: 0.25, min: 1, max: 2 },
      ],
      keys: { green: 0.12, purple: 0.06, legendary: 0.01 },
    },
    special: {
      items: [
        { id: 'food_can', chance: 0.6, min: 2, max: 4 }, { id: 'water_bottle', chance: 0.55, min: 2, max: 3 },
        { id: 'medkit', chance: 0.3, min: 1, max: 1 }, { id: 'blueprint', chance: 0.15, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.1, legendary: 0.03 },
    },
    vault: {
      items: [
        { id: 'crypto_coin', chance: 0.9, min: 5, max: 12 }, { id: 'gpu', chance: 0.35, min: 1, max: 1 },
        { id: 'blueprint', chance: 0.35, min: 1, max: 1 }, { id: 'laptop', chance: 0.25, min: 1, max: 1 },
      ],
      keys: { green: 0.15, purple: 0.15, legendary: 0.12 },
    },
  },
  pharmacy: {
    role: 'pharmacy', label: ROLE_NAMES.pharmacy,
    main: {
      items: [
        { id: 'bandage', chance: 0.7, min: 1, max: 3 }, { id: 'alcohol_bottle', chance: 0.45, min: 1, max: 2 },
        { id: 'cloth_rags', chance: 0.3, min: 1, max: 2 }, { id: 'medkit', chance: 0.16, min: 1, max: 1 },
      ],
      keys: { green: 0.08, purple: 0.02, legendary: 0.004 },
    },
    safe: {
      items: [
        { id: 'medkit', chance: 0.55, min: 1, max: 2 }, { id: 'crypto_coin', chance: 0.5, min: 2, max: 5 },
        { id: 'book', chance: 0.25, min: 1, max: 1 }, { id: 'blueprint', chance: 0.15, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.06, legendary: 0.01 },
    },
    special: {
      items: [
        { id: 'medkit', chance: 0.7, min: 1, max: 2 }, { id: 'bandage', chance: 0.6, min: 2, max: 4 },
        { id: 'alcohol_bottle', chance: 0.4, min: 1, max: 2 }, { id: 'book', chance: 0.25, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.1, legendary: 0.03 },
    },
    vault: {
      items: [
        { id: 'medkit', chance: 0.85, min: 2, max: 3 }, { id: 'blueprint', chance: 0.4, min: 1, max: 1 },
        { id: 'crypto_coin', chance: 0.6, min: 4, max: 10 }, { id: 'gpu', chance: 0.2, min: 1, max: 1 },
      ],
      keys: { green: 0.15, purple: 0.15, legendary: 0.12 },
    },
  },
  hardware: {
    role: 'hardware', label: ROLE_NAMES.hardware,
    main: {
      items: [
        { id: 'wood_planks', chance: 0.55, min: 2, max: 5 }, { id: 'nails_box', chance: 0.5, min: 1, max: 3 },
        { id: 'duct_tape', chance: 0.4, min: 1, max: 2 }, { id: 'scrap_parts', chance: 0.4, min: 2, max: 4 },
        { id: 'steel_pipe', chance: 0.25, min: 1, max: 2 }, { id: 'wire_spool', chance: 0.22, min: 1, max: 2 },
        { id: 'hammer', chance: 0.12, min: 1, max: 1 }, { id: 'wrench', chance: 0.1, min: 1, max: 1 },
      ],
      keys: { green: 0.08, purple: 0.02, legendary: 0.004 },
    },
    safe: {
      items: [
        { id: 'circuit_board', chance: 0.5, min: 1, max: 2 }, { id: 'battery', chance: 0.35, min: 1, max: 1 },
        { id: 'crypto_coin', chance: 0.5, min: 2, max: 5 }, { id: 'blueprint', chance: 0.15, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.06, legendary: 0.01 },
    },
    special: {
      items: [
        { id: 'steel_pipe', chance: 0.6, min: 2, max: 3 }, { id: 'scrap_parts', chance: 0.6, min: 3, max: 5 },
        { id: 'circuit_board', chance: 0.4, min: 1, max: 2 }, { id: 'fuel_can', chance: 0.25, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.1, legendary: 0.03 },
    },
    vault: {
      items: [
        { id: 'gpu', chance: 0.45, min: 1, max: 1 }, { id: 'blueprint', chance: 0.4, min: 1, max: 1 },
        { id: 'battery', chance: 0.4, min: 1, max: 1 }, { id: 'crypto_coin', chance: 0.7, min: 5, max: 12 },
      ],
      keys: { green: 0.15, purple: 0.15, legendary: 0.12 },
    },
  },
  gun_shop: {
    role: 'gun_shop', label: ROLE_NAMES.gun_shop,
    main: {
      items: [
        { id: 'ammo_box', chance: 0.55, min: 1, max: 2 }, { id: 'gunpowder', chance: 0.35, min: 1, max: 2 },
        { id: 'scrap_parts', chance: 0.3, min: 1, max: 3 }, { id: 'knife', chance: 0.15, min: 1, max: 1 },
        { id: 'weapon_scope', chance: 0.12, min: 1, max: 1 }, { id: 'weapon_silencer', chance: 0.08, min: 1, max: 1 },
      ],
      keys: { green: 0.08, purple: 0.02, legendary: 0.004 },
    },
    safe: {
      items: [
        { id: 'ammo_box', chance: 0.75, min: 1, max: 2 }, { id: 'pistol', chance: 0.25, min: 1, max: 1 },
        { id: 'crypto_coin', chance: 0.5, min: 2, max: 6 }, { id: 'weapon_scope', chance: 0.25, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.06, legendary: 0.01 },
    },
    special: {
      items: [
        { id: 'ammo_box', chance: 0.7, min: 2, max: 3 }, { id: 'shotgun', chance: 0.22, min: 1, max: 1 },
        { id: 'weapon_silencer', chance: 0.3, min: 1, max: 1 }, { id: 'armor_vest', chance: 0.16, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.1, legendary: 0.03 },
    },
    vault: {
      items: [
        { id: 'rifle', chance: 0.35, min: 1, max: 1 }, { id: 'blueprint', chance: 0.4, min: 1, max: 1 },
        { id: 'ammo_box', chance: 0.85, min: 2, max: 4 }, { id: 'crypto_coin', chance: 0.6, min: 5, max: 12 },
      ],
      keys: { green: 0.15, purple: 0.15, legendary: 0.12 },
    },
  },
  house: {
    role: 'house', label: ROLE_NAMES.house,
    main: {
      items: [
        { id: 'food_can', chance: 0.4, min: 1, max: 2 }, { id: 'water_bottle', chance: 0.35, min: 1, max: 2 },
        { id: 'cloth_rags', chance: 0.45, min: 1, max: 3 }, { id: 'tshirt', chance: 0.14, min: 1, max: 1 },
        { id: 'jeans', chance: 0.12, min: 1, max: 1 }, { id: 'bandage', chance: 0.25, min: 1, max: 2 },
        { id: 'book', chance: 0.12, min: 1, max: 1 },
      ],
      keys: { green: 0.08, purple: 0.02, legendary: 0.004 },
    },
    safe: {
      items: [
        { id: 'crypto_coin', chance: 0.55, min: 2, max: 5 }, { id: 'bandage', chance: 0.35, min: 1, max: 2 },
        { id: 'battery', chance: 0.2, min: 1, max: 1 }, { id: 'key', chance: 0.2, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.06, legendary: 0.01 },
    },
    special: {
      items: [
        { id: 'medkit', chance: 0.35, min: 1, max: 1 }, { id: 'cooked_meal', chance: 0.35, min: 1, max: 1 },
        { id: 'small_bag', chance: 0.2, min: 1, max: 1 }, { id: 'blueprint', chance: 0.12, min: 1, max: 1 },
      ],
      keys: { green: 0.12, purple: 0.1, legendary: 0.03 },
    },
    vault: {
      items: [
        { id: 'gpu', chance: 0.3, min: 1, max: 1 }, { id: 'laptop', chance: 0.3, min: 1, max: 1 },
        { id: 'blueprint', chance: 0.35, min: 1, max: 1 }, { id: 'crypto_coin', chance: 0.65, min: 4, max: 10 },
      ],
      keys: { green: 0.15, purple: 0.15, legendary: 0.12 },
    },
  },
};

function rollArea(area: AreaProfile, rng: Random): Stack[] {
  const stacks: Stack[] = [];
  for (const entry of area.items) {
    if (rng() < entry.chance) stacks.push({ id: entry.id, quantity: randInt(rng, entry.min, entry.max) });
  }
  for (const tier of KEY_TIERS) {
    const chance = area.keys[tier] ?? 0;
    if (chance > 0 && rng() < chance) {
      const id = KEY_ITEMS[tier];
      stacks.push({ id, quantity: 1 });
    }
  }
  return stacks;
}

/** Roll one container's contents from the building profile and area. */
export function rollContainerLoot(
  role: BuildingRole, area: LootArea, seed: number, raidNumber: number, containerId: string,
): Stack[] {
  const rng = rngFor(seed, 'loot', raidNumber, containerId);
  const stacks = rollArea(BUILDING_PROFILES[role][area], rng);
  return stacks;
}

/** Roll a map pickup's contents: mostly small items and occasional keys. */
export function rollPickupLoot(role: BuildingRole, seed: number, raidNumber: number, index: number): Stack[] {
  const rng = rngFor(seed, 'pickup', raidNumber, index, role);
  const profile = BUILDING_PROFILES[role];
  const stacks = rollArea({ items: profile.main.items.slice(0, 4), keys: { green: 0.07, purple: 0.02, legendary: 0.005 } }, rng);
  if (!stacks.length) {
    const fallback = profile.main.items[0]?.id ?? 'food_can';
    stacks.push({ id: fallback, quantity: 1 });
  }
  return stacks;
}
