import { FISTS } from '../../combat';

export function weaponDamage(weapon: typeof FISTS) {
  return weapon.kind === 'ranged' && weapon.pellets ? `${weapon.damage} ×${weapon.pellets}` : String(weapon.damage);
}

export function heading(title: string, note = '') {
  const element = document.createElement('h3');
  element.className = 'group-title';
  element.textContent = title;
  if (note) {
    const small = document.createElement('small');
    small.textContent = note;
    element.append(small);
  }
  return element;
}

export function centre(element: Element) {
  const box = element.getBoundingClientRect();
  return { x: box.left + box.width / 2, y: box.top + box.height / 2 };
}

export function place(element: HTMLElement, x: number, y: number) {
  element.style.left = `${Math.max(8, Math.min(x, innerWidth - element.offsetWidth - 8))}px`;
  element.style.top = `${Math.max(8, Math.min(y, innerHeight - element.offsetHeight - 8))}px`;
}
