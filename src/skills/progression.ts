import {
  BACKGROUNDS, BACKGROUND_XP_PERCENT, DEFAULT_TRAITS, MAX_SKILL_LEVEL, MILESTONES, NEGATIVE_TRAITS, POSITIVE_TRAITS,
  SKILL_IDS, type Background, type BackgroundId, type MilestoneId, type SelectedTraits, type SkillId,
  type SkillMilestone, type Trait,
} from './data';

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
