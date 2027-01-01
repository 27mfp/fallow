export type ItemCategory = 'weapon' | 'consumable' | 'material' | 'loot' | 'clothing';

// A ordem define onde o saque entra primeiro.
export const BODY_SLOTS = {
  torso: 'Tronco', legs: 'Pernas', vest: 'Colete / Rig', pouch: 'Bolsa', backpack: 'Mochila',
  head: 'Cabeça', face: 'Rosto', waist: 'Cintura', feet: 'Pés',
} as const;
export type BodySlot = keyof typeof BODY_SLOTS;

export const WEAPON_SLOTS = { primary1: 'Primária 1', primary2: 'Primária 2', holster: 'Coldre' } as const;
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
  /** Peso máximo adicional, em kg. */
  carryBonus?: number;
  /** Fração somada à velocidade de marcha. */
  speedBonus?: number;
  weapon?: WeaponDef;
  /** Arma curta que cabe no coldre. */
  sidearm?: true;
  consume?: { hp?: number; hunger?: number; thirst?: number; energy?: number };
}

const CATALOG = {
  knife: ['Faca de combate', 'weapon', 0.35, 1, 'Lâmina curta para golpes rápidos.', { weapon: { kind: 'melee', damage: 32, range: 1.8, cooldown: 0.48, arcDeg: 100 }, sidearm: true }],
  melee_axe: ['Machado', 'weapon', 1.6, 1, 'Golpe pesado com um arco largo.', { weapon: { kind: 'melee', damage: 55, range: 2.15, cooldown: 0.75, arcDeg: 115 } }],
  pistol: ['Pistola 9 mm', 'weapon', 0.85, 1, 'Arma leve para distâncias curtas.', { weapon: { kind: 'ranged', damage: 34, range: 17, cooldown: 0.38, ammoCost: 1 }, sidearm: true }],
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
  tshirt: ['Camisola', 'clothing', 0.18, 1, 'Camisola leve com dois bolsos.', { equipSlot: 'torso', containerSlots: 2 }],
  tactical_jacket: ['Casaco tático', 'clothing', 0.9, 1, 'Casaco reforçado com seis bolsos.', { equipSlot: 'torso', containerSlots: 6 }],
  jeans: ['Calças de ganga', 'clothing', 0.6, 1, 'Calças resistentes com quatro bolsos.', { equipSlot: 'legs', containerSlots: 4 }],
  police_pants: ['Calças de polícia', 'clothing', 0.8, 1, 'Calças de serviço com oito bolsos.', { equipSlot: 'legs', containerSlots: 8 }],
  tactical_pouch: ['Bolsa tática', 'clothing', 0.2, 1, 'Bolsa de cinto com três slots.', { equipSlot: 'pouch', containerSlots: 3 }],
  chest_rig: ['Arnês tático', 'clothing', 0.75, 1, 'Arnês de peito com oito slots.', { equipSlot: 'vest', containerSlots: 8 }],
  armor_vest: ['Colete balístico', 'clothing', 2.8, 1, 'Reduz o dano recebido em 30% e oferece seis slots.', { equipSlot: 'vest', containerSlots: 6, damageReduction: 0.3 }],
  small_bag: ['Mala pequena', 'clothing', 0.6, 1, 'Mala ligeira com oito slots.', { equipSlot: 'backpack', containerSlots: 8 }],
  backpack: ['Mochila', 'clothing', 1.1, 1, 'Mochila com 16 slots.', { equipSlot: 'backpack', containerSlots: 16 }],
  large_backpack: ['Mala grande', 'clothing', 1.8, 1, 'Mala de carga com 24 slots.', { equipSlot: 'backpack', containerSlots: 24 }],
  boots: ['Botas de combate', 'clothing', 1.2, 1, 'Botas de couro de cano alto que protegem as pernas.', { equipSlot: 'feet', damageReduction: 0.05 }],
  sneakers: ['Sapatilhas', 'clothing', 0.5, 1, 'Calçado leve que acelera a marcha.', { equipSlot: 'feet', speedBonus: 0.08 }],
  belt: ['Cinto', 'clothing', 0.25, 1, 'Cinto resistente que ajuda a suportar a carga.', { equipSlot: 'waist', carryBonus: 3 }],
  beanie: ['Gorro', 'clothing', 0.1, 1, 'Gorro de malha para noites frias.', { equipSlot: 'head' }],
  cap: ['Boné', 'clothing', 0.12, 1, 'Boné de pala curva.', { equipSlot: 'head' }],
  boonie_hat: ['Chapéu de abas', 'clothing', 0.15, 1, 'Chapéu de campo com aba larga.', { equipSlot: 'head' }],
  sunglasses: ['Óculos de sol', 'clothing', 0.04, 1, 'Óculos escuros de armação leve.', { equipSlot: 'face' }],
  balaclava: ['Balaclava', 'clothing', 0.1, 1, 'Máscara de malha que cobre o rosto.', { equipSlot: 'face' }],
  wooden_bat: ['Taco de madeira', 'weapon', 1.1, 1, 'Taco de alcance médio.', { weapon: { kind: 'melee', damage: 38, range: 2.1, cooldown: 0.62, arcDeg: 110 } }],
  barbed_bat: ['Taco com arame farpado', 'weapon', 1.35, 1, 'Taco reforçado para combate corpo a corpo.', { weapon: { kind: 'melee', damage: 48, range: 2.15, cooldown: 0.68, arcDeg: 115 } }],
  barbed_wire: ['Arame farpado', 'material', 0.42, 8, 'Arame para reforçar equipamento.'],
  lockpick_set: ['Conjunto de gazuas', 'loot', 0.18, 1, 'Ferramentas para fechaduras.'],
  blueprint: ['Projeto técnico', 'loot', 0.06, 3, 'Desbloqueia o fabrico de receitas que exigem um projeto.'],
  weapon_scope: ['Scope', 'loot', 0.35, 1, 'Weapon mod for firearms. Longer range and tighter spread.'],
  weapon_silencer: ['Silencer', 'loot', 0.4, 1, 'Weapon mod for firearms. Shots attract fewer zombies.'],
  molotov: ['Molotov', 'loot', 0.55, 3, 'Lançável incendiário.'],
  barrel: ['Barril', 'material', 2.8, 1, 'Recipiente reaproveitável para montagens do abrigo.'],
  water_collector: ['Recolhedor de água', 'loot', 3.2, 1, 'Recolhedor montado na bancada.'],
  generator: ['Gerador', 'loot', 7.5, 1, 'Gerador montado na bancada.'],
} satisfies Record<string, [string, ItemCategory, number, number, string, (Pick<ItemDef, 'weapon' | 'sidearm' | 'consume' | 'equipSlot' | 'containerSlots' | 'damageReduction' | 'carryBonus' | 'speedBonus'>)?]>;

export type ItemId = keyof typeof CATALOG;
export const ITEM_IDS = Object.keys(CATALOG) as ItemId[];
export const ITEMS = Object.fromEntries(ITEM_IDS.map(id => {
  const [name, category, weight, maxStack, description, effects] = CATALOG[id];
  return [id, { id, name, category, model: id, weight, maxStack, description, ...effects } satisfies ItemDef];
})) as Record<ItemId, ItemDef>;

/** Acessórios cujo .glb pode ainda não existir. Sem modelo, usam o ícone SVG e não aparecem no mapa. */
export const ACCESSORY_IDS = [
  'boots', 'sneakers', 'belt', 'beanie', 'cap', 'boonie_hat', 'sunglasses', 'balaclava',
] as const satisfies readonly ItemId[];

export const AMMO_PER_BOX = 12;

export function isItemId(value: unknown): value is ItemId {
  return typeof value === 'string' && Object.hasOwn(ITEMS, value);
}
