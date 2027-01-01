import {
  isQuestId, QUESTS, type QuestCompletion, type QuestDef, type QuestEvent, type QuestId, type QuestStatus, type QuestTrigger,
} from './data';

export interface SavedQuests {
  version: 1;
  completed: QuestId[];
}

export interface QuestView extends QuestDef {
  status: QuestStatus;
}

export interface QuestProgress {
  ratio: number;
  label: string;
}

const PROGRESS_START_DISTANCE = 20;

function matches(trigger: QuestTrigger, event: Exclude<QuestEvent, { type: 'position' }>) {
  switch (trigger.kind) {
    case 'proximity':
      return false;
    case 'pickup':
      return event.type === 'pickup';
    case 'craft':
      return event.type === 'craft' && event.outputId === trigger.outputId;
    case 'upgrade':
      return event.type === 'craft' && event.upgradeTarget?.station === trigger.station
        && event.upgradeTarget.stage === trigger.stage;
  }
}

/** Progresso sequencial do diário de objetivos. O estado guardado é apenas a lista de concluídos. */
export class QuestLog {
  private completed = new Set<QuestId>();
  private activeDistance: number | null = null;
  revision = 0;

  constructor(saved?: unknown) {
    if (!saved || typeof saved !== 'object') return;
    const data = saved as { version?: unknown; completed?: unknown };
    if (data.version !== 1 || !Array.isArray(data.completed)) return;
    const savedIds = new Set(data.completed.filter(isQuestId));
    // A cadeia é sequencial: um save antigo ou parcial só mantém o prefixo válido.
    for (const quest of QUESTS) {
      if (!savedIds.has(quest.id)) break;
      this.completed.add(quest.id);
    }
  }

  get total() { return QUESTS.length; }
  get doneCount() { return this.completed.size; }
  get active() { return QUESTS.find(quest => !this.completed.has(quest.id)) ?? null; }

  status(id: QuestId): QuestStatus {
    if (this.completed.has(id)) return 'concluido';
    return this.active?.id === id ? 'ativo' : 'bloqueado';
  }

  entries(): QuestView[] {
    return QUESTS.map(quest => ({ ...quest, status: this.status(quest.id) }));
  }

  snapshot(): SavedQuests {
    return {
      version: 1,
      completed: QUESTS.filter(quest => this.completed.has(quest.id)).map(quest => quest.id),
    };
  }

  /** Recebe posição e ações reais; devolve os objetivos concluídos neste evento. */
  notify(event: QuestEvent): QuestCompletion[] {
    const active = this.active;
    if (!active) return [];
    if (event.type === 'position') {
      if (active.trigger.kind !== 'proximity') return [];
      const distance = Math.hypot(event.x - active.trigger.x, event.z - active.trigger.z);
      this.activeDistance = distance;
      if (distance > active.trigger.radius) return [];
    } else if (!matches(active.trigger, event)) {
      return [];
    }
    this.completed.add(active.id);
    this.activeDistance = null;
    this.revision++;
    return [{ quest: active }];
  }

  activeProgress(): QuestProgress {
    const active = this.active;
    if (!active) return { ratio: 1, label: `${this.total}/${this.total}` };
    if (active.trigger.kind === 'proximity') {
      if (this.activeDistance === null) return { ratio: 0, label: 'A caminho' };
      const span = Math.max(1, PROGRESS_START_DISTANCE - active.trigger.radius);
      const ratio = Math.max(0, Math.min(1, (PROGRESS_START_DISTANCE - this.activeDistance) / span));
      return { ratio, label: `A ${Math.max(0, Math.round(this.activeDistance))} m da estação` };
    }
    return { ratio: 0, label: '0/1' };
  }
}
