const number = new Intl.NumberFormat('pt-PT', { maximumFractionDigits: 2 });
export const formatNumber = (value: number) => number.format(value);
export const kg = (weight: number) => `${number.format(weight)} kg`;

export function get<T extends HTMLElement = HTMLElement>(id: string) {
  return document.getElementById(id) as T;
}

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, value = '', className = '') {
  const element = document.createElement(tag);
  if (value) element.textContent = value;
  if (className) element.className = className;
  return element;
}

export function button(label: string, action: () => void, key?: string, disabled = false) {
  const element = el('button', label);
  element.type = 'button';
  element.disabled = disabled;
  if (key) element.dataset.action = key;
  element.addEventListener('click', action);
  return element;
}

export function image(src: string) {
  const element = el('img', '', 'item-icon');
  element.src = src;
  element.alt = '';
  element.draggable = false; // O arrasto pertence ao slot, não à imagem.
  return element;
}

export function setText(element: Element, value: string) {
  if (element.textContent !== value) element.textContent = value;
}

export function setPressed(element: Element, state: boolean) {
  const value = String(state);
  if (element.getAttribute('aria-pressed') !== value) element.setAttribute('aria-pressed', value);
}

/** Substitui o conteúdo e mantém o foco e o deslocamento do controlo equivalente. */
export function replaceContents(container: HTMLElement, children: (HTMLElement | DocumentFragment)[]) {
  const focused = document.activeElement;
  const action = focused instanceof HTMLElement && container.contains(focused) ? focused.dataset.action : undefined;
  const scroll = container.scrollTop;
  container.replaceChildren(...children);
  container.scrollTop = scroll;
  if (!action) return;
  const target = Array.from(container.querySelectorAll<HTMLElement>('[data-action]'))
    .find(control => control.dataset.action === action && !control.matches(':disabled'));
  (target ?? get('inventory')).focus({ preventScroll: true });
}
