import type { CraftRecipe } from './types';
import { item } from './types';

export const RECIPES_STATIONS: readonly CraftRecipe[] = [
  {
    id: 'cooked_meal', name: 'Hot stew', description: 'Cook a can of food with water for a hot meal.',
    station: 'campfire', category: 'cozinha',
    ingredients: [item('food_can'), item('water_bottle')],
    output: item('cooked_meal'), skill: 'cooking', minSkillLevel: 1, xpReward: 16, craftTimeSec: 12,
  },
  {
    id: 'purify_water', name: 'Purified water', description: 'Boil water from the collector to fill a drinking bottle.',
    station: 'campfire', category: 'cozinha',
    ingredients: [item('wood_planks')], tools: ['water_collector'],
    output: item('water_bottle'), skill: 'cooking', minSkillLevel: 1, xpReward: 10, craftTimeSec: 9,
  },
  {
    id: 'hearty_stew', name: 'Hearty stew', description: 'Prepare three hot, filling servings for your next run.',
    station: 'campfire', category: 'cozinha',
    ingredients: [item('food_can', 2), item('water_bottle'), item('seeds_pack')],
    output: item('cooked_meal', 3), skill: 'cooking', minSkillLevel: 10, xpReward: 40, craftTimeSec: 32,
  },

  // ── Lab ──────────────────────────────────────────────────────────────
  {
    id: 'drug_pack', name: 'Processed pack', description: 'Distill herbs with alcohol and seal the pack with tape for the Black Market.',
    station: 'drug_lab', category: 'economia',
    ingredients: [item('drug_plant', 2), item('alcohol_bottle'), item('duct_tape')],
    output: item('drug_pack'), skill: 'medicine', minSkillLevel: 3, xpReward: 22, craftTimeSec: 27,
  },
  {
    id: 'stimulant', name: 'Stimulant compound', description: 'Prepare two packs of compound for stimulant use.',
    station: 'drug_lab', category: 'medicina',
    ingredients: [item('drug_plant', 3), item('alcohol_bottle'), item('bandage')],
    output: item('drug_pack', 2), skill: 'medicine', minSkillLevel: 10, xpReward: 42, craftTimeSec: 38, blueprintRequired: true,
  },
  {
    id: 'refined_gunpowder', name: 'Refined gunpowder', description: 'Recover usable gunpowder from ammo and metal scraps.',
    station: 'drug_lab', category: 'material',
    ingredients: [item('ammo_box'), item('scrap_parts')],
    output: item('gunpowder', 2), skill: 'mechanics', minSkillLevel: 8, xpReward: 30, craftTimeSec: 22,
  },

  // ── Garden plot ──────────────────────────────────────────────────────
  {
    id: 'garden_supports', name: 'Set up garden supports', description: 'Install stakes next to the sprouts.',
    station: 'garden_plot', category: 'estacao',
    upgradeTarget: { station: 'garden_plot', stage: 'level_2_supports' },
    ingredients: [item('wood_planks'), item('rope')], tools: ['knife'],
    output: item('garden_plot'), skill: 'farming', minSkillLevel: 1, xpReward: 20, craftTimeSec: 14,
  },
  {
    id: 'garden_harvest', name: 'Ripen the garden plot', description: 'Water the bed and complete the first harvest.',
    station: 'garden_plot', category: 'estacao',
    upgradeTarget: { station: 'garden_plot', stage: 'level_3_harvest' },
    ingredients: [item('seeds_pack'), item('water_bottle')],
    output: item('garden_plot'), skill: 'farming', minSkillLevel: 1, xpReward: 24, craftTimeSec: 30,
  },
  {
    id: 'grow_herbs', name: 'Grow herbs', description: 'Sow and water a garden plot to harvest herbs used in the lab.',
    station: 'garden_plot', category: 'material',
    ingredients: [item('seeds_pack'), item('water_bottle')],
    output: item('drug_plant', 2), skill: 'farming', minSkillLevel: 1, xpReward: 18, craftTimeSec: 60,
  },
  {
    id: 'recover_seeds', name: 'Recover seeds', description: 'Extract viable seeds from part of the harvest.',
    station: 'garden_plot', category: 'material',
    ingredients: [item('drug_plant', 3)],
    output: item('seeds_pack'), skill: 'farming', minSkillLevel: 5, xpReward: 24, craftTimeSec: 20,
  },
];
