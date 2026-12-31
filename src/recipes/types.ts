import type { ItemId } from '../items';
import type { SkillId, SkillXpEvent } from '../skills';

export const STATION_NAMES = {
  hand: 'À mão',
  workbench: 'Bancada',
  campfire: 'Fogueira',
  drug_lab: 'Laboratório',
  garden_plot: 'Horta',
} as const;

export type StationKind = keyof typeof STATION_NAMES;

export interface ItemQuantity<Id extends string = string> {
  itemId: Id;
  qty: number;
}

export type RecipeCategory =
  | 'arma'
  | 'mod'
  | 'vestuario'
  | 'medicina'
  | 'cozinha'
  | 'material'
  | 'estacao'
  | 'economia';

export interface UpgradeTarget {
  station: string;
  stage: string;
}

export interface CraftRecipe {
  id: string;
  name: string;
  description: string;
  station: StationKind;
  category?: RecipeCategory;
  upgradeTarget?: UpgradeTarget;
  ingredients: readonly ItemQuantity<ItemId>[];
  tools?: readonly ItemId[];
  output: ItemQuantity<RecipeOutputId>;
  skill: SkillId;
  minSkillLevel: number;
  xpReward: number;
  craftTimeSec: number;
  blueprintRequired?: boolean;
}

type RecipeOutputId = ItemId | 'gpu_rig' | 'drug_lab' | 'workbench' | 'garden_plot';

export function item<Id extends RecipeOutputId>(itemId: Id, qty = 1): ItemQuantity<Id> {
  return { itemId, qty };
}

export type InventoryCount = (itemId: string) => number;
export type UnlockedBlueprints = ReadonlySet<string> | readonly string[];

export interface CraftCheck {
  ok: boolean;
  missingIngredients: ItemQuantity[];
  missingTools: string[];
  missingSkill?: { skillId: SkillId; current: number; required: number };
  missingBlueprint?: boolean;
}

export interface InventoryAdapter {
  count: InventoryCount;
  /**
   * Aplica o consumo e a entrega em conjunto. Verifica as ferramentas e a capacidade
   * no momento da operação. Em caso de recusa, devolve false sem alterar o inventário.
   * Se um item for também ferramenta, preserva uma unidade além das unidades a consumir.
   */
  exchange(ingredients: readonly ItemQuantity[], output: ItemQuantity, tools: readonly string[]): boolean;
}

export type CraftResult =
  | { ok: false; check: CraftCheck; inventoryRejected?: true }
  | { ok: true; output: ItemQuantity; events: SkillXpEvent[] };
