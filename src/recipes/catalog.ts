import type { CraftRecipe } from './types';
import { RECIPES_HAND_WORKBENCH } from './catalog-hand-workbench';
import { RECIPES_STATIONS } from './catalog-stations';

export const RECIPES: readonly CraftRecipe[] = [...RECIPES_HAND_WORKBENCH, ...RECIPES_STATIONS];
