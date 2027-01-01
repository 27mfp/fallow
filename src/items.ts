export type ItemCategory = 'weapon' | 'consumable' | 'material' | 'loot' | 'clothing';

// The order decides where loot goes first.
export const BODY_SLOTS = {
  torso: 'Torso', legs: 'Legs', vest: 'Vest / Rig', pouch: 'Pouch', backpack: 'Backpack',
  head: 'Head', face: 'Face', waist: 'Waist', feet: 'Feet',
} as const;
export type BodySlot = keyof typeof BODY_SLOTS;

export const WEAPON_SLOTS = { primary1: 'Primary 1', primary2: 'Primary 2', holster: 'Holster' } as const;
export type WeaponSlot = keyof typeof WEAPON_SLOTS;

export type WeaponDef =
  | { kind: 'melee'; damage: number; range: number; cooldown: number; arcDeg: number }
  | { kind: 'ranged'; damage: number; range: number; cooldown: number; ammoCost: number; pellets?: number };

export interface ItemDef {
  id: ItemId;
  name: string;
  category: ItemCategory;
  model: string;
  weight: number;
  maxStack: number;
  description: string;
  equipSlot?: BodySlot;
  containerSlots?: number;
  damageReduction?: number;
  /** Max extra weight, in kg. */
  carryBonus?: number;
  /** Fraction added to walk speed. */
  speedBonus?: number;
  weapon?: WeaponDef;
  /** Short weapon that fits in the holster. */
  sidearm?: true;
  consume?: { hp?: number; hunger?: number; thirst?: number; energy?: number };
}

const CATALOG = {
  knife: ['Combat knife', 'weapon', 0.35, 1, 'Short blade for quick strikes.', { weapon: { kind: 'melee', damage: 32, range: 1.8, cooldown: 0.48, arcDeg: 100 }, sidearm: true }],
  melee_axe: ['Axe', 'weapon', 1.6, 1, 'Heavy swing with a wide arc.', { weapon: { kind: 'melee', damage: 55, range: 2.15, cooldown: 0.75, arcDeg: 115 } }],
  pistol: ['9 mm pistol', 'weapon', 0.85, 1, 'Light weapon for close range.', { weapon: { kind: 'ranged', damage: 34, range: 17, cooldown: 0.38, ammoCost: 1 }, sidearm: true }],
  rifle: ['Assault rifle', 'weapon', 3.4, 1, 'Firearm with longer range.', { weapon: { kind: 'ranged', damage: 42, range: 26, cooldown: 0.23, ammoCost: 1 } }],
  shotgun: ['Shotgun', 'weapon', 3.2, 1, 'Five pellets in a short cone.', { weapon: { kind: 'ranged', damage: 17, range: 11, cooldown: 0.8, ammoCost: 1, pellets: 5 } }],
  medkit: ['First aid kit', 'consumable', 0.8, 3, 'Restores up to 60 health.', { consume: { hp: 60 } }],
  bandage: ['Bandage', 'consumable', 0.12, 8, 'Restores up to 25 health.', { consume: { hp: 25 } }],
  food_can: ['Canned food', 'consumable', 0.38, 6, 'Restores 30 hunger.', { consume: { hunger: 30 } }],
  water_bottle: ['Water bottle', 'consumable', 0.55, 6, 'Restores 38 thirst.', { consume: { thirst: 38 } }],
  cooked_meal: ['Cooked meal', 'consumable', 0.5, 4, 'Restores 48 hunger and 12 energy.', { consume: { hunger: 48, energy: 12 } }],
  wood_planks: ['Wood planks', 'material', 0.75, 12, 'Wood for building and repairs.'],
  nails_box: ['Box of nails', 'material', 0.18, 8, 'Fasteners for woodwork.'],
  duct_tape: ['Duct tape', 'material', 0.16, 8, 'Reinforced tape for small repairs.'],
  cloth_rags: ['Cloth rags', 'material', 0.08, 12, 'Reusable fabric scraps.'],
  rope: ['Rope', 'material', 0.42, 6, 'Thick rope for tying down cargo.'],
  wire_spool: ['Wire spool', 'material', 0.38, 8, 'Wire for electrical connections.'],
  circuit_board: ['Circuit board', 'material', 0.12, 8, 'Salvaged electronic components.'],
  steel_pipe: ['Steel pipe', 'material', 0.95, 6, 'Sturdy piece for metalwork.'],
  gunpowder: ['Gunpowder', 'material', 0.22, 8, 'Charge for making ammo.'],
  alcohol_bottle: ['Alcohol bottle', 'material', 0.48, 6, 'Alcohol for disinfecting supplies.'],
  seeds_pack: ['Seed pack', 'material', 0.04, 12, 'Seeds for the garden plot.'],
  hammer: ['Hammer', 'material', 0.66, 1, 'Tool for workbench jobs.'],
  wrench: ['Wrench', 'material', 0.52, 1, 'Tool for mechanical work.'],
  scrap_parts: ['Scrap', 'material', 0.35, 12, 'Salvaged metal parts.'],
  ammo_box: ['Ammo box', 'material', 0.32, 8, 'Use or press R to open for 12 universal rounds.'],
  battery: ['Battery', 'material', 4.2, 2, 'Salvaged car battery.'],
  fuel_can: ['Fuel can', 'material', 3.6, 2, 'Fuel for engines and generators.'],
  tire: ['Tire', 'material', 5.4, 2, 'Spare tire for a vehicle.'],
  gpu: ['Graphics card', 'loot', 1.15, 2, 'Valuable part for a crypto rig.'],
  laptop: ['Laptop', 'loot', 1.7, 1, 'Salvaged computer equipment.'],
  crypto_coin: ['Crypto coin', 'loot', 0.02, 25, 'Token you can trade on the Black Market.'],
  drug_plant: ['Herb', 'loot', 0.2, 8, 'Raw herb for processing in the lab.'],
  drug_pack: ['Drug pack', 'loot', 0.25, 8, 'Goods for the Black Market.'],
  book: ['Book', 'loot', 0.42, 4, 'Technical reading for the hideout.'],
  key: ['Key', 'loot', 0.03, 6, 'Salvaged metal key.'],
  green_key: ['Green Key', 'loot', 0.05, 5, 'Opens a building safe.'],
  purple_key: ['Purple Key', 'loot', 0.05, 3, 'Opens a special room.'],
  legendary_key: ['Legendary Key', 'loot', 0.05, 1, 'Opens the inner vault of a special room.'],
  flashlight: ['Flashlight', 'loot', 0.31, 2, 'Portable flashlight.'],
  tshirt: ['T-shirt', 'clothing', 0.18, 1, 'Light shirt with two pockets.', { equipSlot: 'torso', containerSlots: 2 }],
  tactical_jacket: ['Tactical jacket', 'clothing', 0.9, 1, 'Reinforced jacket with six pockets.', { equipSlot: 'torso', containerSlots: 6 }],
  jeans: ['Jeans', 'clothing', 0.6, 1, 'Durable jeans with four pockets.', { equipSlot: 'legs', containerSlots: 4 }],
  police_pants: ['Police pants', 'clothing', 0.8, 1, 'Duty pants with eight pockets.', { equipSlot: 'legs', containerSlots: 8 }],
  tactical_pouch: ['Tactical pouch', 'clothing', 0.2, 1, 'Belt pouch with three slots.', { equipSlot: 'pouch', containerSlots: 3 }],
  chest_rig: ['Chest rig', 'clothing', 0.75, 1, 'Chest rig with eight slots.', { equipSlot: 'vest', containerSlots: 8 }],
  armor_vest: ['Ballistic vest', 'clothing', 2.8, 1, 'Reduces incoming damage by 30% and gives six slots.', { equipSlot: 'vest', containerSlots: 6, damageReduction: 0.3 }],
  small_bag: ['Small bag', 'clothing', 0.6, 1, 'Light bag with eight slots.', { equipSlot: 'backpack', containerSlots: 8 }],
  backpack: ['Backpack', 'clothing', 1.1, 1, 'Backpack with 16 slots.', { equipSlot: 'backpack', containerSlots: 16 }],
  large_backpack: ['Large bag', 'clothing', 1.8, 1, 'Cargo bag with 24 slots.', { equipSlot: 'backpack', containerSlots: 24 }],
  boots: ['Combat boots', 'clothing', 1.2, 1, 'Tall leather boots that protect the legs.', { equipSlot: 'feet', damageReduction: 0.05 }],
  sneakers: ['Sneakers', 'clothing', 0.5, 1, 'Light shoes that speed up walking.', { equipSlot: 'feet', speedBonus: 0.08 }],
  belt: ['Belt', 'clothing', 0.25, 1, 'Sturdy belt that helps carry more weight.', { equipSlot: 'waist', carryBonus: 3 }],
  beanie: ['Beanie', 'clothing', 0.1, 1, 'Knit beanie for cold nights.', { equipSlot: 'head' }],
  cap: ['Cap', 'clothing', 0.12, 1, 'Baseball cap with a curved brim.', { equipSlot: 'head' }],
  boonie_hat: ['Boonie hat', 'clothing', 0.15, 1, 'Field hat with a wide brim.', { equipSlot: 'head' }],
  sunglasses: ['Sunglasses', 'clothing', 0.04, 1, 'Dark glasses with a light frame.', { equipSlot: 'face' }],
  balaclava: ['Balaclava', 'clothing', 0.1, 1, 'Knit mask that covers the face.', { equipSlot: 'face' }],
  wooden_bat: ['Wooden bat', 'weapon', 1.1, 1, 'Medium-range bat.', { weapon: { kind: 'melee', damage: 38, range: 2.1, cooldown: 0.62, arcDeg: 110 } }],
  barbed_bat: ['Barbed wire bat', 'weapon', 1.35, 1, 'Reinforced bat for close combat.', { weapon: { kind: 'melee', damage: 48, range: 2.15, cooldown: 0.68, arcDeg: 115 } }],
  barbed_wire: ['Barbed wire', 'material', 0.42, 8, 'Wire for reinforcing gear.'],
  lockpick_set: ['Lockpick set', 'loot', 0.18, 1, 'Tools for locks.'],
  blueprint: ['Blueprint', 'loot', 0.06, 3, 'Unlocks recipes that need a blueprint.'],
  weapon_scope: ['Scope', 'loot', 0.35, 1, 'Weapon mod for firearms. Longer range and tighter spread.'],
  weapon_silencer: ['Silencer', 'loot', 0.4, 1, 'Weapon mod for firearms. Shots attract fewer zombies.'],
  molotov: ['Molotov', 'loot', 0.55, 3, 'Incendiary throwable.'],
  barrel: ['Barrel', 'material', 2.8, 1, 'Reusable container for hideout builds.'],
  water_collector: ['Water collector', 'loot', 3.2, 1, 'Water collector built at the workbench.'],
  generator: ['Generator', 'loot', 7.5, 1, 'Generator built at the workbench.'],
} satisfies Record<string, [string, ItemCategory, number, number, string, (Pick<ItemDef, 'weapon' | 'sidearm' | 'consume' | 'equipSlot' | 'containerSlots' | 'damageReduction' | 'carryBonus' | 'speedBonus'>)?]>;

export type ItemId = keyof typeof CATALOG;
export const ITEM_IDS = Object.keys(CATALOG) as ItemId[];
export const ITEMS = Object.fromEntries(ITEM_IDS.map(id => {
  const [name, category, weight, maxStack, description, effects] = CATALOG[id];
  const model = id === 'green_key' || id === 'purple_key' || id === 'legendary_key' ? 'key' : id;
  return [id, { id, name, category, model, weight, maxStack, description, ...effects } satisfies ItemDef];
})) as Record<ItemId, ItemDef>;

/** Accessories whose .glb may not exist yet. Without a model, they use the SVG icon and do not appear on the map. */
export const ACCESSORY_IDS = [
  'boots', 'sneakers', 'belt', 'beanie', 'cap', 'boonie_hat', 'sunglasses', 'balaclava',
] as const satisfies readonly ItemId[];

export const AMMO_PER_BOX = 12;

export function isItemId(value: unknown): value is ItemId {
  return typeof value === 'string' && Object.hasOwn(ITEMS, value);
}
