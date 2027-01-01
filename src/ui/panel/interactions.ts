import { button, el, image } from '../../dom';
import type { Inventory } from '../../inventory';
import { ITEMS } from '../../items';
import { canTransfer } from '../../transfer';
import { icon, type UiIcon } from '../icons/ui-glyphs';
import { centre, place } from './format';
import type { SlotBuilder } from './slots';
import type { PanelState } from './state';
import type { MenuEntry, PanelActions } from './types';

/** Drag, click, keyboard, tooltip and options menu for the panel. */
export class PanelInteractions {
  private drag: import('../../transfer').ItemSource | null = null;
  private dropElement: Element | null = null;

  constructor(
    private root: HTMLElement,
    private tooltip: HTMLElement,
    private menu: HTMLElement,
    private state: PanelState,
    private slots: SlotBuilder,
    private inventory: Inventory,
    private actions: PanelActions,
  ) {}

  get isDragging() { return this.drag !== null; }

  listen() {
    this.root.addEventListener('dragstart', event => {
      const hit = this.slots.find(event.target, node => node.source);
      if (!hit || !event.dataTransfer) return;
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', ITEMS[hit.value.id].name);
      const picture = hit.element.querySelector('img');
      if (picture) event.dataTransfer.setDragImage(picture, picture.width / 2, picture.height / 2);
      this.closeMenu();
      this.hideTip();
      this.drag = hit.value;
      this.root.classList.add('dragging');
      hit.element.classList.add('drag-source');
      for (const element of [this.root, ...this.root.querySelectorAll<HTMLElement>('[data-node]')]) {
        const targets = this.slots.nodeOf(element)?.targets;
        if (targets?.some(target => canTransfer(hit.value, target, this.inventory))) element.classList.add('can-drop');
      }
    });
    this.root.addEventListener('dragover', event => {
      const hit = this.dropTarget(event.target);
      this.highlight(hit?.element ?? null);
      if (!hit) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
    });
    this.root.addEventListener('dragleave', event => {
      if (!(event.relatedTarget instanceof Node) || !this.root.contains(event.relatedTarget)) this.highlight(null);
    });
    this.root.addEventListener('drop', event => {
      const source = this.drag;
      const hit = this.dropTarget(event.target);
      event.preventDefault();
      this.endDrag();
      if (source && hit) this.actions.transfer(source, hit.value);
    });
    this.root.addEventListener('dragend', () => this.endDrag());

    this.root.addEventListener('click', event => {
      const hit = this.slots.find(event.target, node => node.click);
      if (hit) hit.value();
    });
    this.root.addEventListener('dblclick', event => {
      const hit = this.slots.find(event.target, node => node.source);
      // In weapon and shortcut slots the first click already acted.
      if (!hit || this.slots.nodeOf(hit.element)?.click || (event.target as Element).closest('button')) return;
      this.hideTip();
      this.slots.primary(hit.value)?.run();
    });
    this.root.addEventListener('contextmenu', event => {
      event.preventDefault();
      const hit = this.slots.find(event.target, node => node.menu);
      if (hit) this.openMenu(hit.value(), hit.element, event.clientX, event.clientY);
      else this.closeMenu();
    });
    this.root.addEventListener('pointerover', event => this.hover(event.target));
    this.root.addEventListener('pointerleave', () => this.hideTip());
    this.root.addEventListener('focusin', event => {
      if (event.target instanceof Element && event.target.matches(':focus-visible')) this.hover(event.target);
    });
    this.root.addEventListener('scroll', () => this.hideTip(), true);
    // A user wheel scroll dismisses the menu; focus-driven scrolling must not close it.
    this.root.addEventListener('wheel', () => this.closeMenu(), { capture: true, passive: true });
    addEventListener('pointerdown', event => {
      if (!(event.target instanceof Node && this.menu.contains(event.target))) this.closeMenu();
    }, true);
    this.root.addEventListener('keydown', event => this.navigate(event, this.root));
    this.menu.addEventListener('keydown', event => this.navigate(event, this.menu));
    this.menu.addEventListener('contextmenu', event => event.preventDefault());
  }

  private dropTarget(start: EventTarget | null) {
    const source = this.drag;
    return source && this.slots.find(start, node => node.targets?.find(target => canTransfer(source, target, this.inventory)));
  }

  private highlight(element: Element | null) {
    if (element === this.dropElement) return;
    this.dropElement?.classList.remove('drop-over');
    element?.classList.add('drop-over');
    this.dropElement = element;
  }

  endDrag() {
    this.drag = null;
    this.highlight(null);
    this.root.classList.remove('dragging');
    for (const element of this.root.querySelectorAll('.can-drop, .drag-source')) {
      element.classList.remove('can-drop', 'drag-source');
    }
  }

  /** Enter or Space opens the options. Arrow keys find the nearest control in that direction. */
  private navigate(event: KeyboardEvent, scope: HTMLElement) {
    const current = event.target instanceof HTMLElement ? event.target : scope;
    if ((event.key === 'Enter' || event.key === ' ') && current.matches('.tile')) {
      event.preventDefault();
      const node = this.slots.nodeOf(current);
      const box = current.getBoundingClientRect();
      if (node?.click) node.click();
      else if (node?.menu) this.openMenu(node.menu(), current, box.left + box.width / 2, box.bottom, true);
      return;
    }
    const direction = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[event.key];
    if (!direction) return;
    event.preventDefault();
    const [dx, dy] = direction;
    const from = current === scope ? { x: 0, y: 0 } : centre(current);
    let best: HTMLElement | null = null;
    let distance = Infinity;
    for (const control of scope.querySelectorAll<HTMLElement>('button:not(:disabled), [role="button"]')) {
      if (control === current || !control.offsetParent) continue;
      const to = centre(control);
      const along = (to.x - from.x) * dx + (to.y - from.y) * dy;
      const across = Math.abs((to.x - from.x) * dy) + Math.abs((to.y - from.y) * dx);
      if (along < 2 && current !== scope) continue;
      const score = along + across * 2.5;
      if (score >= distance) continue;
      best = control;
      distance = score;
    }
    best?.focus();
  }

  hover(target: EventTarget | null) {
    if (this.drag || !this.menu.hidden) return;
    const hit = this.slots.find(target, node => node.tip);
    if (hit?.element === this.state.hovered) return;
    if (!hit) {
      this.hideTip();
      return;
    }
    const { title, meta, body, lines = [], hint } = hit.value;
    this.state.hovered = hit.element;
    const parts = [el('strong', title)];
    if (meta) parts.push(el('span', meta, 'tip-meta'));
    if (body) parts.push(el('p', body));
    for (const text of lines) parts.push(el('span', text, 'tip-line'));
    if (hint) parts.push(el('span', hint, 'tip-hint'));
    this.tooltip.replaceChildren(...parts);
    this.tooltip.hidden = false;
    const anchor = hit.element.getBoundingClientRect();
    // Outside the panel, so it does not cover neighbouring slots.
    const zone = (hit.element.closest('.side-panel, #ground-panel') ?? hit.element).getBoundingClientRect();
    const right = zone.right + 8 + this.tooltip.offsetWidth < innerWidth;
    place(this.tooltip, right ? zone.right + 8 : zone.left - 8 - this.tooltip.offsetWidth, anchor.top);
  }

  hideTip() {
    this.state.hovered = null;
    this.tooltip.hidden = true;
  }

  openMenu(entries: MenuEntry[], anchor: HTMLElement, x: number, y: number, focus = false) {
    this.hideTip();
    const returnFocus = anchor.dataset.action;
    const controls = entries.map(entry => {
      const control = button('', () => {
        this.closeMenu();
        entry.run();
        const next = returnFocus && Array.from(this.root.querySelectorAll<HTMLElement>('[data-action]'))
          .find(element => element.dataset.action === returnFocus && element.tabIndex >= 0);
        (next || this.root).focus({ preventScroll: true });
      });
      control.setAttribute('role', 'menuitem');
      if (entry.image) control.append(image(entry.image));
      else if (entry.icon) control.append(icon(entry.icon as UiIcon));
      control.append(el('span', entry.label));
      return control;
    });
    this.menu.replaceChildren(...controls.length ? controls : [el('p', 'No weapons or consumables to assign.')]);
    this.menu.hidden = false;
    place(this.menu, x, y);
    if (focus) controls[0]?.focus();
  }

  closeMenu() { this.menu.hidden = true; }
}
