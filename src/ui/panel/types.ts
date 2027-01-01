import type { Container } from '../../containers';
import type { Gender } from '../../entities';
import type { ContainerId, SlotRef } from '../../inventory';
import type { BodySlot, ItemCategory, ItemId, WeaponSlot } from '../../items';
import type { Pickup } from '../../pickups';
import type { StationKind } from '../../recipes';
import type { StationPoint, StationProp } from '../../stations';
import type { ItemSource, ItemTarget } from '../../transfer';
import type { UiIcon } from '../icons/ui-glyphs';

export type PanelTab = 'inventory' | 'crafting' | 'skills';

export interface PanelActions {
  transfer: (source: ItemSource, target: ItemTarget) => boolean;
  use: (id: ItemId, ref?: SlotRef) => void;
  stow: () => void;
  reload: () => void;
  assign: (index: number, id: ItemId | null) => void;
  dropOne: (ref: SlotRef) => void;
  split: (ref: SlotRef) => void;
  sort: () => void;
  pickup: (entry: Pickup) => void;
  search: (containerId: string) => void;
  takeAll: (containerId: string) => void;
  station: (kind: StationProp) => void;
  craft: (id: string) => void;
  gender: (gender: Gender) => void;
}

export interface GroundEntry { entry: Pickup; reachable: boolean }

export interface Tip { title: string; meta?: string; body?: string; lines?: string[]; hint?: string }
export interface MenuEntry { label: string; run: () => void; image?: string; icon?: UiIcon }

export interface SlotNode {
  source?: ItemSource;
  /** Destinations in order of preference. */
  targets?: ItemTarget[];
  tip?: Tip;
  click?: () => void;
  menu?: () => MenuEntry[];
}

export interface TileOptions extends SlotNode {
  key: string;
  label: string;
  image?: string;
  placeholder?: UiIcon;
  quantity?: number;
  className?: string;
  corner?: string;
}

export const BODY_ICONS: Record<BodySlot, UiIcon> = {
  head: 'head', face: 'face', torso: 'torso', vest: 'vest', waist: 'waist', pouch: 'pouch',
  legs: 'legs', feet: 'feet', backpack: 'backpack',
};
export const SECTIONS: BodySlot[][] = [
  ['head', 'face'], ['torso'], ['vest'], ['waist', 'pouch'], ['legs'], ['feet'], ['backpack'],
];
export const WEAPON_ICONS: Record<WeaponSlot, UiIcon> = { primary1: 'rifle', primary2: 'rifle', holster: 'gun' };
export const STATION_ICONS: Record<StationKind, UiIcon> = {
  hand: 'hand', workbench: 'bench', campfire: 'fire', drug_lab: 'flask', garden_plot: 'sprout',
};
export const SKILL_ICONS = {
  melee: 'blade', pistols: 'gun', rifles: 'rifle', woodcutting: 'axe', mining: 'pick', mechanics: 'wrench',
  electronics: 'chip', cooking: 'food', farming: 'sprout', medicine: 'cross', lockpicking: 'key', trading: 'coin',
  endurance: 'bolt',
} as const satisfies Record<string, UiIcon>;
export const ATTRIBUTE_NAMES = { FOR: 'Strength', AGI: 'Agility', VIT: 'Vitality', INT: 'Intelligence' } as const;
export const CATEGORY_NAMES = {
  weapon: 'Weapon', consumable: 'Consumable', material: 'Material', loot: 'Loot', clothing: 'Clothing',
} as const;
export const CATEGORY_ICONS: Record<ItemCategory | 'all', UiIcon> = {
  all: 'grid', weapon: 'blade', consumable: 'food', material: 'wrench', loot: 'coin', clothing: 'torso',
};
export const PANELS: Record<PanelTab, string> = { inventory: 'equipment-panel', crafting: 'recipe-panel', skills: 'skill-panel' };
export const TAB_ICONS: Record<PanelTab, UiIcon> = { inventory: 'backpack', crafting: 'craft', skills: 'star' };
export const GENDERS: readonly Gender[] = ['male', 'female'];
export const TABS = Object.keys(PANELS) as PanelTab[];

export type { Container, ContainerId, Pickup, StationKind };
