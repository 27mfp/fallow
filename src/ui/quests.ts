import { button, el, setText } from '../dom';
import { SKILL_NAMES } from '../skills';
import {
  QUEST_STATUS_LABELS, type QuestDef, type QuestProgress, type QuestReward, type QuestStatus, type QuestView,
} from '../quests';
import type { QuestLog } from '../quests';
import { icon, type UiIcon } from './icons/ui-glyphs';
import { SKILL_ICONS } from './panel/types';

const STATUS_ICONS: Record<QuestStatus, UiIcon> = {
  bloqueado: 'lock',
  ativo: 'target',
  concluido: 'check',
};

/** Compact HUD tracker and full objective journal. */
export class QuestJournal {
  private tracker: HTMLElement;
  private trackerCount: HTMLElement;
  private trackerTitle: HTMLElement;
  private trackerDesc: HTMLElement;
  private trackerProgress: HTMLElement;
  private trackerBar: HTMLElement;
  private trackerReward: HTMLElement;
  private toggleButton: HTMLButtonElement;
  private panel: HTMLElement;
  private closeButton: HTMLButtonElement;
  private summary: HTMLElement;
  private list: HTMLOListElement;
  private listKey = '';
  private trackerKey = '';

  constructor(private quests: QuestLog, private hudRoot: HTMLElement, private onToggle?: () => void) {
    this.toggleButton = button('', () => this.onToggle ? this.onToggle() : this.toggle());
    this.toggleButton.id = 'quests-toggle';
    this.toggleButton.setAttribute('aria-label', 'Objective journal');
    this.toggleButton.title = 'Objective journal · J';
    this.toggleButton.setAttribute('aria-controls', 'quests');
    this.toggleButton.setAttribute('aria-expanded', 'false');
    this.toggleButton.append(icon('star'), el('kbd', 'J'));
    const fieldActions = this.hudRoot.querySelector('.field-actions');
    const inventoryToggle = document.getElementById('inventory-toggle');
    if (fieldActions) fieldActions.insertBefore(this.toggleButton, inventoryToggle);
    else this.hudRoot.append(this.toggleButton);

    this.tracker = el('section', '', 'quest-tracker');
    this.tracker.id = 'quest-tracker';
    this.tracker.setAttribute('aria-label', 'Active objective');
    const trackerHead = el('div', '', 'quest-tracker-head');
    const kicker = el('span', '', 'quest-kicker');
    kicker.append(icon('book'), el('span', 'Journal'));
    this.trackerCount = el('span', '', 'quest-tracker-count');
    trackerHead.append(kicker, this.trackerCount);
    this.trackerTitle = el('h2', '', 'quest-tracker-title');
    this.trackerDesc = el('p', '', 'quest-tracker-desc');
    const progressRow = el('div', '', 'quest-progress-row');
    this.trackerBar = el('div', '', 'quest-progress');
    this.trackerBar.setAttribute('role', 'progressbar');
    this.trackerBar.setAttribute('aria-label', 'Active objective progress');
    this.trackerBar.setAttribute('aria-valuemin', '0');
    this.trackerBar.setAttribute('aria-valuemax', '100');
    this.trackerBar.append(el('span', '', 'quest-progress-fill'));
    this.trackerProgress = el('span', '', 'quest-tracker-progress');
    progressRow.append(this.trackerBar, this.trackerProgress);
    this.trackerReward = el('div', '', 'quest-reward quest-tracker-reward');
    this.tracker.append(trackerHead, this.trackerTitle, this.trackerDesc, progressRow, this.trackerReward);
    this.hudRoot.append(this.tracker);

    this.panel = el('section', '', 'quests-overlay');
    this.panel.id = 'quests';
    this.panel.hidden = true;
    const dialog = el('div', '', 'quests-panel');
    dialog.setAttribute('role', 'dialog');
    dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-labelledby', 'quests-title');
    dialog.tabIndex = -1;
    const header = el('header', '', 'quests-header');
    const heading = el('div', '', 'quests-heading');
    const title = el('h2', 'Objectives', 'quests-title');
    title.id = 'quests-title';
    const panelKicker = el('span', '', 'quest-kicker');
    panelKicker.append(icon('book'), el('span', 'Field journal'));
    heading.append(panelKicker, title);
    this.summary = el('p', '', 'quests-summary');
    this.summary.id = 'quests-summary';
    this.closeButton = button('', () => this.close());
    this.closeButton.id = 'quests-close';
    this.closeButton.setAttribute('aria-label', 'Close journal');
    this.closeButton.title = 'Close · J or Esc';
    this.closeButton.append(icon('close'));
    header.append(heading, this.summary, this.closeButton);
    this.list = el('ol', '', 'quest-list');
    this.list.id = 'quests-list';
    const footer = el('footer', '', 'quests-footer');
    footer.append(
      el('kbd', 'J'), document.createTextNode(' / '), el('kbd', 'Esc'), document.createTextNode(' close · '),
      el('kbd', 'WASD'), document.createTextNode(' keep moving'),
    );
    dialog.append(header, this.list, footer);
    this.panel.append(dialog);
    this.panel.addEventListener('click', event => {
      if (event.target === this.panel) this.close();
    });
    this.hudRoot.append(this.panel);
    this.update();
  }

  get isOpen() { return !this.panel.hidden; }

  open() {
    this.panel.hidden = false;
    this.toggleButton.setAttribute('aria-expanded', 'true');
    this.hudRoot.classList.add('quests-open');
    this.listKey = '';
    this.update();
    this.closeButton.focus({ preventScroll: true });
  }

  close() {
    if (this.panel.hidden) return;
    this.panel.hidden = true;
    this.toggleButton.setAttribute('aria-expanded', 'false');
    this.hudRoot.classList.remove('quests-open');
    if (document.activeElement instanceof HTMLElement && this.panel.contains(document.activeElement)) {
      document.activeElement.blur();
    }
  }

  toggle() {
    if (this.isOpen) this.close();
    else this.open();
  }

  update() {
    const active = this.quests.active;
    const done = this.quests.doneCount;
    const total = this.quests.total;
    const progress = this.quests.activeProgress();
    const trackerKey = `${this.quests.revision}:${done}:${total}:${active?.id ?? ''}:${progress.label}`;
    if (trackerKey !== this.trackerKey) {
      this.trackerKey = trackerKey;
      this.syncTracker(active, done, total, progress);
    }
    if (!this.isOpen) return;
    const listKey = String(this.quests.revision);
    if (listKey !== this.listKey) {
      this.listKey = listKey;
      this.renderList(done, total, progress);
    } else {
      this.syncActiveProgress(progress);
    }
  }

  private syncTracker(active: QuestDef | null, done: number, total: number, progress: QuestProgress) {
    if (!active) {
      setText(this.trackerCount, `${total}/${total}`);
      setText(this.trackerTitle, 'Journal complete');
      setText(this.trackerDesc, 'All objectives complete.');
      setText(this.trackerProgress, `${total}/${total}`);
      this.fillReward(this.trackerReward, null);
      this.setProgress(this.trackerBar, 1, `${total} of ${total} objectives completed`);
      return;
    }
    setText(this.trackerCount, `${done + 1}/${total}`);
    setText(this.trackerTitle, active.title);
    setText(this.trackerDesc, active.description);
    setText(this.trackerProgress, progress.label);
    this.fillReward(this.trackerReward, active.reward);
    this.setProgress(this.trackerBar, progress.ratio, progress.label);
  }

  private fillReward(host: HTMLElement, reward: QuestReward | null, received = false) {
    host.classList.toggle('received', received);
    if (!reward) {
      host.replaceChildren(icon('check'), el('strong', 'All done'));
      host.setAttribute('aria-label', 'All objectives completed');
      host.title = 'All objectives completed';
      return;
    }
    const skill = SKILL_NAMES[reward.skillId];
    host.replaceChildren(
      icon(SKILL_ICONS[reward.skillId]),
      el('strong', `+${reward.xp} XP`),
      el('span', skill, 'quest-reward-skill'),
    );
    const label = received ? `Reward received: +${reward.xp} XP ${skill}` : `Reward: +${reward.xp} XP ${skill}`;
    host.setAttribute('aria-label', label);
    host.title = label;
  }

  private renderList(done: number, total: number, progress: QuestProgress) {
    const summary = `${done} of ${total} completed`;
    this.summary.replaceChildren(icon('check'), el('span', summary));
    this.summary.setAttribute('aria-label', summary);
    this.list.replaceChildren(...this.quests.entries().map(entry => this.renderEntry(entry)));
    this.syncActiveProgress(progress);
  }

  private renderEntry(entry: QuestView) {
    const item = el('li', '', 'quest-card');
    item.dataset.quest = entry.id;
    item.dataset.status = entry.status;
    if (entry.status === 'ativo') item.setAttribute('aria-current', 'step');
    const marker = el('div', '', 'quest-marker');
    marker.setAttribute('aria-hidden', 'true');
    marker.append(icon(STATUS_ICONS[entry.status]));
    const copy = el('div', '', 'quest-copy');
    const head = el('div', '', 'quest-card-head');
    head.append(
      el('h3', entry.title),
      el('span', QUEST_STATUS_LABELS[entry.status], `quest-state quest-state-${entry.status}`),
    );
    const reward = el('div', '', 'quest-reward');
    this.fillReward(reward, entry.reward, entry.status === 'concluido');
    copy.append(head, el('p', entry.description, 'quest-desc'), reward);
    if (entry.status === 'ativo') {
      const row = el('div', '', 'quest-card-progress');
      const bar = el('div', '', 'quest-progress');
      bar.setAttribute('role', 'progressbar');
      bar.setAttribute('aria-label', `${entry.title} progress`);
      bar.setAttribute('aria-valuemin', '0');
      bar.setAttribute('aria-valuemax', '100');
      bar.append(el('span', '', 'quest-progress-fill'));
      row.append(bar, el('span', '', 'quest-progress-label'));
      copy.append(row);
    }
    item.append(marker, copy);
    return item;
  }

  private syncActiveProgress(progress: QuestProgress) {
    const card = this.list.querySelector<HTMLElement>('.quest-card[data-status="ativo"]');
    if (!card) return;
    const bar = card.querySelector<HTMLElement>('.quest-progress');
    const label = card.querySelector<HTMLElement>('.quest-progress-label');
    if (bar) this.setProgress(bar, progress.ratio, progress.label);
    if (label) setText(label, progress.label);
  }

  private setProgress(bar: HTMLElement, ratio: number, label: string) {
    const percent = Math.round(Math.max(0, Math.min(1, ratio)) * 100);
    bar.style.setProperty('--progress', `${percent}%`);
    bar.setAttribute('aria-valuenow', String(percent));
    bar.setAttribute('aria-valuetext', label);
  }
}
