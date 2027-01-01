import { HOTBAR_SIZE } from '../inventory';
import type { Hud } from '../ui/hud';
import type { PanelTab } from '../ui/panel/types';
import { SPRINT_MIN_HOLD } from './locomotion';

export interface ControlState {
  keys: Set<string>;
  controlDown: boolean;
  controlCombo: boolean;
  jogLatch: boolean;
  shiftHeldTime: number;
  shiftTracked: boolean;
}

export interface PointerState { x: number; y: number; inside: boolean }

export interface InputDeps {
  control: ControlState;
  pointer: PointerState;
  hud: Hud;
  canvas: HTMLCanvasElement;
  ready(): boolean;
  toggleInventory(tab?: PanelTab): void;
  toggleHelp(): void;
  helpOpen(): boolean;
  closeHelp(): void;
  toggleQuests(): void;
  questsOpen(): boolean;
  closeQuests(): void;
  openPause(): void;
  closePause(): void;
  pauseOpen(): boolean;
  toggleMute(): void;
  toggleFlashlight(): void;
  jump(): void;
  toggleCrouch(): void;
  interact(): void;
  reload(): void;
  selectSlot(index: number): void;
  attack(): void;
  hover(x: number, y: number): void;
  zoomBy(delta: number): void;
  persist(): void;
}

function isEditableTarget(target: EventTarget | null) {
  return target instanceof HTMLElement && (target.isContentEditable ||
    target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement);
}

export function bindInput(deps: InputDeps) {
  const { control, pointer, hud, canvas } = deps;
  const { keys } = control;

  addEventListener('focusin', e => {
    if (isEditableTarget(e.target)) {
      keys.clear();
      control.controlDown = false;
      control.controlCombo = false;
      control.shiftHeldTime = 0;
      control.shiftTracked = false;
    }
  });

  addEventListener('keydown', e => {
    if (e.defaultPrevented) return;
    const key = e.key.toLowerCase();
    if (key === 'control') {
      if (isEditableTarget(e.target) || deps.pauseOpen() || hud.isExtractionOpen) return;
      e.preventDefault();
      if (!e.repeat) {
        control.controlDown = true;
        control.controlCombo = false;
      }
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) {
      if (e.ctrlKey) control.controlCombo = true;
      return;
    }
    if (isEditableTarget(e.target)) return;
    if (hud.isExtractionOpen) {
      if (key === 'escape') {
        e.preventDefault();
        if (!e.repeat) hud.closeExtractionSummary();
      }
      return;
    }
    if (deps.pauseOpen() && !deps.helpOpen() && key !== 'h') {
      if (key === 'escape') {
        e.preventDefault();
        if (!e.repeat) deps.closePause();
      } else if (key === 'tab') {
        e.preventDefault();
      }
      return;
    }
    if (deps.questsOpen()) {
      if (key === 'escape' || key === 'j') {
        e.preventDefault();
        if (!e.repeat) deps.closeQuests();
        return;
      }
      if (['w', 'a', 's', 'd', 'shift'].includes(key)) {
        if (!deps.ready()) return;
        if (key === 'shift' && !e.repeat && !keys.has('shift')) {
          control.shiftHeldTime = 0;
          control.shiftTracked = true;
        }
        keys.add(key);
        return;
      }
      const onButton = e.target instanceof HTMLButtonElement;
      if (key === 'tab' || (key === ' ' && !onButton)) e.preventDefault();
      return;
    }
    if (key === 'h') {
      e.preventDefault();
      deps.toggleHelp();
      return;
    }
    if (deps.helpOpen()) {
      if (key === 'escape') {
        e.preventDefault();
        deps.closeHelp();
      } else if (key === 'tab' || key === ' ') {
        e.preventDefault();
      }
      return;
    }
    if (key === 'j') {
      e.preventDefault();
      if (!e.repeat) deps.toggleQuests();
      return;
    }
    const onButton = e.target instanceof HTMLButtonElement;
    const spaceOnPanel = onButton && hud.isOpen;
    // Tab belongs to the inventory; Space jumps during play and activates buttons with a panel open.
    if (key === 'tab' || (key === ' ' && !spaceOnPanel)) e.preventDefault();
    if (!deps.ready()) return;
    if (['w', 'a', 's', 'd', 'shift'].includes(key)) {
      // WASD still moves the character with the inventory, crafting or container open.
      if (key === 'shift' && !e.repeat && !keys.has('shift')) {
        control.shiftHeldTime = 0;
        control.shiftTracked = true;
      }
      keys.add(key);
      return;
    }
    if (e.repeat) return;
    if (key === 'escape' && hud.isMarketOpen) {
      e.preventDefault();
      hud.closeMarket();
      return;
    }
    const digit = Number(key);
    if (key === 'tab' || key === 'i' || (key === 'escape' && hud.isOpen)) {
      deps.toggleInventory();
    } else if (key === 'escape') {
      deps.openPause();
    } else if (key === 'c') {
      deps.toggleInventory('crafting');
    } else if ((key === ' ' || e.code === 'Space') && !spaceOnPanel) {
      deps.jump();
    } else if (key === 'm') {
      deps.toggleMute();
    } else if (key === 'f') {
      deps.toggleFlashlight();
    } else if (Number.isInteger(digit) && digit >= 1 && digit <= HOTBAR_SIZE) {
      if (hud.isOpen) hud.assignHovered(digit - 1);
      else if (!hud.isMarketOpen) deps.selectSlot(digit - 1);
    } else if (key === 'e' && !hud.isOpen && !hud.isMarketOpen) {
      deps.interact();
    } else if (key === 'r') {
      deps.reload();
    }
  });

  addEventListener('keyup', e => {
    const key = e.key.toLowerCase();
    keys.delete(key);
    if (key === 'shift' && control.shiftTracked) {
      // A quick Shift tap toggles jogging; holding is sprint and does not change jogging.
      if (control.shiftHeldTime < SPRINT_MIN_HOLD) control.jogLatch = !control.jogLatch;
      control.shiftHeldTime = 0;
      control.shiftTracked = false;
    }
    if (key === 'control' && control.controlDown) {
      control.controlDown = false;
      if (!control.controlCombo) deps.toggleCrouch();
    }
  });

  addEventListener('blur', () => {
    keys.clear();
    control.controlDown = false;
    control.controlCombo = false;
    control.shiftHeldTime = 0;
    control.shiftTracked = false;
  });
  addEventListener('pagehide', () => deps.persist());

  canvas.addEventListener('wheel', e => {
    if (hud.isModalOpen) return;
    e.preventDefault();
    deps.zoomBy(e.deltaY * 0.01);
  }, { passive: false });

  canvas.addEventListener('pointermove', e => {
    pointer.x = e.clientX;
    pointer.y = e.clientY;
    pointer.inside = true;
    deps.hover(e.clientX, e.clientY);
  });
  canvas.addEventListener('pointerleave', () => {
    pointer.inside = false;
    hud.hideWorldTip();
    canvas.style.cursor = '';
  });
  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 0 || hud.isModalOpen) return;
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    deps.attack();
  });
}
