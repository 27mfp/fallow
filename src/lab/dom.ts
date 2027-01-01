import { getFallbackIcon } from '../ui/icons/item-glyphs';
import { icon, type UiIcon } from '../ui/icons/ui-glyphs';

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, className = '', text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function iconAt(name: UiIcon, size = 16): SVGSVGElement {
  const svg = icon(name);
  svg.style.width = `${size}px`;
  svg.style.height = `${size}px`;
  return svg;
}

export function itemImage(id: string): HTMLImageElement {
  const image = el('img', 'item-icon');
  image.src = getFallbackIcon(id);
  image.alt = '';
  image.draggable = false;
  return image;
}

export function normalize(value: string) {
  return value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
}
