import { gainSkillXp, type SkillId, type SkillXpEvent, type SkillsState } from './skills';

export const STATION_NAMES = {
  hand: 'À mão',
  workbench: 'Bancada',
  campfire: 'Fogueira',
  drug_lab: 'Laboratório',
  garden_plot: 'Horta',
} as const;

export type StationKind = keyof typeof STATION_NAMES;

export interface ItemQuantity {
  itemId: string;
  qty: number;
}

export interface CraftRecipe {
  id: string;
  name: string;
  description: string;
  station: StationKind;
  ingredients: readonly ItemQuantity[];
  tools?: readonly string[];
  output: ItemQuantity;
  skill: SkillId;
  minSkillLevel: number;
  xpReward: number;
  craftTimeSec: number;
  blueprintRequired?: boolean;
}

function item(itemId: string, qty = 1): ItemQuantity {
  return { itemId, qty };
}

export const RECIPES: readonly CraftRecipe[] = [
  {
    id: 'bandage', name: 'Ligadura', description: 'Prepara uma ligadura para estancar hemorragias.',
    station: 'hand', ingredients: [item('cloth_rags'), item('alcohol_bottle')],
    output: item('bandage'), skill: 'medicine', minSkillLevel: 1, xpReward: 12, craftTimeSec: 4,
  },
  {
    id: 'molotov', name: 'Molotov', description: 'Monta um lançável incendiário com componentes recuperados.',
    station: 'hand', ingredients: [item('scrap_parts'), item('duct_tape')],
    output: item('molotov'), skill: 'mechanics', minSkillLevel: 3, xpReward: 18, craftTimeSec: 8,
  },
  {
    id: 'rope', name: 'Corda improvisada', description: 'Aproveita trapos para fazer uma corda.',
    station: 'hand', ingredients: [item('cloth_rags', 3)],
    output: item('rope'), skill: 'woodcutting', minSkillLevel: 1, xpReward: 10, craftTimeSec: 6,
  },
  {
    id: 'barbed_bat', name: 'Taco com arame', description: 'Prepara um taco reforçado para combate corpo a corpo.',
    station: 'hand', ingredients: [item('wood_planks'), item('nails_box'), item('wire_spool')], tools: ['hammer'],
    output: item('barbed_bat'), skill: 'melee', minSkillLevel: 5, xpReward: 25, craftTimeSec: 16,
  },
  {
    id: 'lockpick_set', name: 'Conjunto de gazuas', description: 'Prepara um conjunto de gazuas para fechaduras simples.',
    station: 'hand', ingredients: [item('scrap_parts'), item('wire_spool')],
    output: item('lockpick_set'), skill: 'lockpicking', minSkillLevel: 1, xpReward: 14, craftTimeSec: 8,
  },
  {
    id: 'knife', name: 'Faca improvisada', description: 'Monta uma faca utilitária com peças recuperadas.',
    station: 'hand', ingredients: [item('scrap_parts'), item('cloth_rags')],
    output: item('knife'), skill: 'mechanics', minSkillLevel: 1, xpReward: 12, craftTimeSec: 8,
  },
  {
    id: 'salvage_cloth', name: 'Recuperar tecido', description: 'Aproveita o tecido de uma mochila danificada.',
    station: 'hand', ingredients: [item('backpack')], tools: ['knife'],
    output: item('cloth_rags', 3), skill: 'endurance', minSkillLevel: 1, xpReward: 8, craftTimeSec: 5,
  },

  {
    id: 'medkit', name: 'Kit médico avançado', description: 'Reúne material esterilizado para tratar feridas graves.',
    station: 'workbench', ingredients: [item('bandage', 2), item('alcohol_bottle'), item('cloth_rags')],
    output: item('medkit'), skill: 'medicine', minSkillLevel: 5, xpReward: 32, craftTimeSec: 22,
  },
  {
    id: 'ammo_box', name: 'Caixa de munições', description: 'Monta uma caixa de munições na bancada.',
    station: 'workbench', ingredients: [item('gunpowder'), item('scrap_parts')],
    output: item('ammo_box'), skill: 'mechanics', minSkillLevel: 3, xpReward: 20, craftTimeSec: 15,
  },
  {
    id: 'weapon_silencer', name: 'Silenciador', description: 'Monta um acessório que reduz o ruído dos disparos.',
    station: 'workbench', ingredients: [item('steel_pipe'), item('scrap_parts'), item('duct_tape')], tools: ['wrench'],
    output: item('weapon_silencer'), skill: 'mechanics', minSkillLevel: 8, xpReward: 38, craftTimeSec: 30, blueprintRequired: true,
  },
  {
    id: 'weapon_scope', name: 'Mira ótica', description: 'Monta uma mira para alvos distantes.',
    station: 'workbench', ingredients: [item('scrap_parts'), item('circuit_board'), item('flashlight')], tools: ['wrench'],
    output: item('weapon_scope'), skill: 'electronics', minSkillLevel: 10, xpReward: 44, craftTimeSec: 36, blueprintRequired: true,
  },
  {
    id: 'armor_vest', name: 'Colete balístico', description: 'Prepara um colete com proteção adicional.',
    station: 'workbench', ingredients: [item('cloth_rags', 3), item('scrap_parts', 2), item('duct_tape')], tools: ['hammer'],
    output: item('armor_vest'), skill: 'mechanics', minSkillLevel: 6, xpReward: 36, craftTimeSec: 30,
  },
  {
    id: 'melee_axe', name: 'Machado reforçado', description: 'Monta um machado robusto para a recolha de madeira.',
    station: 'workbench', ingredients: [item('wood_planks'), item('scrap_parts', 2), item('rope')], tools: ['hammer'],
    output: item('melee_axe'), skill: 'woodcutting', minSkillLevel: 5, xpReward: 32, craftTimeSec: 25,
  },
  {
    id: 'pistol', name: 'Pistola improvisada', description: 'Troca peças recuperadas por uma pistola de bancada.',
    station: 'workbench', ingredients: [item('scrap_parts', 4), item('duct_tape')], tools: ['wrench'],
    output: item('pistol'), skill: 'mechanics', minSkillLevel: 7, xpReward: 42, craftTimeSec: 36, blueprintRequired: true,
  },
  {
    id: 'gpu_rig', name: 'Rig de cripto', description: 'Monta um rig para instalar no esconderijo.',
    station: 'workbench', ingredients: [item('circuit_board'), item('wire_spool'), item('gpu')], tools: ['wrench'],
    output: item('gpu_rig'), skill: 'electronics', minSkillLevel: 5, xpReward: 36, craftTimeSec: 30,
  },
  {
    id: 'battery', name: 'Bateria recuperada', description: 'Recupera uma bateria para o veículo ou equipamento do esconderijo.',
    station: 'workbench', ingredients: [item('scrap_parts', 2), item('wire_spool'), item('circuit_board')], tools: ['wrench'],
    output: item('battery'), skill: 'mechanics', minSkillLevel: 5, xpReward: 28, craftTimeSec: 24,
  },
  {
    id: 'rifle', name: 'Rifle recuperado', description: 'Recupera um rifle a partir de peças de armaria.',
    station: 'workbench', ingredients: [item('scrap_parts', 6), item('duct_tape', 2)], tools: ['wrench'],
    output: item('rifle'), skill: 'mechanics', minSkillLevel: 12, xpReward: 52, craftTimeSec: 55, blueprintRequired: true,
  },
  {
    id: 'shotgun', name: 'Caçadeira recuperada', description: 'Recupera uma caçadeira a partir de peças de armaria.',
    station: 'workbench', ingredients: [item('scrap_parts', 5), item('wood_planks', 2)], tools: ['wrench'],
    output: item('shotgun'), skill: 'mechanics', minSkillLevel: 10, xpReward: 48, craftTimeSec: 48, blueprintRequired: true,
  },
  {
    id: 'flashlight', name: 'Lanterna recuperada', description: 'Recupera uma lanterna portátil para explorar edifícios escuros.',
    station: 'workbench', ingredients: [item('scrap_parts'), item('wire_spool'), item('battery')],
    output: item('flashlight'), skill: 'electronics', minSkillLevel: 3, xpReward: 22, craftTimeSec: 16,
  },
  {
    id: 'circuit_board', name: 'Placa eletrónica', description: 'Recupera uma placa de circuito de um portátil.',
    station: 'workbench', ingredients: [item('laptop'), item('wire_spool')],
    output: item('circuit_board'), skill: 'electronics', minSkillLevel: 1, xpReward: 20, craftTimeSec: 14,
  },
  {
    id: 'water_collector', name: 'Recolhedor de água', description: 'Monta um recolhedor de água para o esconderijo.',
    station: 'workbench', ingredients: [item('barrel'), item('steel_pipe'), item('duct_tape')], tools: ['wrench'],
    output: item('water_collector'), skill: 'mechanics', minSkillLevel: 2, xpReward: 20, craftTimeSec: 20,
  },
  {
    id: 'generator', name: 'Gerador recuperado', description: 'Monta um gerador de reserva para o esconderijo.',
    station: 'workbench', ingredients: [item('scrap_parts', 4), item('wire_spool', 2), item('battery'), item('fuel_can')], tools: ['wrench'],
    output: item('generator'), skill: 'mechanics', minSkillLevel: 5, xpReward: 40, craftTimeSec: 45,
  },

  {
    id: 'cooked_meal', name: 'Refeição quente', description: 'Prepara uma refeição quente com uma conserva.',
    station: 'campfire', ingredients: [item('food_can'), item('water_bottle')],
    output: item('cooked_meal'), skill: 'cooking', minSkillLevel: 5, xpReward: 24, craftTimeSec: 16,
  },
  {
    id: 'purify_water', name: 'Água purificada', description: 'Ferve água do recolhedor para encher uma garrafa.',
    station: 'campfire', ingredients: [item('wood_planks')], tools: ['water_collector'],
    output: item('water_bottle'), skill: 'cooking', minSkillLevel: 1, xpReward: 10, craftTimeSec: 9,
  },
  {
    id: 'hearty_stew', name: 'Guisado nutritivo', description: 'Prepara três doses para levar na próxima incursão.',
    station: 'campfire', ingredients: [item('food_can', 2), item('water_bottle'), item('seeds_pack')],
    output: item('cooked_meal', 3), skill: 'cooking', minSkillLevel: 10, xpReward: 40, craftTimeSec: 32,
  },
  {
    id: 'warm_rations', name: 'Rações aquecidas', description: 'Aquece duas conservas e divide-as em duas doses quentes.',
    station: 'campfire', ingredients: [item('food_can', 2), item('wood_planks')],
    output: item('cooked_meal', 2), skill: 'cooking', minSkillLevel: 5, xpReward: 26, craftTimeSec: 20,
  },

  {
    id: 'drug_pack', name: 'Pacote processado', description: 'Prepara um pacote de ervas para o mercado negro.',
    station: 'drug_lab', ingredients: [item('drug_plant', 2), item('alcohol_bottle'), item('duct_tape')],
    output: item('drug_pack'), skill: 'medicine', minSkillLevel: 3, xpReward: 22, craftTimeSec: 27,
  },
  {
    id: 'stimulant', name: 'Composto estimulante', description: 'Prepara dois pacotes de composto para usar como estimulante.',
    station: 'drug_lab', ingredients: [item('drug_plant', 3), item('alcohol_bottle'), item('bandage')],
    output: item('drug_pack', 2), skill: 'medicine', minSkillLevel: 10, xpReward: 42, craftTimeSec: 38, blueprintRequired: true,
  },
  {
    id: 'refined_gunpowder', name: 'Pólvora refinada', description: 'Recupera pólvora utilizável de munições e resíduos de armaria.',
    station: 'drug_lab', ingredients: [item('ammo_box'), item('scrap_parts')],
    output: item('gunpowder', 2), skill: 'mechanics', minSkillLevel: 8, xpReward: 30, craftTimeSec: 22,
  },

  {
    id: 'grow_herbs', name: 'Cultivar ervas', description: 'Semeia e rega um canteiro para colher ervas.',
    station: 'garden_plot', ingredients: [item('seeds_pack'), item('water_bottle')],
    output: item('drug_plant', 2), skill: 'farming', minSkillLevel: 1, xpReward: 18, craftTimeSec: 60,
  },
  {
    id: 'recover_seeds', name: 'Recuperar sementes', description: 'Guarda sementes de uma parte da colheita.',
    station: 'garden_plot', ingredients: [item('drug_plant', 3)],
    output: item('seeds_pack'), skill: 'farming', minSkillLevel: 5, xpReward: 24, craftTimeSec: 20,
  },
];

export type InventoryCount = (itemId: string) => number;
export type UnlockedBlueprints = ReadonlySet<string> | readonly string[];

export interface CraftCheck {
  ok: boolean;
  missingIngredients: ItemQuantity[];
  missingTools: string[];
  missingSkill?: { skillId: SkillId; current: number; required: number };
  missingBlueprint?: boolean;
}

function ingredientTotals(recipe: CraftRecipe): Map<string, number> {
  const totals = new Map<string, number>();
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
