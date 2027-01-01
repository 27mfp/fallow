import { get, setPressed, setText } from '../dom';
import { icon } from './icons/ui-glyphs';
import {
  applyUiSettings, DEFAULT_UI_SETTINGS, loadUiSettings, saveUiSettings, type UiSettings,
} from './settings';

export interface HelpActions {
  toggleHelp: () => void;
  toggleMute: () => void;
  isMuted: () => boolean;
}

const SETTING_KEYS: readonly [string, keyof UiSettings][] = [
  ['setting-minimap', 'minimap'],
  ['setting-moodles', 'moodles'],
  ['setting-scanlines', 'scanlines'],
  ['setting-motion', 'reduceMotion'],
];

/** Painel de atalhos e definições de interface, com persistência local. */
export class HelpPanel {
  private root = get('help');
  private toggleButton = get('help-toggle');
  private settings: UiSettings;

  constructor(private actions: HelpActions) {
    this.settings = loadUiSettings();
    applyUiSettings(this.settings);
    get('help-close').append(icon('close'));
    this.toggleButton.prepend(icon('book'));
    this.toggleButton.addEventListener('click', () => this.actions.toggleHelp());
    get('help-close').addEventListener('click', () => this.close());
    this.root.addEventListener('click', event => {
      if (event.target === this.root) this.close();
    });
    get('setting-sound').addEventListener('click', () => {
      this.actions.toggleMute();
      this.sync();
    });
    for (const [id, key] of SETTING_KEYS) {
      get(id).addEventListener('click', () => this.set(key, !this.settings[key]));
    }
    get('settings-reset').addEventListener('click', () => {
      this.settings = { ...DEFAULT_UI_SETTINGS };
      saveUiSettings(this.settings);
      applyUiSettings(this.settings);
      if (this.actions.isMuted()) this.actions.toggleMute();
      this.sync();
    });
    this.sync();
  }

  get isOpen() { return !this.root.hidden; }

  open() {
    this.root.hidden = false;
    this.toggleButton.setAttribute('aria-expanded', 'true');
    this.sync();
    get('help-close').focus({ preventScroll: true });
  }

  close() {
    this.root.hidden = true;
    this.toggleButton.setAttribute('aria-expanded', 'false');
    if (document.activeElement instanceof HTMLElement && this.root.contains(document.activeElement)) {
      document.activeElement.blur();
    }
  }

  toggleOpen() {
    if (this.isOpen) this.close();
    else this.open();
  }

  private set(key: keyof UiSettings, value: boolean) {
    this.settings = { ...this.settings, [key]: value };
    saveUiSettings(this.settings);
    applyUiSettings(this.settings);
    this.sync();
  }

  sync() {
    this.label('setting-sound', !this.actions.isMuted());
    for (const [id, key] of SETTING_KEYS) this.label(id, this.settings[key]);
  }

  private label(id: string, enabled: boolean) {
    const control = get(id);
    setPressed(control, enabled);
    setText(control.querySelector('strong')!, enabled ? 'Ligado' : 'Desligado');
    control.setAttribute('aria-label', `${control.querySelector('span')!.textContent}: ${enabled ? 'ligado' : 'desligado'}`);
  }
}
