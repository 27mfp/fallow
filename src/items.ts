export type ItemCategory = 'weapon' | 'consumable' | 'material' | 'loot';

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
  weapon?: WeaponDef;
  consume?: { hp?: number; hunger?: number; thirst?: number; energy?: number };
}

const CATALOG = {
  knife: ['Faca de combate', 'weapon', 0.35, 1, 'Lâmina curta para golpes rápidos.', { weapon: { kind: 'melee', damage: 32, range: 1.8, cooldown: 0.48, arcDeg: 100 } }],
  melee_axe: ['Machado', 'weapon', 1.6, 1, 'Golpe pesado com um arco largo.', { weapon: { kind: 'melee', damage: 55, range: 2.15, cooldown: 0.75, arcDeg: 115 } }],
  pistol: ['Pistola 9 mm', 'weapon', 0.85, 1, 'Arma leve para distâncias curtas.', { weapon: { kind: 'ranged', damage: 34, range: 17, cooldown: 0.38, ammoCost: 1 } }],
  rifle: ['Rifle de assalto', 'weapon', 3.4, 1, 'Arma de fogo com maior alcance.', { weapon: { kind: 'ranged', damage: 42, range: 26, cooldown: 0.23, ammoCost: 1 } }],
  shotgun: ['Caçadeira', 'weapon', 3.2, 1, 'Cinco chumbos num cone curto.', { weapon: { kind: 'ranged', damage: 17, range: 11, cooldown: 0.8, ammoCost: 1, pellets: 5 } }],
  medkit: ['Estojo de primeiros socorros', 'consumable', 0.8, 3, 'Recupera até 60 pontos de vida.', { consume: { hp: 60 } }],
  bandage: ['Ligadura', 'consumable', 0.12, 8, 'Recupera até 25 pontos de vida.', { consume: { hp: 25 } }],
  food_can: ['Lata de conserva', 'consumable', 0.38, 6, 'Recupera 30 pontos de fome.', { consume: { hunger: 30 } }],
  water_bottle: ['Garrafa de água', 'consumable', 0.55, 6, 'Recupera 38 pontos de sede.', { consume: { thirst: 38 } }],
  cooked_meal: ['Refeição cozinhada', 'consumable', 0.5, 4, 'Recupera 48 de fome e 12 de energia.', { consume: { hunger: 48, energy: 12 } }],
  wood_planks: ['Tábuas', 'material', 0.75, 12, 'Madeira para construir e reparar.'],
  nails_box: ['Caixa de pregos', 'material', 0.18, 8, 'Fixações para trabalhos em madeira.'],
  duct_tape: ['Fita americana', 'material', 0.16, 8, 'Fita reforçada para pequenas reparações.'],
  cloth_rags: ['Trapos', 'material', 0.08, 12, 'Retalhos de tecido reaproveitáveis.'],
  rope: ['Corda', 'material', 0.42, 6, 'Corda grossa para prender carga.'],
  wire_spool: ['Bobina de fio', 'material', 0.38, 8, 'Fio para ligações elétricas.'],
  circuit_board: ['Placa de circuito', 'material', 0.12, 8, 'Componentes eletrónicos recuperados.'],
  steel_pipe: ['Tubo de aço', 'material', 0.95, 6, 'Peça resistente para trabalhos em metal.'],
  gunpowder: ['Pólvora', 'material', 0.22, 8, 'Carga para fabricar munições.'],
  alcohol_bottle: ['Garrafa de álcool', 'material', 0.48, 6, 'Álcool para desinfetar material.'],
  seeds_pack: ['Pacote de sementes', 'material', 0.04, 12, 'Sementes para a horta.'],
  hammer: ['Martelo', 'material', 0.66, 1, 'Ferramenta para trabalhos de bancada.'],
  wrench: ['Chave de bocas', 'material', 0.52, 1, 'Ferramenta para trabalhos de mecânica.'],
  scrap_parts: ['Sucata', 'material', 0.35, 12, 'Peças metálicas recuperadas.'],
  ammo_box: ['Caixa de munições', 'material', 0.32, 8, 'Abre com Usar ou R para obter 12 balas universais.'],
  battery: ['Bateria', 'material', 4.2, 2, 'Bateria de automóvel recuperada.'],
  fuel_can: ['Bidão de combustível', 'material', 3.6, 2, 'Combustível para motores e geradores.'],
  tire: ['Pneu', 'material', 5.4, 2, 'Pneu suplente para um veículo.'],
  gpu: ['Placa gráfica', 'loot', 1.15, 2, 'Componente valioso para um rig de cripto.'],
  laptop: ['Portátil', 'loot', 1.7, 1, 'Equipamento informático recuperado.'],
  crypto_coin: ['Moeda cripto', 'loot', 0.02, 25, 'Ficha negociável no mercado negro.'],
  drug_plant: ['Planta ilícita', 'loot', 0.2, 8, 'Matéria-prima para processamento.'],
  drug_pack: ['Embalagem de droga', 'loot', 0.25, 8, 'Mercadoria do mercado negro.'],
  book: ['Livro', 'loot', 0.42, 4, 'Leitura técnica para o abrigo.'],
  key: ['Chave', 'loot', 0.03, 6, 'Chave metálica recuperada.'],
  flashlight: ['Lanterna', 'loot', 0.31, 2, 'Lanterna portátil.'],
  backpack: ['Mochila', 'loot', 1.1, 1, 'A primeira mochila aumenta a capacidade em 10 kg.'],
} satisfies Record<string, [string, ItemCategory, number, number, string, (Pick<ItemDef, 'weapon' | 'consume'>)?]>;

export type ItemId = keyof typeof CATALOG;
export const ITEM_IDS = Object.keys(CATALOG) as ItemId[];
export const ITEMS = Object.fromEntries(ITEM_IDS.map(id => {
  const [name, category, weight, maxStack, description, effects] = CATALOG[id];
  return [id, { id, name, category, model: id, weight, maxStack, description, ...effects } satisfies ItemDef];
})) as Record<ItemId, ItemDef>;

export const AMMO_PER_BOX = 12;

export function isItemId(value: unknown): value is ItemId {
  return typeof value === 'string' && Object.hasOwn(ITEMS, value);
}
