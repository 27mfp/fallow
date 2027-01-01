import { BODY_SLOTS, WEAPON_SLOTS, type BodySlot, type ItemId, type WeaponSlot } from '../items';
import type { Gender } from '../entities';
import type { ItemQuantity } from '../recipes';
import type { WeaponModId } from '../weaponMods';

export interface Stack { id: ItemId; quantity: number }
export interface Vitals { hp: number; stamina: number; hunger: number; thirst: number; energy: number }
export type ContainerId = BodySlot | 'safe' | WeaponSlot;
export interface SlotRef { container: ContainerId; index: number }
export type Cells = (Stack | null)[];
export type Containers = Record<ContainerId, Cells>;
export type Clothing = Partial<Record<BodySlot, ItemId>>;

export const BODY = Object.keys(BODY_SLOTS) as BodySlot[];
export const WEAPONS = Object.keys(WEAPON_SLOTS) as WeaponSlot[];
export const STORAGE: ContainerId[] = [...BODY, 'safe'];
export const CONTAINERS: ContainerId[] = [...STORAGE, ...WEAPONS];
export const HOTBAR_SIZE = 6;
/** Clothing assigned to saves from before clothing existed. */
export const LEGACY_CLOTHING: Clothing = { torso: 'tshirt', legs: 'jeans' };
export const FULL_VITALS: Vitals = { hp: 100, stamina: 100, hunger: 100, thirst: 100, energy: 100 };
export const SAVE_KEY = 'fallow_save_v1';
export const GENDER_KEY = 'fallow_gender_v1';
/** Old keys kept for reading saves made before the game was renamed to Fallow. */
export const LEGACY_SAVE_KEY = 'zona_morta_save_v1';
export const LEGACY_GENDER_KEY = 'zona_morta_gender_v1';

export interface InventoryState {
  stacks: Stack[];
  containers: Containers;
  clothing: Clothing;
  hotbar: (ItemId | null)[];
  equipped: ItemId | null;
  vitals: Vitals;
  ammo: number;
  weaponMods?: Partial<Record<ItemId, WeaponModId[]>>;
}

export type { Gender, ItemQuantity };
