import { type ItemId, type WeaponDef } from './items';

export type WeaponModId = 'weapon_scope' | 'weapon_silencer';

export const WEAPON_MOD_INFO: Record<WeaponModId, { name: string; effect: string }> = {
  weapon_scope: { name: 'Scope', effect: 'Longer range and tighter spread' },
  weapon_silencer: { name: 'Silencer', effect: 'Shots attract fewer zombies' },
};

const SCOPE_RANGE_MULTIPLIER = 1.2;
const SCOPE_SPREAD_MULTIPLIER = 0.65;
const SILENCER_NOISE_MULTIPLIER = 0.5;

const BASE_SPREAD: Partial<Record<ItemId, number>> = { pistol: 0.035, rifle: 0.02, shotgun: 0.055 };
const GUNSHOT_NOISE: Partial<Record<ItemId, number>> = { pistol: 18, rifle: 28, shotgun: 22 };
const DEFAULT_SPREAD = 0.03;
const DEFAULT_NOISE = 18;

export function isWeaponMod(value: unknown): value is WeaponModId {
  return value === 'weapon_scope' || value === 'weapon_silencer';
}

/** Read saved mods and keep only valid, unique mod ids. */
export function normalizeWeaponMods(value: unknown): WeaponModId[] {
  if (!Array.isArray(value)) return [];
  const mods: WeaponModId[] = [];
  for (const entry of value) {
    if (isWeaponMod(entry) && !mods.includes(entry)) mods.push(entry);
  }
  return mods;
}

export function effectiveRange(weapon: WeaponDef, mods: readonly WeaponModId[]): number {
  if (weapon.kind !== 'ranged' || !mods.includes('weapon_scope')) return weapon.range;
  return weapon.range * SCOPE_RANGE_MULTIPLIER;
}

export function shotSpread(id: ItemId, weapon: WeaponDef, mods: readonly WeaponModId[]): number {
  if (weapon.kind !== 'ranged') return 0;
  const base = BASE_SPREAD[id] ?? DEFAULT_SPREAD;
  return base * (mods.includes('weapon_scope') ? SCOPE_SPREAD_MULTIPLIER : 1);
}

export function gunshotNoise(id: ItemId, mods: readonly WeaponModId[]): number {
  const base = GUNSHOT_NOISE[id] ?? DEFAULT_NOISE;
  return base * (mods.includes('weapon_silencer') ? SILENCER_NOISE_MULTIPLIER : 1);
}
