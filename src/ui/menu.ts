import { get, setPressed, setText } from '../dom';
import type { Gender } from '../entities';
import { loadGender, saveGender } from '../inventory/save';
import {
  clearSession, createNewSave, DEFAULT_OUTFIT, deleteSlot, listSlots, loadSession, latestSlot,
  OUTFITS, saveSession, saveSlot, type OutfitId, type SlotId, type SlotSummary,
} from '../save/slots';
import {
  applyUiSettings, DEFAULT_UI_SETTINGS, loadUiSettings, saveUiSettings, type UiSettings,
} from './settings';

type MenuView = 'home' | 'new' | 'load' | 'settings';

const SETTING_KEYS: readonly [string, keyof UiSettings][] = [
  ['menu-setting-minimap', 'minimap'],
  ['menu-setting-moodles', 'moodles'],
  ['menu-setting-scanlines', 'scanlines'],
  ['menu-setting-motion', 'reduceMotion'],
];

const dateFormat = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' });

function formatDate(timestamp: number | undefined) {
  if (!timestamp || !Number.isFinite(timestamp)) return 'Unknown date';
  try {
    return dateFormat.format(new Date(timestamp));
  } catch {
    return 'Unknown date';
  }
}

function zoneLabel(zone: SlotSummary['zone']) {
  return zone === 'raid' ? 'Raid' : 'Hub';
}

function summaryLine(summary: SlotSummary) {
  const seed = summary.seed ?? 1;
  const raid = summary.raidNumber ?? 0;
  return `Seed ${seed} · ${zoneLabel(summary.zone)} · Raid ${raid}`;
}

function randomSeed() {
  return Math.floor(Math.random() * 1_000_000_000);
}

function element<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text?: string) {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/** Start menu, save slot picker and interface settings shown before the game world starts. */
export class Menu {
  private root = get('menu');
  private views: Record<MenuView, HTMLElement> = {
    home: get('menu-home'),
    new: get('menu-new-panel'),
    load: get('menu-load-panel'),
    settings: get('menu-settings-panel'),
  };
  private continueButton = get<HTMLButtonElement>('menu-continue');
  private continueMeta = get('menu-continue-meta');
  private seedInput = get<HTMLInputElement>('menu-seed');
  private replaceNotice = get('menu-new-replace');
  private newSlots = get('menu-new-slots');
  private slotsList = get('menu-slots');
  private settings: UiSettings;
  private selectedSlot: SlotId = 1;
  private gender: Gender;
  private outfit: OutfitId = DEFAULT_OUTFIT;
  private outfitButtons = new Map<OutfitId, HTMLButtonElement>();
  private confirmDelete: SlotId | null = null;
  private currentView: MenuView = 'home';

  constructor() {
    this.settings = loadUiSettings();
    applyUiSettings(this.settings);
    this.gender = loadGender();
    this.buildOutfits();

    this.continueButton.addEventListener('click', () => this.continueLatest());
    get('menu-new').addEventListener('click', () => this.openNew());
    get('menu-load').addEventListener('click', () => this.openLoad());
    get('menu-settings').addEventListener('click', () => this.openSettings());
    for (const back of this.root.querySelectorAll<HTMLButtonElement>('[data-menu-back]')) {
      back.addEventListener('click', () => this.showHome());
    }

    get('menu-random-seed').addEventListener('click', () => {
      this.seedInput.value = String(randomSeed());
      this.seedInput.focus();
    });
    get('menu-gender-male').addEventListener('click', () => this.setGender('male'));
    get('menu-gender-female').addEventListener('click', () => this.setGender('female'));
    get('menu-start').addEventListener('click', () => this.startNewGame());

    for (const [id, key] of SETTING_KEYS) {
      get(id).addEventListener('click', () => this.setSetting(key, !this.settings[key]));
    }
    get('menu-settings-reset').addEventListener('click', () => {
      this.settings = { ...DEFAULT_UI_SETTINGS };
      saveUiSettings(this.settings);
      applyUiSettings(this.settings);
      this.syncSettings();
    });

    window.addEventListener('keydown', event => this.onKeyDown(event));
    this.syncGender();
    this.syncOutfits();
    this.syncSettings();
  }

  show() {
    this.root.hidden = false;
    this.showHome();
  }

  private showHome() {
    this.confirmDelete = null;
    this.refreshHome();
    this.showView('home');
  }

  private refreshHome() {
    const latest = latestSlot();
    const summary = latest ? listSlots().find(entry => entry.slot === latest) : null;
    this.continueButton.disabled = !latest;
    setText(this.continueMeta, latest && summary
      ? `Slot ${latest} · ${summaryLine(summary)}`
      : 'No saves yet');
  }

  private showView(view: MenuView) {
    this.currentView = view;
    for (const name of Object.keys(this.views) as MenuView[]) {
      this.views[name].hidden = name !== view;
    }
    this.focusView(view);
  }

  private focusView(view: MenuView) {
    if (view === 'home') {
      (this.continueButton.disabled ? get('menu-new') : this.continueButton).focus({ preventScroll: true });
      return;
    }
    if (view === 'new') {
      const selected = this.newSlots.querySelector<HTMLButtonElement>('.slot-option[aria-pressed="true"]');
      (selected ?? this.seedInput).focus({ preventScroll: true });
      return;
    }
    const panel = this.views[view];
    const target = panel.querySelector<HTMLElement>('button:not([disabled]), input:not([disabled])');
    (target ?? panel).focus({ preventScroll: true });
  }

  private openNew() {
    const slots = listSlots();
    const empty = slots.find(entry => !entry.exists);
    this.selectedSlot = empty?.slot ?? this.selectedSlot;
    this.seedInput.value = '';
    this.renderNewSlots();
    this.showView('new');
  }

  private renderNewSlots() {
    const summaries = listSlots();
    const buttons = summaries.map(summary => {
      const button = element('button', 'slot-option');
      button.type = 'button';
      button.dataset.slot = String(summary.slot);
      button.setAttribute('aria-pressed', String(summary.slot === this.selectedSlot));
      button.setAttribute('aria-label', `Slot ${summary.slot}: ${summary.exists ? summaryLine(summary) : 'empty'}`);
      button.append(
        element('span', 'slot-option-name', `Slot ${summary.slot}`),
        element('span', 'slot-option-meta', summary.exists ? summaryLine(summary) : 'Empty'),
      );
      button.addEventListener('click', () => {
        this.selectedSlot = summary.slot;
        this.renderNewSlots();
        this.focusSelectedSlot();
      });
      return button;
    });
    this.newSlots.replaceChildren(...buttons);
    this.updateReplaceNotice(summaries);
  }

  private focusSelectedSlot() {
    this.newSlots.querySelector<HTMLButtonElement>(`.slot-option[data-slot="${this.selectedSlot}"]`)
      ?.focus({ preventScroll: true });
  }

  private updateReplaceNotice(summaries: SlotSummary[]) {
    const selected = summaries.find(entry => entry.slot === this.selectedSlot);
    if (!selected?.exists) {
      this.replaceNotice.hidden = true;
      this.replaceNotice.textContent = '';
      return;
    }
    this.replaceNotice.hidden = false;
    this.replaceNotice.textContent =
      `Starting will overwrite Slot ${selected.slot} (${summaryLine(selected)}).`;
  }

  private setGender(gender: Gender) {
    this.gender = gender;
    this.syncGender();
  }

  private syncGender() {
    setPressed(get('menu-gender-male'), this.gender === 'male');
    setPressed(get('menu-gender-female'), this.gender === 'female');
  }

  private buildOutfits() {
    const field = element('div', 'menu-field');
    const picker = element('div', 'outfit-picker');
    picker.setAttribute('role', 'group');
    picker.setAttribute('aria-label', 'Starting outfit');
    for (const outfit of OUTFITS) {
      const button = element('button', 'outfit-option');
      button.type = 'button';
      button.dataset.outfit = outfit.id;
      button.setAttribute('aria-pressed', 'false');
      button.append(
        element('span', 'outfit-option-name', outfit.name),
        element('span', 'outfit-option-desc', outfit.description),
      );
      button.addEventListener('click', () => this.setOutfit(outfit.id));
      picker.append(button);
      this.outfitButtons.set(outfit.id, button);
    }
    picker.addEventListener('keydown', event => this.onOutfitKeyDown(event));
    field.append(element('span', 'menu-label', 'Starting outfit'), picker);
    const actions = this.views.new.querySelector('.menu-panel-actions');
    this.views.new.insertBefore(field, actions);
  }

  private setOutfit(outfit: OutfitId) {
    this.outfit = outfit;
    this.syncOutfits();
    this.outfitButtons.get(outfit)?.focus({ preventScroll: true });
  }

  private syncOutfits() {
    for (const [id, button] of this.outfitButtons) setPressed(button, id === this.outfit);
  }

  private onOutfitKeyDown(event: KeyboardEvent) {
    const current = OUTFITS.findIndex(entry => entry.id === this.outfit);
    let next = current;
    if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = (current + OUTFITS.length - 1) % OUTFITS.length;
    else if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = (current + 1) % OUTFITS.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = OUTFITS.length - 1;
    else return;
    event.preventDefault();
    this.setOutfit(OUTFITS[next].id);
  }

  private startNewGame() {
    const raw = this.seedInput.value.trim();
    const parsed = Number(raw);
    const seed = raw !== '' && Number.isSafeInteger(parsed) && parsed >= 0 ? parsed : randomSeed();
    saveGender(this.gender);
    saveSlot(this.selectedSlot, createNewSave(seed, this.outfit));
    saveSession(this.selectedSlot);
    location.reload();
  }

  private continueLatest() {
    const slot = latestSlot();
    if (!slot) return;
    saveSession(slot);
    location.reload();
  }

  private openLoad() {
    this.confirmDelete = null;
    this.renderSlots();
    this.showView('load');
  }

  private renderSlots() {
    const summaries = listSlots();
    const rows = summaries.map(summary => {
      const row = element('article', 'slot-row');
      row.dataset.slot = String(summary.slot);
      const info = element('div', 'slot-info');
      info.append(element('h3', 'slot-title', `Slot ${summary.slot}`));
      if (summary.exists) {
        info.append(
          element('p', 'slot-meta', `${summaryLine(summary)} · ${summary.items ?? 0} items`),
          element('p', 'slot-date', `Updated ${formatDate(summary.updatedAt)}`),
        );
      } else {
        info.append(element('p', 'slot-meta', 'Empty slot'));
      }
      row.append(info);

      const actions = element('div', 'slot-actions');
      if (this.confirmDelete === summary.slot) {
        actions.append(element('span', 'slot-confirm', 'Delete this save?'));
        const confirm = element('button', 'menu-button menu-small menu-danger', 'Delete');
        confirm.type = 'button';
        confirm.addEventListener('click', () => {
          deleteSlot(summary.slot);
          if (loadSession()?.slot === summary.slot) clearSession();
          this.confirmDelete = null;
          this.renderSlots();
          this.focusView('load');
        });
        const cancel = element('button', 'menu-button menu-small', 'Cancel');
        cancel.type = 'button';
        cancel.addEventListener('click', () => {
          this.confirmDelete = null;
          this.renderSlots();
          this.slotsList.querySelector<HTMLButtonElement>(
            `.slot-row[data-slot="${summary.slot}"] [data-action="delete"]`,
          )?.focus({ preventScroll: true });
        });
        actions.append(confirm, cancel);
      } else {
        const load = element('button', 'menu-button menu-small menu-primary', 'Load');
        load.type = 'button';
        load.disabled = !summary.exists;
        load.dataset.action = 'load';
        load.setAttribute('aria-label', `Load slot ${summary.slot}`);
        load.addEventListener('click', () => {
          saveSession(summary.slot);
          location.reload();
        });
        const remove = element('button', 'menu-button menu-small menu-danger', 'Delete');
        remove.type = 'button';
        remove.disabled = !summary.exists;
        remove.dataset.action = 'delete';
        remove.setAttribute('aria-label', `Delete slot ${summary.slot}`);
        remove.addEventListener('click', () => {
          this.confirmDelete = summary.slot;
          this.renderSlots();
          this.slotsList.querySelector<HTMLButtonElement>(
            `.slot-row[data-slot="${summary.slot}"] .menu-danger`,
          )?.focus({ preventScroll: true });
        });
        actions.append(load, remove);
      }
      row.append(actions);
      return row;
    });
    this.slotsList.replaceChildren(...rows);
  }

  private openSettings() {
    this.syncSettings();
    this.showView('settings');
  }

  private setSetting(key: keyof UiSettings, value: boolean) {
    this.settings = { ...this.settings, [key]: value };
    saveUiSettings(this.settings);
    applyUiSettings(this.settings);
    this.syncSettings();
  }

  private syncSettings() {
    for (const [id, key] of SETTING_KEYS) {
      const control = get(id);
      const enabled = this.settings[key];
      setPressed(control, enabled);
      setText(control.querySelector('strong')!, enabled ? 'On' : 'Off');
      control.setAttribute('aria-label', `${control.querySelector('span')!.textContent}: ${enabled ? 'on' : 'off'}`);
    }
  }

  private onKeyDown(event: KeyboardEvent) {
    if (this.root.hidden) return;
    if (event.key === 'Escape') {
      if (this.currentView !== 'home') {
        event.preventDefault();
        this.showHome();
      }
      return;
    }
    if (event.key !== 'Tab') return;
    const focusable = Array.from(this.root.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled])'))
      .filter(node => !node.closest('[hidden]'));
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }
}

export function showMenu() {
  new Menu().show();
}
