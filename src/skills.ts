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

interface Background {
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

interface Trait {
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

const DEFAULT_TRAITS: SelectedTraits = ['iron_stomach', 'backpacker', 'nervous_hunger'];

export interface SkillProgress {
  level: number;
  xp: number;
}

export interface SkillsState {
  readonly background: BackgroundId;
  readonly traits: SelectedTraits;
  readonly skills: Record<SkillId, SkillProgress>;
}

function isKeyOf<T extends object>(value: unknown, object: T): value is Extract<keyof T, string> {
  return typeof value === 'string' && Object.hasOwn(object, value);
}

function isTraitSelection(value: unknown): value is SelectedTraits {
  return Array.isArray(value) && value.length === 3 && value[0] !== value[1]
    && isKeyOf(value[0], POSITIVE_TRAITS) && isKeyOf(value[1], POSITIVE_TRAITS)
    && isKeyOf(value[2], NEGATIVE_TRAITS);
}

export function createSkillsState(background: BackgroundId = 'student', traits: SelectedTraits = DEFAULT_TRAITS): SkillsState {
  if (!isTraitSelection(traits)) {
    throw new RangeError('Escolhe dois traços positivos distintos e um traço negativo.');
  }

  const definition: Background = BACKGROUNDS[background];
  const skills = {} as Record<SkillId, SkillProgress>;
  for (const skillId of SKILL_IDS) {
    skills[skillId] = { level: definition.startingLevels[skillId] ?? 1, xp: 0 };
  }
  return { background, traits: [...traits], skills };
}

export const ATTRIBUTE_SKILLS = {
  FOR: ['melee', 'woodcutting', 'mining'],
  AGI: ['pistols', 'rifles', 'lockpicking', 'endurance'],
  VIT: ['farming', 'medicine', 'endurance'],
  INT: ['electronics', 'cooking', 'trading'],
} as const satisfies Record<string, readonly SkillId[]>;

export type AttributeId = keyof typeof ATTRIBUTE_SKILLS;

export function getAttributes(state: SkillsState): Record<AttributeId, number> {
  const attributes = {} as Record<AttributeId, number>;
  for (const attribute of Object.keys(ATTRIBUTE_SKILLS) as AttributeId[]) {
    const skills = ATTRIBUTE_SKILLS[attribute];
    attributes[attribute] = skills.reduce((total, skill) => total + state.skills[skill].level, 0) / skills.length;
  }
  return attributes;
}

export function hasMilestone(state: SkillsState, id: MilestoneId): boolean {
  const milestone = MILESTONES.find(candidate => candidate.id === id);
  return milestone !== undefined && state.skills[milestone.skillId].level >= milestone.level;
}

/** XP necessária para passar do nível atual ao seguinte. */
export function xpToNextLevel(level: number): number {
  if (level >= MAX_SKILL_LEVEL) return 0;
  const steps = level - 1;
  return 50 + 10 * steps + 2 * steps ** 2;
}

export function getSkillXpBonusPercent(state: SkillsState, skillId: SkillId): number {
  const background: Background = BACKGROUNDS[state.background];
  const [first, second, negative] = state.traits;
  const traits: readonly Trait[] = [POSITIVE_TRAITS[first], POSITIVE_TRAITS[second], NEGATIVE_TRAITS[negative]];
  const backgroundBonus = background.xpSkills.includes(skillId) ? BACKGROUND_XP_PERCENT : 0;
  return traits.reduce((bonus, trait) => bonus + (trait.xpPercent?.[skillId] ?? 0), backgroundBonus);
}

export type SkillXpEvent =
  | { type: 'level-up'; skillId: SkillId; level: number }
  | { type: 'milestone'; milestone: SkillMilestone };

/** Atualiza a competência e devolve os eventos pela ordem em que foram atingidos. */
export function gainSkillXp(state: SkillsState, skillId: SkillId, amount: number): SkillXpEvent[] {
  const progress = state.skills[skillId];
  const events: SkillXpEvent[] = [];
  if (!Number.isFinite(amount) || amount <= 0 || progress.level >= MAX_SKILL_LEVEL) return events;

  const multiplier = 100 + getSkillXpBonusPercent(state, skillId);
  progress.xp += amount * multiplier / 100;
  while (progress.level < MAX_SKILL_LEVEL && progress.xp >= xpToNextLevel(progress.level)) {
    progress.xp -= xpToNextLevel(progress.level);
    progress.level++;
    events.push({ type: 'level-up', skillId, level: progress.level });

    const milestone = MILESTONES.find(entry => entry.skillId === skillId && entry.level === progress.level);
    if (milestone) events.push({ type: 'milestone', milestone });
  }
  if (progress.level === MAX_SKILL_LEVEL) progress.xp = 0;
  return events;
}

export function serializeSkills(state: SkillsState): string {
  const { background, traits, skills } = state;
  return JSON.stringify({ version: 1, background, traits, skills });
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Devolve null quando não existe uma gravação válida. */
export function deserializeSkills(serialized: string | null): SkillsState | null {
  if (serialized === null) return null;
  let saved: unknown;
  try {
    saved = JSON.parse(serialized);
  } catch {
    return null;
  }

  if (!isRecord(saved) || saved.version !== 1 || !isKeyOf(saved.background, BACKGROUNDS)
    || !isTraitSelection(saved.traits) || !isRecord(saved.skills)) return null;

  const state = createSkillsState(saved.background, saved.traits);
  for (const skillId of SKILL_IDS) {
    const progress = saved.skills[skillId];
    if (!isRecord(progress)) return null;
    const { level, xp } = progress;
    if (typeof level !== 'number' || !Number.isInteger(level)
      || level < state.skills[skillId].level || level > MAX_SKILL_LEVEL
      || typeof xp !== 'number' || !Number.isFinite(xp) || xp < 0
      || (level === MAX_SKILL_LEVEL ? xp !== 0 : xp >= xpToNextLevel(level))) return null;

    state.skills[skillId] = { level, xp };
  }
  return state;
}
