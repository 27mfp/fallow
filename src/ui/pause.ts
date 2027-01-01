import { get } from '../dom';

export interface PauseActions {
  resume: () => void;
  help: () => void;
  quit: () => void;
}

/** Pause overlay with keyboard focus trap. Help opens above it and returns focus here. */
export class PauseMenu {
  private root = get('pause');
  private toggle = get('pause-toggle');
  private resumeButton = get<HTMLButtonElement>('pause-resume');
  private helpButton = get<HTMLButtonElement>('pause-help');
  private quitButton = get<HTMLButtonElement>('pause-quit');
  private buttons: HTMLButtonElement[];

  constructor(private actions: PauseActions) {
    this.buttons = [this.resumeButton, this.helpButton, this.quitButton];
    this.resumeButton.addEventListener('click', () => this.actions.resume());
    this.helpButton.addEventListener('click', () => this.actions.help());
    this.quitButton.addEventListener('click', () => this.actions.quit());
    this.root.addEventListener('keydown', event => this.onKeyDown(event));
    const help = get('help');
    new MutationObserver(() => {
      if (this.isOpen && help.hidden) this.focus();
    }).observe(help, { attributes: true, attributeFilter: ['hidden'] });
  }

  get isOpen() { return !this.root.hidden; }

  open() {
    this.root.hidden = false;
    this.toggle.setAttribute('aria-expanded', 'true');
    this.resumeButton.focus({ preventScroll: true });
  }

  close() {
    this.root.hidden = true;
    this.toggle.setAttribute('aria-expanded', 'false');
    if (document.activeElement instanceof HTMLElement && this.root.contains(document.activeElement)) {
      document.activeElement.blur();
    }
  }

  focus() {
    if (this.isOpen) this.resumeButton.focus({ preventScroll: true });
  }

  private onKeyDown(event: KeyboardEvent) {
    if (!this.isOpen) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      if (!event.repeat) this.actions.resume();
      return;
    }
    if (event.key !== 'Tab') return;
    event.preventDefault();
    event.stopPropagation();
    const active = document.activeElement;
    const current = active instanceof HTMLButtonElement ? this.buttons.indexOf(active) : -1;
    const step = event.shiftKey ? -1 : 1;
    const next = (current + step + this.buttons.length) % this.buttons.length;
    this.buttons[next].focus({ preventScroll: true });
  }
}
