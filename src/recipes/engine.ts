import type { ItemId } from '../items';
import { gainSkillXp, type SkillsState } from '../skills';
import { RECIPES } from './catalog';
import type {
  CraftCheck, CraftRecipe, CraftResult, InventoryAdapter, InventoryCount, ItemQuantity, StationKind, UnlockedBlueprints,
} from './types';
import { item } from './types';

function ingredientTotals(recipe: CraftRecipe): Map<ItemId, number> {
  const totals = new Map<ItemId, number>();
  for (const { itemId, qty } of recipe.ingredients) {
    totals.set(itemId, (totals.get(itemId) ?? 0) + qty);
  }
  return totals;
}

/** Os projetos desbloqueados são identificados pelo ID da receita. */
export function canCraft(
  recipe: CraftRecipe,
  inventoryCount: InventoryCount,
  state: SkillsState,
  unlockedBlueprints?: UnlockedBlueprints,
): CraftCheck {
  const ingredients = ingredientTotals(recipe);
  const tools = new Set(recipe.tools);
  const missingIngredients: ItemQuantity[] = [];
  const missingTools: string[] = [];

  for (const itemId of new Set([...ingredients.keys(), ...tools])) {
    const count = inventoryCount(itemId);
    const reserved = Number(tools.has(itemId));
    if (count < reserved) missingTools.push(itemId);

    const missing = (ingredients.get(itemId) ?? 0) - Math.max(0, count - reserved);
    if (missing > 0) missingIngredients.push(item(itemId, missing));
  }

  const check: CraftCheck = { ok: false, missingIngredients, missingTools };
  const current = state.skills[recipe.skill].level;
  if (current < recipe.minSkillLevel) {
    check.missingSkill = { skillId: recipe.skill, current, required: recipe.minSkillLevel };
  }
  if (recipe.blueprintRequired && !new Set(unlockedBlueprints).has(recipe.id)) check.missingBlueprint = true;
  check.ok = missingIngredients.length === 0 && missingTools.length === 0
    && !check.missingSkill && !check.missingBlueprint;
  return check;
}

export function getRecipesForStation(station: StationKind): CraftRecipe[] {
  return RECIPES.filter(recipe => recipe.station === station);
}

export function getCraftableRecipes(
  station: StationKind,
  inventoryCount: InventoryCount,
  state: SkillsState,
  unlockedBlueprints?: UnlockedBlueprints,
): CraftRecipe[] {
  return getRecipesForStation(station).filter(recipe => canCraft(recipe, inventoryCount, state, unlockedBlueprints).ok);
}

/** Conclui o fabrico. A fila ou estação controla o tempo indicado na receita. */
export function performCraft(
  recipe: CraftRecipe,
  inventory: InventoryAdapter,
  state: SkillsState,
  unlockedBlueprints?: UnlockedBlueprints,
): CraftResult {
  const check = canCraft(recipe, itemId => inventory.count(itemId), state, unlockedBlueprints);
  if (!check.ok) return { ok: false, check };

  const ingredients = [...ingredientTotals(recipe)].map(([itemId, qty]) => item(itemId, qty));
  const output = { ...recipe.output };
  if (!inventory.exchange(ingredients, { ...output }, [...new Set(recipe.tools)])) {
    return { ok: false, check, inventoryRejected: true };
  }

  return { ok: true, output, events: gainSkillXp(state, recipe.skill, recipe.xpReward) };
}
