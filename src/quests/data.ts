import type { SkillId } from '../skills';

export const QUEST_STATUS_LABELS = {
  bloqueado: 'Bloqueado',
  ativo: 'Ativo',
  concluido: 'Concluído',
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
    title: 'Explorar a estação',
    description: 'Aproxima-te da estação de comboios na Zona Rural.',
    reward: { skillId: 'endurance', xp: 20 },
    trigger: { kind: 'proximity', x: 13, z: 17.2, radius: 7 },
  },
  {
    id: 'primeiro_saque',
    title: 'Primeiro saque',
    description: 'Recolhe o primeiro item do chão.',
    reward: { skillId: 'endurance', xp: 15 },
    trigger: { kind: 'pickup' },
  },
  {
    id: 'refeicao_quente',
    title: 'Refeição quente',
    description: 'Fabrica uma refeição cozinhada numa fogueira.',
    reward: { skillId: 'cooking', xp: 25 },
    trigger: { kind: 'craft', outputId: 'cooked_meal' },
  },
  {
    id: 'ligadura',
    title: 'Ligadura esterilizada',
    description: 'Fabrica uma ligadura esterilizada à mão.',
    reward: { skillId: 'medicine', xp: 25 },
    trigger: { kind: 'craft', outputId: 'bandage' },
  },
  {
    id: 'mercado_negro',
    title: 'Mercado Negro',
    description: 'Compra ou vende algo no mercado negro por rádio do esconderijo.',
    reward: { skillId: 'trading', xp: 30 },
    trigger: { kind: 'market' },
  },
];

export function isQuestId(value: unknown): value is QuestId {
  return typeof value === 'string' && QUESTS.some(quest => quest.id === value);
}
