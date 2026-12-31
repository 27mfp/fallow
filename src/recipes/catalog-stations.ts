import type { CraftRecipe } from './types';
import { item } from './types';

export const RECIPES_STATIONS: readonly CraftRecipe[] = [
  {
    id: 'cooked_meal', name: 'Guisado quente', description: 'Cozinha uma lata de conserva com água para obter uma refeição quente.',
    station: 'campfire', category: 'cozinha',
    ingredients: [item('food_can'), item('water_bottle')],
    output: item('cooked_meal'), skill: 'cooking', minSkillLevel: 1, xpReward: 16, craftTimeSec: 12,
  },
  {
    id: 'purify_water', name: 'Água purificada', description: 'Ferve água do recolhedor para encher uma garrafa potável.',
    station: 'campfire', category: 'cozinha',
    ingredients: [item('wood_planks')], tools: ['water_collector'],
    output: item('water_bottle'), skill: 'cooking', minSkillLevel: 1, xpReward: 10, craftTimeSec: 9,
  },
  {
    id: 'hearty_stew', name: 'Guisado nutritivo', description: 'Prepara três doses quentes e nutritivas para levar na próxima incursão.',
    station: 'campfire', category: 'cozinha',
    ingredients: [item('food_can', 2), item('water_bottle'), item('seeds_pack')],
    output: item('cooked_meal', 3), skill: 'cooking', minSkillLevel: 10, xpReward: 40, craftTimeSec: 32,
  },

  // ── Laboratório ───────────────────────────────────────────────────────
  {
    id: 'drug_pack', name: 'Pacote processado', description: 'Destila ervas com álcool e sela o pacote com fita para o mercado negro.',
    station: 'drug_lab', category: 'economia',
    ingredients: [item('drug_plant', 2), item('alcohol_bottle'), item('duct_tape')],
    output: item('drug_pack'), skill: 'medicine', minSkillLevel: 3, xpReward: 22, craftTimeSec: 27,
  },
  {
    id: 'stimulant', name: 'Composto estimulante', description: 'Prepara dois pacotes de composto para uso estimulante.',
    station: 'drug_lab', category: 'medicina',
    ingredients: [item('drug_plant', 3), item('alcohol_bottle'), item('bandage')],
    output: item('drug_pack', 2), skill: 'medicine', minSkillLevel: 10, xpReward: 42, craftTimeSec: 38, blueprintRequired: true,
  },
  {
    id: 'refined_gunpowder', name: 'Pólvora refinada', description: 'Recupera pólvora utilizável de munições e resíduos metálicos.',
    station: 'drug_lab', category: 'material',
    ingredients: [item('ammo_box'), item('scrap_parts')],
    output: item('gunpowder', 2), skill: 'mechanics', minSkillLevel: 8, xpReward: 30, craftTimeSec: 22,
  },

  // ── Horta ─────────────────────────────────────────────────────────────
  {
    id: 'garden_supports', name: 'Montar suportes na horta', description: 'Instala estacas junto aos rebentos.',
    station: 'garden_plot', category: 'estacao',
    upgradeTarget: { station: 'garden_plot', stage: 'level_2_supports' },
    ingredients: [item('wood_planks'), item('rope')], tools: ['knife'],
    output: item('garden_plot'), skill: 'farming', minSkillLevel: 1, xpReward: 20, craftTimeSec: 14,
  },
  {
    id: 'garden_harvest', name: 'Amadurecer a horta', description: 'Rega o canteiro e completa a primeira colheita.',
    station: 'garden_plot', category: 'estacao',
    upgradeTarget: { station: 'garden_plot', stage: 'level_3_harvest' },
    ingredients: [item('seeds_pack'), item('water_bottle')],
    output: item('garden_plot'), skill: 'farming', minSkillLevel: 1, xpReward: 24, craftTimeSec: 30,
  },
  {
    id: 'grow_herbs', name: 'Cultivar ervas', description: 'Semeia e rega um canteiro para colher ervas utilizáveis no laboratório.',
    station: 'garden_plot', category: 'material',
    ingredients: [item('seeds_pack'), item('water_bottle')],
    output: item('drug_plant', 2), skill: 'farming', minSkillLevel: 1, xpReward: 18, craftTimeSec: 60,
  },
  {
    id: 'recover_seeds', name: 'Recuperar sementes', description: 'Extrai sementes viáveis de uma parte da colheita.',
    station: 'garden_plot', category: 'material',
    ingredients: [item('drug_plant', 3)],
    output: item('seeds_pack'), skill: 'farming', minSkillLevel: 5, xpReward: 24, craftTimeSec: 20,
  },
];
