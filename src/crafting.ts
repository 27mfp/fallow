import { isItemId } from './items';
import type { Inventory } from './inventory';
import { canCraft, getRecipesForStation, performCraft, RECIPES, STATION_NAMES, type CraftRecipe, type StationKind } from './recipes';
import type { SkillsState } from './skills';
import type { StationPoint, Stations } from './stations';

export class Crafting {
  constructor(
    private inventory: Inventory,
    readonly skills: SkillsState,
    readonly stations: Stations,
  ) {}

  revision = 0;

  count(itemId: string) {
    return isItemId(itemId) ? this.inventory.countItem(itemId) : 0;
  }

  private blueprints() {
    return this.count('blueprint') ? RECIPES.filter(recipe => recipe.blueprintRequired).map(recipe => recipe.id) : [];
  }

  private countAtStation(id: string, nearby: readonly StationPoint[]) {
    return id === 'water_collector' && nearby.some(point => point.kind === id) ? Math.max(1, this.count(id)) : this.count(id);
  }

  /** Receita alcançável a partir das estações próximas; melhorias também aceitam a estação-alvo. */
  canReach(recipe: CraftRecipe, nearby: readonly StationPoint[]) {
    const target = recipe.upgradeTarget?.station;
    return recipe.station === 'hand'
      || nearby.some(point => point.kind === recipe.station || point.kind === target);
  }

  check(recipe: CraftRecipe, nearby: readonly StationPoint[]) {
    const check = canCraft(recipe, id => this.countAtStation(id, nearby), this.skills, this.blueprints());
    let reason: string | null = null;
    if (!this.canReach(recipe, nearby)) {
      reason = `Aproxima-te da estação: ${STATION_NAMES[recipe.station]}.`;
    } else if (recipe.upgradeTarget) {
      reason = this.stations.blockedReason(recipe.upgradeTarget);
    } else if (recipe.station === 'drug_lab' && this.stations.level('drug_lab') < 3) {
      reason = 'Instala primeiro os reagentes do laboratório.';
    }
    return { check, reason };
  }

  craft(recipeId: string, nearby: readonly StationPoint[]) {
    const recipe = RECIPES.find(candidate => candidate.id === recipeId);
    if (!recipe) return { ok: false as const, message: 'Receita desconhecida.' };
    const { reason } = this.check(recipe, nearby);
    if (reason) return { ok: false as const, message: reason };
    const result = performCraft(recipe, {
      count: id => this.countAtStation(id, nearby),
      exchange: (ingredients, output) => this.inventory.exchange(ingredients, recipe.upgradeTarget ? null : output),
    }, this.skills, this.blueprints());
    if (!result.ok) {
      return {
        ok: false as const,
        message: result.inventoryRejected ? 'Liberta slots ou alivia a carga.' : 'Faltam requisitos para fabricar.',
      };
    }
    if (recipe.upgradeTarget) this.stations.upgrade(recipe.upgradeTarget);
    this.revision++;
    return { ok: true as const, message: `Fabricado · ${recipe.name}`, events: result.events };
  }

  recipes(station: StationKind) {
    return getRecipesForStation(station);
  }
}
