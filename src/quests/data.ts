import type { SkillId } from '../skills';

export const QUEST_STATUS_LABELS = {
  bloqueado: 'Locked',
  ativo: 'Active',
  concluido: 'Completed',
} as const;

export type QuestStatus = keyof typeof QUEST_STATUS_LABELS;

export type QuestId =
  | 'estacao'
  | 'primeiro_saque'
  | 'refeicao_quente'
  | 'ligadura'
  | 'mercado_negro';

export interface QuestReward {
  skillId: SkillId;
  xp: number;
}

export type QuestTrigger =
  | { kind: 'proximity'; x: number; z: number; radius: number }
  | { kind: 'pickup' }
  | { kind: 'craft'; outputId: string }
  | { kind: 'market' };

export interface QuestDef {
  id: QuestId;
  title: string;
  description: string;
  reward: QuestReward;
  trigger: QuestTrigger;
}

export interface QuestCompletion {
  quest: QuestDef;
}

export type QuestEvent =
  | { type: 'position'; x: number; z: number }
  | { type: 'pickup' }
  | { type: 'craft'; outputId: string }
  | { type: 'market' };

export const QUESTS: readonly QuestDef[] = [
  {
    id: 'estacao',
    title: 'Explore the station',
    description: 'Move closer to the train station in the Rural Zone.',
    reward: { skillId: 'endurance', xp: 20 },
    trigger: { kind: 'proximity', x: 13, z: 17.2, radius: 7 },
  },
  {
    id: 'primeiro_saque',
    title: 'First loot',
    description: 'Pick up your first item from the ground.',
    reward: { skillId: 'endurance', xp: 15 },
    trigger: { kind: 'pickup' },
  },
  {
    id: 'refeicao_quente',
    title: 'Hot meal',
    description: 'Cook a meal at a campfire.',
    reward: { skillId: 'cooking', xp: 25 },
    trigger: { kind: 'craft', outputId: 'cooked_meal' },
  },
  {
    id: 'ligadura',
    title: 'Sterile bandage',
    description: 'Craft a sterile bandage by hand.',
    reward: { skillId: 'medicine', xp: 25 },
    trigger: { kind: 'craft', outputId: 'bandage' },
  },
  {
    id: 'mercado_negro',
    title: 'Black Market',
    description: 'Buy or sell something on the Black Market by radio from the hideout.',
    reward: { skillId: 'trading', xp: 30 },
    trigger: { kind: 'market' },
  },
];

export function isQuestId(value: unknown): value is QuestId {
  return typeof value === 'string' && QUESTS.some(quest => quest.id === value);
}
