export const SKILL_GROUPS = {
  'Combate': ['melee', 'pistols', 'rifles'],
  'Recolha': ['woodcutting', 'mining'],
  'Ofícios': ['mechanics', 'electronics', 'cooking', 'farming', 'medicine'],
  'Crime/Comércio': ['lockpicking', 'trading'],
  'Sobrevivência': ['endurance'],
} as const;

export type SkillId = (typeof SKILL_GROUPS)[keyof typeof SKILL_GROUPS][number];
export const SKILL_IDS: readonly SkillId[] = Object.values(SKILL_GROUPS).flat();
export const MAX_SKILL_LEVEL = 20;

export const SKILL_NAMES: Readonly<Record<SkillId, string>> = {
  melee: 'Corpo a corpo',
  pistols: 'Pistolas',
  rifles: 'Rifles',
  woodcutting: 'Machado',
  mining: 'Mineração',
  mechanics: 'Mecânica',
  electronics: 'Eletrónica',
  cooking: 'Cozinha',
  farming: 'Agricultura',
  medicine: 'Medicina',
  lockpicking: 'Lockpick',
  trading: 'Comércio',
  endurance: 'Resistência',
};

const MILESTONE_LEVELS = [5, 10, 15, 20] as const;
type MilestoneLevel = (typeof MILESTONE_LEVELS)[number];
export type MilestoneId = `${SkillId}_${MilestoneLevel}`;

export interface SkillMilestone {
  id: MilestoneId;
  skillId: SkillId;
  level: MilestoneLevel;
  description: string;
}

const MILESTONE_DESCRIPTIONS: Record<SkillId, Record<MilestoneLevel, string>> = {
  melee: {
    5: 'Podes fabricar um taco reforçado.',
    10: 'Gastas menos energia nos golpes.',
    15: 'Desequilibras inimigos com golpes pesados.',
    20: 'Recuperas mais depressa após cada golpe.',
  },
  pistols: {
    5: 'Podes equipar pistolas com miras.',
    10: 'Recarregas pistolas mais depressa.',
    15: 'Reduzes a perda de precisão em movimento.',
    20: 'Controlas melhor o recuo em disparos consecutivos.',
  },
  rifles: {
    5: 'Podes equipar rifles com miras.',
    10: 'Estabilizas a mira mais depressa.',
    15: 'Reduzes a penalização de precisão a longa distância.',
    20: 'Controlas melhor o recuo ao disparar um rifle.',
  },
  woodcutting: {
    5: 'Podes fabricar um machado reforçado.',
    10: 'Recolhes mais madeira por árvore.',
    15: 'Gastas menos energia ao cortar madeira.',
    20: 'Reduzes o desgaste do machado durante a recolha.',
  },
  mining: {
    5: 'Podes extrair minério de veios compactos.',
    10: 'Recolhes mais minério por veio.',
    15: 'Encontras componentes raros nos veios profundos.',
    20: 'Reduzes o desgaste das ferramentas de mineração.',
  },
  mechanics: {
    5: 'Podes reparar motores e recuperar baterias.',
    10: 'Podes reparar armas longas.',
    15: 'Reduzes o desgaste dos motores que reparas.',
    20: 'Reduzes o tempo de reparação de veículos.',
  },
  electronics: {
    5: 'Podes montar um rig de cripto.',
    10: 'Podes fabricar miras óticas.',
    15: 'Melhoras a eficiência energética dos rigs.',
    20: 'Reduzes o risco de avaria dos rigs.',
  },
  cooking: {
    5: 'Podes preparar refeições quentes.',
    10: 'Podes preparar guisados nutritivos.',
    15: 'As tuas refeições recuperam mais energia.',
    20: 'As tuas refeições conservam-se durante mais tempo.',
  },
  farming: {
    5: 'Podes recuperar sementes das colheitas.',
    10: 'Colhes mais ervas por canteiro.',
    15: 'As culturas precisam de menos água.',
    20: 'As culturas recuperam mais depressa após a colheita.',
  },
  medicine: {
    5: 'Podes preparar kits médicos avançados.',
    10: 'Podes preparar compostos estimulantes no laboratório.',
    15: 'Tratas infeções com maior eficácia.',
    20: 'Recuperas mais vida com os kits médicos.',
  },
  lockpicking: {
    5: 'Podes abrir baús trancados.',
    10: 'Podes abrir fechaduras de segurança.',
    15: 'Podes abrir cofres mecânicos.',
    20: 'Reduzes o desgaste das gazuas.',
  },
  trading: {
    5: 'Negocias melhores preços.',
    10: 'Acedes a um stock mais variado no mercado negro.',
    15: 'Recebes propostas de contratos mais lucrativos.',
    20: 'Recebes melhores ofertas por artigos raros.',
  },
  endurance: {
    5: 'Manténs a corrida durante mais tempo.',
    10: 'Recuperas energia mais depressa em repouso.',
    15: 'Cansas-te menos com carga pesada.',
    20: 'Resistes melhor à fadiga em condições extremas.',
  },
};

export const MILESTONES: readonly SkillMilestone[] = SKILL_IDS.flatMap(skillId =>
  MILESTONE_LEVELS.map(level => ({
    id: `${skillId}_${level}`,
    skillId,
    level,
    description: MILESTONE_DESCRIPTIONS[skillId][level],
  })),
);

export interface Background {
  name: string;
  startingLevels: Readonly<Partial<Record<SkillId, number>>>;
  xpSkills: readonly SkillId[];
}

export const BACKGROUNDS = {
  ex_military: { name: 'Ex-militar', startingLevels: { rifles: 3, pistols: 2, endurance: 2 }, xpSkills: ['rifles', 'pistols', 'endurance'] },
  mechanic: { name: 'Mecânico', startingLevels: { mechanics: 3, mining: 2 }, xpSkills: ['mechanics', 'mining'] },
  medic: { name: 'Médico', startingLevels: { medicine: 3, endurance: 2 }, xpSkills: ['medicine', 'endurance'] },
  farmer: { name: 'Agricultor', startingLevels: { farming: 3, woodcutting: 2, cooking: 2 }, xpSkills: ['farming', 'woodcutting', 'cooking'] },
  hacker: { name: 'Hacker', startingLevels: { electronics: 3, lockpicking: 2 }, xpSkills: ['electronics', 'lockpicking'] },
  trader: { name: 'Comerciante', startingLevels: { trading: 3, cooking: 2 }, xpSkills: ['trading', 'cooking'] },
  criminal: { name: 'Criminoso', startingLevels: { lockpicking: 3, melee: 2, pistols: 2 }, xpSkills: ['lockpicking', 'melee', 'pistols'] },
  student: { name: 'Estudante', startingLevels: { electronics: 2, medicine: 2 }, xpSkills: ['electronics', 'medicine'] },
} satisfies Record<string, Background>;

export type BackgroundId = keyof typeof BACKGROUNDS;
export const BACKGROUND_XP_PERCENT = 15;

export interface Trait {
  name: string;
  description: string;
  xpPercent?: Readonly<Partial<Record<SkillId, number>>>;
  modifiers?: Readonly<Partial<Record<'hungerRate' | 'foodIllnessRisk' | 'carryCapacity' | 'sprintSpeed' | 'rareLootChance', number>>>;
}

export const POSITIVE_TRAITS = {
  golden_hands: { name: 'Mãos de ouro', description: 'Ganhas mais 10% de XP em Mecânica e Eletrónica.', xpPercent: { mechanics: 10, electronics: 10 } },
  cold_blood: { name: 'Sangue-frio', description: 'Ganhas mais 10% de XP em Pistolas e Rifles.', xpPercent: { pistols: 10, rifles: 10 } },
  iron_stomach: { name: 'Estômago de ferro', description: 'O risco de doença por alimentos diminui 25%.', modifiers: { foodIllnessRisk: 0.75 } },
  backpacker: { name: 'Mochileiro', description: 'Podes transportar mais 15% de peso.', modifiers: { carryCapacity: 1.15 } },
  eagle_eye: { name: 'Olho de águia', description: 'Tens mais 10% de probabilidade de encontrar saque raro.', modifiers: { rareLootChance: 1.1 } },
} satisfies Record<string, Trait>;

export const NEGATIVE_TRAITS = {
  nervous_hunger: { name: 'Fome nervosa', description: 'A fome aumenta 20% mais depressa.', modifiers: { hungerRate: 1.2 } },
  short_legs: { name: 'Pernas curtas', description: 'Corres 10% mais devagar.', modifiers: { sprintSpeed: 0.9 } },
  weak: { name: 'Fraco', description: 'Podes transportar menos 15% de peso.', modifiers: { carryCapacity: 0.85 } },
  unlucky: { name: 'Azarado', description: 'Tens menos 15% de probabilidade de encontrar saque raro.', modifiers: { rareLootChance: 0.85 } },
} satisfies Record<string, Trait>;

export type PositiveTraitId = keyof typeof POSITIVE_TRAITS;
export type NegativeTraitId = keyof typeof NEGATIVE_TRAITS;
export type SelectedTraits = readonly [PositiveTraitId, PositiveTraitId, NegativeTraitId];

export const DEFAULT_TRAITS: SelectedTraits = ['iron_stomach', 'backpacker', 'nervous_hunger'];
