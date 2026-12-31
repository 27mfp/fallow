import type { ItemId } from './items';
import { gainSkillXp, type SkillId, type SkillXpEvent, type SkillsState } from './skills';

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

function item<Id extends RecipeOutputId>(itemId: Id, qty = 1): ItemQuantity<Id> {
  return { itemId, qty };
}

export const RECIPES: readonly CraftRecipe[] = [
  // ── À mão ────────────────────────────────────────────────────────────
  {
    id: 'wooden_bat', name: 'Taco de madeira', description: 'Esculpe tábuas num taco básico para combate corpo a corpo ou reforço posterior.',
    station: 'hand', category: 'arma',
    ingredients: [item('wood_planks', 2)], tools: ['knife'],
    output: item('wooden_bat'), skill: 'melee', minSkillLevel: 1, xpReward: 16, craftTimeSec: 12,
  },
  {
    id: 'barbed_wire', name: 'Arame farpado', description: 'Entrança fio e pregos para criar arame farpado artesanal.',
    station: 'hand', category: 'material',
    ingredients: [item('wire_spool'), item('nails_box')], tools: ['wrench'],
    output: item('barbed_wire'), skill: 'mechanics', minSkillLevel: 2, xpReward: 16, craftTimeSec: 10,
  },
  {
    id: 'barbed_bat', name: 'Taco com arame farpado', description: 'Envolve um taco de madeira com arame farpado e fita americana.',
    station: 'hand', category: 'arma',
    ingredients: [item('wooden_bat'), item('barbed_wire'), item('duct_tape')], tools: ['hammer'],
    output: item('barbed_bat'), skill: 'melee', minSkillLevel: 5, xpReward: 28, craftTimeSec: 18,
  },
  {
    id: 'rope', name: 'Corda improvisada', description: 'Entrança trapos resistentes para fazer uma corda.',
    station: 'hand', category: 'material',
    ingredients: [item('cloth_rags', 3)],
    output: item('rope'), skill: 'woodcutting', minSkillLevel: 1, xpReward: 10, craftTimeSec: 6,
  },
  {
    id: 'knife', name: 'Faca improvisada', description: 'Monta uma faca utilitária com peças recuperadas e cabo enrolado em tecido.',
    station: 'hand', category: 'arma',
    ingredients: [item('scrap_parts'), item('cloth_rags')],
    output: item('knife'), skill: 'mechanics', minSkillLevel: 1, xpReward: 12, craftTimeSec: 8,
  },
  {
    id: 'lockpick_set', name: 'Conjunto de gazuas', description: 'Molda gazuas finas para abrir fechaduras simples.',
    station: 'hand', category: 'economia',
    ingredients: [item('scrap_parts'), item('wire_spool')], tools: ['wrench'],
    output: item('lockpick_set'), skill: 'lockpicking', minSkillLevel: 2, xpReward: 16, craftTimeSec: 9,
  },
  {
    id: 'molotov', name: 'Molotov', description: 'Prepara um lançável incendiário com garrafa de álcool, pavio de pano e fita.',
    station: 'hand', category: 'arma',
    ingredients: [item('alcohol_bottle'), item('cloth_rags'), item('duct_tape')],
    output: item('molotov'), skill: 'mechanics', minSkillLevel: 3, xpReward: 18, craftTimeSec: 8,
  },
  {
    id: 'tactical_pouch', name: 'Bolsa de cinto', description: 'Cose uma pouch compacta para prender ao cinto (+3 slots).',
    station: 'hand', category: 'vestuario',
    ingredients: [item('cloth_rags', 2), item('duct_tape')],
    output: item('tactical_pouch'), skill: 'endurance', minSkillLevel: 1, xpReward: 12, craftTimeSec: 7,
  },
  {
    id: 'small_bag', name: 'Mala pequena improvisada', description: 'Junta trapos e corda numa mala leve para saque rápido (+8 slots).',
    station: 'hand', category: 'vestuario',
    ingredients: [item('cloth_rags', 4), item('rope')],
    output: item('small_bag'), skill: 'endurance', minSkillLevel: 1, xpReward: 16, craftTimeSec: 12,
  },
  {
    id: 'bandage', name: 'Ligadura esterilizada', description: 'Desinfeta trapos com álcool para estancar hemorragias.',
    station: 'hand', category: 'medicina',
    ingredients: [item('cloth_rags', 2), item('alcohol_bottle')],
    output: item('bandage'), skill: 'medicine', minSkillLevel: 1, xpReward: 12, craftTimeSec: 5,
  },
  {
    id: 'salvage_cloth', name: 'Recuperar tecido', description: 'Aproveita o tecido de uma mochila danificada.',
    station: 'hand', category: 'material',
    ingredients: [item('backpack')], tools: ['knife'],
    output: item('cloth_rags', 3), skill: 'endurance', minSkillLevel: 1, xpReward: 8, craftTimeSec: 5,
  },

  // ── Bancada ──────────────────────────────────────────────────────────
  {
    id: 'melee_axe', name: 'Machado improvisado', description: 'Forja e encaba um machado robusto para combate e recolha de madeira.',
    station: 'workbench', category: 'arma',
    ingredients: [item('scrap_parts', 2), item('wood_planks'), item('rope')], tools: ['hammer'],
    output: item('melee_axe'), skill: 'woodcutting', minSkillLevel: 5, xpReward: 32, craftTimeSec: 25,
  },
  {
    id: 'ammo_box', name: 'Munições recarregadas', description: 'Recarrega uma caixa de munições com pólvora, sucata e escorvas.',
    station: 'workbench', category: 'arma',
    ingredients: [item('gunpowder'), item('scrap_parts', 2), item('nails_box')],
    output: item('ammo_box'), skill: 'mechanics', minSkillLevel: 3, xpReward: 22, craftTimeSec: 16,
  },
  {
    id: 'pistol', name: 'Pistola improvisada', description: 'Monta uma pistola artesanal a partir de peças metálicas recuperadas.',
    station: 'workbench', category: 'arma',
    ingredients: [item('scrap_parts', 4), item('steel_pipe'), item('duct_tape')], tools: ['wrench'],
    output: item('pistol'), skill: 'mechanics', minSkillLevel: 7, xpReward: 42, craftTimeSec: 36, blueprintRequired: true,
  },
  {
    id: 'shotgun', name: 'Caçadeira recuperada', description: 'Reconstrói uma caçadeira robusta a partir de sucata, tubo e madeira.',
    station: 'workbench', category: 'arma',
    ingredients: [item('scrap_parts', 5), item('wood_planks', 2), item('steel_pipe')], tools: ['wrench'],
    output: item('shotgun'), skill: 'mechanics', minSkillLevel: 10, xpReward: 48, craftTimeSec: 48, blueprintRequired: true,
  },
  {
    id: 'rifle', name: 'Rifle recuperado', description: 'Recupera um rifle de longo alcance a partir de peças de armaria.',
    station: 'workbench', category: 'arma',
    ingredients: [item('scrap_parts', 6), item('steel_pipe', 2), item('duct_tape', 2)], tools: ['wrench'],
    output: item('rifle'), skill: 'mechanics', minSkillLevel: 12, xpReward: 52, craftTimeSec: 55, blueprintRequired: true,
  },
  {
    id: 'weapon_silencer', name: 'Silenciador', description: 'Monta um supressor tubular para reduzir o ruído dos disparos.',
    station: 'workbench', category: 'mod',
    ingredients: [item('steel_pipe'), item('scrap_parts', 2), item('duct_tape')], tools: ['wrench'],
    output: item('weapon_silencer'), skill: 'mechanics', minSkillLevel: 4, xpReward: 34, craftTimeSec: 28, blueprintRequired: true,
  },
  {
    id: 'weapon_scope', name: 'Mira ótica', description: 'Adapta uma lente de lanterna e eletrónica numa mira de precisão.',
    station: 'workbench', category: 'mod',
    ingredients: [item('circuit_board'), item('flashlight'), item('scrap_parts'), item('duct_tape')], tools: ['wrench'],
    output: item('weapon_scope'), skill: 'electronics', minSkillLevel: 4, xpReward: 38, craftTimeSec: 34, blueprintRequired: true,
  },
  {
    id: 'circuit_board', name: 'Placa eletrónica', description: 'Recupera uma placa de circuito funcional de um portátil.',
    station: 'workbench', category: 'material',
    ingredients: [item('laptop'), item('wire_spool')],
    output: item('circuit_board'), skill: 'electronics', minSkillLevel: 1, xpReward: 20, craftTimeSec: 14,
  },
  {
    id: 'flashlight', name: 'Lanterna recuperada', description: 'Monta uma lanterna portátil para explorar edifícios escuros.',
    station: 'workbench', category: 'material',
    ingredients: [item('scrap_parts'), item('wire_spool'), item('battery')],
    output: item('flashlight'), skill: 'electronics', minSkillLevel: 3, xpReward: 22, craftTimeSec: 16,
  },
  {
    id: 'battery', name: 'Bateria recuperada', description: 'Recondiciona uma bateria para veículos e equipamentos do esconderijo.',
    station: 'workbench', category: 'material',
    ingredients: [item('scrap_parts', 2), item('wire_spool'), item('circuit_board')], tools: ['wrench'],
    output: item('battery'), skill: 'mechanics', minSkillLevel: 5, xpReward: 28, craftTimeSec: 24,
  },
  {
    id: 'backpack', name: 'Mochila média', description: 'Reforça uma mala pequena com tecido extra, cordas e fita (+16 slots).',
    station: 'workbench', category: 'vestuario',
    ingredients: [item('small_bag'), item('cloth_rags', 4), item('rope', 2), item('duct_tape', 2)],
    output: item('backpack'), skill: 'endurance', minSkillLevel: 3, xpReward: 26, craftTimeSec: 22,
  },
  {
    id: 'chest_rig', name: 'Chest rig tático', description: 'Monta um arnês de peito com bolsos reforçados para carregadores (+8 slots).',
    station: 'workbench', category: 'vestuario',
    ingredients: [item('cloth_rags', 4), item('scrap_parts', 2), item('duct_tape', 2)], tools: ['wrench'],
    output: item('chest_rig'), skill: 'mechanics', minSkillLevel: 4, xpReward: 28, craftTimeSec: 24,
  },
  {
    id: 'armor_vest', name: 'Colete balístico reforçado', description: 'Insere placas metálicas num chest rig para proteção balística.',
    station: 'workbench', category: 'vestuario',
    ingredients: [item('chest_rig'), item('scrap_parts', 4), item('duct_tape', 2)], tools: ['hammer'],
    output: item('armor_vest'), skill: 'mechanics', minSkillLevel: 6, xpReward: 38, craftTimeSec: 32,
  },
  {
    id: 'police_pants', name: 'Calças cargo reforçadas', description: 'Adiciona bolsos fundos e reforços a umas calças de ganga (8 slots).',
    station: 'workbench', category: 'vestuario',
    ingredients: [item('jeans'), item('cloth_rags', 3), item('duct_tape')],
    output: item('police_pants'), skill: 'endurance', minSkillLevel: 2, xpReward: 18, craftTimeSec: 14,
  },
  {
    id: 'tactical_jacket', name: 'Casaco tático com bolsos', description: 'Transforma uma t-shirt num casaco reforçado com compartimentos (6 slots).',
    station: 'workbench', category: 'vestuario',
    ingredients: [item('tshirt'), item('cloth_rags', 4), item('duct_tape', 2)],
    output: item('tactical_jacket'), skill: 'endurance', minSkillLevel: 2, xpReward: 20, craftTimeSec: 16,
  },
  {
    id: 'medkit', name: 'Kit médico completo', description: 'Reúne ligaduras esterilizadas, álcool e material para tratar feridas graves.',
    station: 'workbench', category: 'medicina',
    ingredients: [item('bandage', 3), item('alcohol_bottle'), item('cloth_rags', 2), item('duct_tape')],
    output: item('medkit'), skill: 'medicine', minSkillLevel: 5, xpReward: 34, craftTimeSec: 24,
  },
  {
    id: 'water_collector', name: 'Recolhedor de água', description: 'Monta um recolhedor de água de chuva para o esconderijo.',
    station: 'workbench', category: 'estacao',
    ingredients: [item('barrel'), item('steel_pipe'), item('duct_tape')], tools: ['wrench'],
    output: item('water_collector'), skill: 'mechanics', minSkillLevel: 2, xpReward: 20, craftTimeSec: 20,
  },
  {
    id: 'water_collector_filter', name: 'Filtro de carvão do recolhedor', description: 'Adiciona um estágio de filtragem com tubo e tecido ao recolhedor de água.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'water_collector', stage: 'upgrade_filter' },
    ingredients: [item('scrap_parts', 2), item('cloth_rags', 2), item('steel_pipe')], tools: ['wrench'],
    output: item('water_collector'), skill: 'mechanics', minSkillLevel: 3, xpReward: 24, craftTimeSec: 20,
  },
  {
    id: 'generator', name: 'Gerador recuperado', description: 'Monta um gerador de reserva para alimentar o esconderijo.',
    station: 'workbench', category: 'estacao',
    ingredients: [item('scrap_parts', 4), item('wire_spool', 2), item('battery'), item('fuel_can')], tools: ['wrench'],
    output: item('generator'), skill: 'mechanics', minSkillLevel: 5, xpReward: 40, craftTimeSec: 45,
  },
  {
    id: 'gpu_rig', name: 'Estrutura do rig de cripto', description: 'Constrói a armação base do rig de mineração no esconderijo.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'gpu_rig', stage: 'base_frame' },
    ingredients: [item('steel_pipe', 2), item('scrap_parts', 3), item('wire_spool')], tools: ['wrench'],
    output: item('gpu_rig'), skill: 'electronics', minSkillLevel: 4, xpReward: 30, craftTimeSec: 28,
  },
  {
    id: 'install_gpu_slot', name: 'Instalar GPU no rig', description: 'Liga uma placa gráfica ao próximo slot livre do rig (slot_gpu_01..09).',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'gpu_rig', stage: 'slot_gpu_next' },
    ingredients: [item('gpu'), item('wire_spool'), item('circuit_board')], tools: ['wrench'],
    output: item('gpu_rig'), skill: 'electronics', minSkillLevel: 2, xpReward: 36, craftTimeSec: 30,
  },
  {
    id: 'gpu_rig_cooling', name: 'Melhorar arrefecimento do rig', description: 'Instala ventoinhas e dissipadores para aumentar o rendimento do rig.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'gpu_rig', stage: 'upgrade_cooling' },
    ingredients: [item('circuit_board', 2), item('scrap_parts', 3), item('wire_spool', 2)], tools: ['wrench'],
    output: item('gpu_rig'), skill: 'electronics', minSkillLevel: 8, xpReward: 44, craftTimeSec: 38,
  },
  {
    id: 'drug_lab_stage_1', name: 'Laboratório químico — estrutura e balão', description: 'Monta a estrutura inicial e o balão de destilação do laboratório.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'drug_lab', stage: 'stage_1_frame' },
    ingredients: [item('wood_planks', 2), item('scrap_parts', 3), item('alcohol_bottle')], tools: ['hammer'],
    output: item('drug_lab'), skill: 'mechanics', minSkillLevel: 1, xpReward: 24, craftTimeSec: 26,
  },
  {
    id: 'drug_lab_stage_2', name: 'Laboratório químico — condensador', description: 'Liga serpentinas e tubagem de arrefecimento ao laboratório químico.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'drug_lab', stage: 'stage_2_condenser' },
    ingredients: [item('steel_pipe', 2), item('wire_spool'), item('duct_tape', 2)], tools: ['wrench'],
    output: item('drug_lab'), skill: 'electronics', minSkillLevel: 3, xpReward: 30, craftTimeSec: 32,
  },
  {
    id: 'drug_lab_stage_3', name: 'Laboratório químico — reagentes', description: 'Abastece o laboratório com reservatórios, filtros e álcool destilado.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'drug_lab', stage: 'stage_3_reagents' },
    ingredients: [item('alcohol_bottle', 3), item('cloth_rags', 2), item('barrel')], tools: ['wrench'],
    output: item('drug_lab'), skill: 'medicine', minSkillLevel: 5, xpReward: 34, craftTimeSec: 34,
  },
  {
    id: 'drug_lab_stage_4', name: 'Laboratório químico — balança e produção', description: 'Completa o laboratório com eletrónica de controlo e balança de precisão.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'drug_lab', stage: 'stage_4_production' },
    ingredients: [item('circuit_board', 2), item('scrap_parts', 2), item('duct_tape')], tools: ['wrench'],
    output: item('drug_lab'), skill: 'electronics', minSkillLevel: 7, xpReward: 42, craftTimeSec: 40,
  },
  {
    id: 'workbench_stage_1', name: 'Bancada nível 1 — torno mecânico', description: 'Fixa um torno pesado à bancada para trabalhos de metal e madeira.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'workbench', stage: 'level_1_vise' },
    ingredients: [item('scrap_parts', 3), item('nails_box'), item('wood_planks')], tools: ['hammer'],
    output: item('workbench'), skill: 'mechanics', minSkillLevel: 2, xpReward: 22, craftTimeSec: 22,
  },
  {
    id: 'workbench_stage_2', name: 'Bancada nível 2 — painel de ferramentas', description: 'Monta um pegboard organizado para acelerar montagens na bancada.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'workbench', stage: 'level_2_pegboard' },
    ingredients: [item('wood_planks', 2), item('nails_box', 2), item('scrap_parts', 2)], tools: ['hammer'],
    output: item('workbench'), skill: 'mechanics', minSkillLevel: 2, xpReward: 30, craftTimeSec: 30,
  },
  {
    id: 'workbench_stage_3', name: 'Bancada nível 3 — caixa avançada e candeeiro', description: 'Instala uma caixa de ferramentas avançada e iluminação dedicada na bancada.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'workbench', stage: 'level_3_advanced' },
    ingredients: [item('scrap_parts', 4), item('circuit_board'), item('wire_spool', 2), item('flashlight')], tools: ['wrench'],
    output: item('workbench'), skill: 'electronics', minSkillLevel: 6, xpReward: 40, craftTimeSec: 38,
  },

  {
    id: 'collector_level_2', name: 'Aumentar a reserva de água', description: 'Eleva a reserva do recolhedor até ao segundo nível.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'water_collector', stage: 'level_2_water' },
    ingredients: [item('water_bottle'), item('duct_tape')], tools: ['wrench'],
    output: item('water_collector'), skill: 'mechanics', minSkillLevel: 1, xpReward: 18, craftTimeSec: 10,
  },
  {
    id: 'collector_level_3', name: 'Encher a reserva de água', description: 'Completa a reserva máxima do recolhedor.',
    station: 'workbench', category: 'estacao',
    upgradeTarget: { station: 'water_collector', stage: 'level_3_water' },
    ingredients: [item('water_bottle', 2), item('duct_tape')], tools: ['wrench'],
    output: item('water_collector'), skill: 'mechanics', minSkillLevel: 2, xpReward: 20, craftTimeSec: 12,
  },

  // ── Fogueira ──────────────────────────────────────────────────────────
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

export type InventoryCount = (itemId: string) => number;
export type UnlockedBlueprints = ReadonlySet<string> | readonly string[];

export interface CraftCheck {
  ok: boolean;
  missingIngredients: ItemQuantity[];
  missingTools: string[];
  missingSkill?: { skillId: SkillId; current: number; required: number };
  missingBlueprint?: boolean;
}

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
