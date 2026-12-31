import { type Inventory, type Vitals } from './inventory';
import { ITEMS, type ItemCategory, type ItemId } from './items';

const VITAL_LABELS: Record<keyof Vitals, string> = {
  hp: 'Vida', stamina: 'Stamina', hunger: 'Fome', thirst: 'Sede', energy: 'Energia',
};
const CATEGORY_LABELS: Record<ItemCategory, string> = {
  weapon: 'Armas', consumable: 'Consumíveis', material: 'Materiais e ferramentas', loot: 'Outros itens',
};
const weightFormat = new Intl.NumberFormat('pt-PT', { maximumFractionDigits: 2 });
const kg = (weight: number) => weightFormat.format(weight) + ' kg';

function button(label: string, action: () => void) {
  const element = document.createElement('button');
  element.type = 'button';
  element.textContent = label;
  element.addEventListener('click', action);
  return element;
}

function setText(element: HTMLElement, value: string) {
  if (element.textContent !== value) element.textContent = value;
}

interface HudActions {
  slot: (index: number) => void;
  equip: (id: ItemId) => void;
  use: (id: ItemId) => void;
  drop: (id: ItemId) => void;
  toggle: () => void;
}

export class Hud {
  private root = document.querySelector<HTMLElement>('#hud')!;
  private panel = document.querySelector<HTMLElement>('#inventory')!;
  private list = document.querySelector<HTMLElement>('#item-list')!;
  private weight = document.querySelector<HTMLElement>('#carry-weight')!;
  private weightPanel = document.querySelector<HTMLElement>('#panel-weight')!;
  private prompt = document.querySelector<HTMLElement>('#interaction')!;
  private action = document.querySelector<HTMLElement>('#equipped')!;
  private ammo = document.querySelector<HTMLElement>('#ammo')!;
  private messages = document.querySelector<HTMLElement>('#toasts')!;
  private damage = document.querySelector<HTMLElement>('#damage')!;
  private openButton = document.querySelector<HTMLButtonElement>('#inventory-toggle')!;
  private closeButton = document.querySelector<HTMLButtonElement>('#inventory-close')!;
  private slots: HTMLButtonElement[] = [];
  private vitals = new Map<keyof Vitals, { bar: HTMLMeterElement; value: HTMLElement }>();
  private lastRevision = -1;

  constructor(private inventory: Inventory, private actions: HudActions) {
    const stats = document.querySelector<HTMLElement>('#vitals')!;
    for (const [id, label] of Object.entries(VITAL_LABELS) as [keyof Vitals, string][]) {
      const row = document.createElement('div');
      row.className = `vital vital-${id}`;
      const name = document.createElement('span');
      name.textContent = label;
      const value = document.createElement('span');
      value.className = 'vital-value';
      const bar = document.createElement('meter');
      bar.max = 100;
      bar.setAttribute('aria-label', label);
      row.append(name, value, bar);
      stats.append(row);
      this.vitals.set(id, { bar, value });
    }
    const hotbar = document.querySelector<HTMLElement>('#hotbar')!;
    for (let i = 0; i < 5; i++) {
      const slot = button('', () => actions.slot(i));
      const key = document.createElement('kbd');
      key.textContent = String(i + 1);
      const name = document.createElement('span');
      name.className = 'slot-name';
      const quantity = document.createElement('span');
      quantity.className = 'slot-quantity';
      slot.append(key, name, quantity);
      hotbar.append(slot);
      this.slots.push(slot);
    }
    this.openButton.addEventListener('click', actions.toggle);
    this.closeButton.addEventListener('click', actions.toggle);
    this.panel.addEventListener('keydown', event => {
      if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
      const buttons = Array.from(this.panel.querySelectorAll<HTMLButtonElement>('button:not(:disabled)'));
      const index = buttons.findIndex(control => control === document.activeElement);
      const offset = event.key === 'ArrowDown' ? 1 : -1;
      buttons[(index + offset + buttons.length) % buttons.length]?.focus();
      event.preventDefault();
    });
    this.root.hidden = false;
  }

  get isOpen() { return !this.panel.hidden; }

  toggle() {
    this.panel.hidden = this.isOpen;
    this.openButton.setAttribute('aria-expanded', String(this.isOpen));
    if (this.isOpen) {
      this.renderItems();
      this.closeButton.focus();
    } else {
      this.openButton.focus();
    }
    this.root.classList.toggle('inventory-open', this.isOpen);
    return this.isOpen;
  }

  update(prompt: string | null, damage: number) {
    this.prompt.hidden = !prompt || this.isOpen;
    if (prompt) setText(this.prompt.lastElementChild as HTMLElement, prompt);
    this.damage.style.opacity = String(damage);
    for (const [id, { bar, value }] of this.vitals) {
      const next = Math.ceil(this.inventory.vitals[id]);
      if (bar.value !== next) bar.value = next;
      setText(value, String(next));
    }
    const equipped = this.inventory.equipped;
    const ranged = equipped && ITEMS[equipped].weapon?.kind === 'ranged';
    setText(this.ammo, ranged ? `Balas ${this.inventory.ammo} · [R] Abrir caixa` : `Balas ${this.inventory.ammo}`);
    if (this.lastRevision === this.inventory.revision) return;
    this.lastRevision = this.inventory.revision;
    const weight = `${weightFormat.format(this.inventory.getTotalWeight())} / ${kg(this.inventory.maxWeight)}`;
    setText(this.weight, weight);
    setText(this.weightPanel, weight);
    setText(this.action, equipped ? ITEMS[equipped].name : 'Punhos');
    for (const [index, slot] of this.slots.entries()) {
      const id = this.inventory.slot(index);
      const name = id ? ITEMS[id].name : 'Vazio';
      const active = Boolean(id && id === equipped);
      slot.classList.toggle('active', active);
      slot.setAttribute('aria-pressed', String(active));
      slot.disabled = !id;
      setText(slot.querySelector('.slot-name')!, name);
      setText(slot.querySelector('.slot-quantity')!, id && !ITEMS[id].weapon ? `×${this.inventory.countItem(id)}` : '');
    }
    if (this.isOpen) this.renderItems();
  }

  toast(message: string) {
    if (this.messages.lastElementChild?.textContent === message) return;
    const element = document.createElement('div');
    element.textContent = message;
    this.messages.append(element);
    if (this.messages.children.length > 3) this.messages.firstElementChild?.remove();
    setTimeout(() => element.remove(), 3300);
  }

  private renderItems() {
    const previousFocus = (document.activeElement as HTMLElement | null)?.dataset.action;
    const scroll = this.list.scrollTop;
    this.list.replaceChildren();
    const counts = new Map<ItemId, number>();
    for (const { id, quantity } of this.inventory.snapshot().stacks) {
      counts.set(id, (counts.get(id) ?? 0) + quantity);
    }
    if (!counts.size) {
      this.list.textContent = 'Inventário vazio.';
      if (previousFocus) this.closeButton.focus();
      return;
    }
    for (const [category, label] of Object.entries(CATEGORY_LABELS)) {
      const items = [...counts].filter(([id]) => ITEMS[id].category === category);
      if (!items.length) continue;
      const group = document.createElement('section');
      const heading = document.createElement('h2');
      heading.textContent = label;
      group.append(heading);
      for (const [id, quantity] of items) {
        const item = ITEMS[id];
        const article = document.createElement('article');
        const name = document.createElement('h3');
        name.textContent = item.name;
        const info = document.createElement('span');
        info.className = 'item-quantity';
        info.textContent = `×${quantity} · ${kg(item.weight * quantity)}`;
        const details = document.createElement('p');
        details.textContent = item.description;
        const actions = document.createElement('div');
        actions.className = 'item-actions';
        const addAction = (label: string, action: () => void, disabled = false) => {
          const element = button(label, action);
          element.dataset.action = `${id}-${label}`;
          element.disabled = disabled;
          element.setAttribute('aria-label', `${label} · ${item.name}`);
          actions.append(element);
        };
        if (item.weapon) {
          const active = id === this.inventory.equipped;
          addAction(active ? 'Equipada' : 'Equipar', () => this.actions.equip(id), active);
        }
        if (item.consume || id === 'ammo_box') addAction('Usar', () => this.actions.use(id));
        addAction('Largar', () => this.actions.drop(id));
        article.append(name, info, details, actions);
        group.append(article);
      }
      this.list.append(group);
    }
    this.list.scrollTop = scroll;
    if (previousFocus) {
      const nextFocus = Array.from(this.list.querySelectorAll('button')).find(el => el.dataset.action === previousFocus);
      (nextFocus ?? this.closeButton).focus({ preventScroll: true });
    }
  }
}
