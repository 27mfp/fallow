import * as THREE from 'three';
import { instantiate, type ModelAsset, type Models } from './assets';
import { isItemId, ITEMS, type ItemId } from './items';

// ── Interface: traço de 24×24 na cor do texto ─────────────────────────────

const UI = {
  heart: '<path d="M12 20.2S3.6 15.3 3.6 9.3A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 8.4 2.3c0 6-8.4 10.9-8.4 10.9Z"/>',
  bolt: '<path d="M13.4 2.8 5.2 13.6h5.6l-1 7.6 8.6-11.4h-5.8Z"/>',
  food: '<path d="M7.6 3v18M4.6 3v4.4a3 3 0 0 0 6 0V3M16.8 21v-7.4M16.8 13.6c-2-.4-2.8-2.4-2.8-5s1.2-5 2.8-5.6Z"/>',
  drop: '<path d="M12 3s6.4 6.9 6.4 11.3a6.4 6.4 0 0 1-12.8 0C5.6 9.9 12 3 12 3Z"/>',
  moon: '<path d="M19.6 14.4A8 8 0 0 1 9.6 4.4a8 8 0 1 0 10 10Z"/>',
  shield: '<path d="M12 3 5 5.6v5.6c0 4.6 3 7.8 7 9.8 4-2 7-5.2 7-9.8V5.6Z"/>',
  weight: '<path d="M6.8 9.2h10.4l2.6 11H4.2ZM12 9.2a2.9 2.9 0 1 0 0-5.8 2.9 2.9 0 0 0 0 5.8Z"/>',
  backpack: '<path d="M6 10a6 6 0 0 1 12 0v10.4H6ZM9.4 4.6V3.4h5.2v1.2M9 20.4v-6h6v6M9.4 9.6h5.2M6 12.6H3.6v5.6H6M18 12.6h2.4v5.6H18"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.6v2.6M12 18.8v2.6M2.6 12h2.6M18.8 12h2.6M5.4 5.4l1.8 1.8M16.8 16.8l1.8 1.8M18.6 5.4l-1.8 1.8M7.2 16.8l-1.8 1.8"/>',
  cloud: '<path d="M7 18.4a4.2 4.2 0 0 1-.4-8.4 5.6 5.6 0 0 1 10.8 1.2 3.7 3.7 0 0 1-.4 7.2Z"/>',
  rain: '<path d="M7 14.4A4 4 0 0 1 6.6 6.4a5.6 5.6 0 0 1 10.8 1.2 3.5 3.5 0 0 1-.4 6.8ZM8.6 17.4l-1.2 3M12.6 17.4l-1.2 3M16.6 17.4l-1.2 3"/>',
  storm: '<path d="M7 13.4A4 4 0 0 1 6.6 5.4a5.6 5.6 0 0 1 10.8 1.2 3.5 3.5 0 0 1-.4 6.8M12.8 10.6 9.4 16h4.4l-2.6 5"/>',
  flashlight: '<path d="M3.4 9.4v5.2h9l3.6 2.6V6.8l-3.6 2.6ZM12.4 9.4v5.2M7 12h1.6M19 8.4l2-1.4M19.4 12h2.2M19 15.6l2 1.4"/>',
  sound: '<path d="M4 9.4v5.2h3.4l4.8 4V5.4l-4.8 4ZM15.6 9a4.4 4.4 0 0 1 0 6M18 6.4a8 8 0 0 1 0 11.2"/>',
  mute: '<path d="M4 9.4v5.2h3.4l4.8 4V5.4l-4.8 4ZM15.6 9.6l5 5M20.6 9.6l-5 5"/>',
  head: '<path d="M4 15.4c0-6 3-9.4 8-9.4s8 3.4 8 9.4M3 15.4h18v3H3ZM12 6V3.8"/>',
  face: '<path d="M2.6 9.4h18.8M4 9.4c0 4 1.2 6 3.8 6s3.4-2.4 3.8-4.6h.8c.4 2.2 1.2 4.6 3.8 4.6s3.8-2 3.8-6"/>',
  torso: '<path d="M8.4 3.6 3 6.8l1.8 5 2.4-1v9.6h9.6v-9.6l2.4 1 1.8-5-5.4-3.2a3.7 3.7 0 0 1-7.2 0Z"/>',
  vest: '<path d="M7.4 3.4v4.8l-2.2 2.6v9.8h13.6v-9.8l-2.2-2.6V3.4h-3l-1.6 4-1.6-4ZM5.2 14.2h13.6M9.8 14.2v6.4M14.2 14.2v6.4"/>',
  waist: '<path d="M2.6 8.8h5.6v6.4H2.6M21.4 8.8h-5.6M21.4 15.2h-5.6M8.2 7.2h7.6v9.6H8.2ZM12 12h3.8"/>',
  pouch: '<path d="M5 8.4h14v11.2H5ZM5 8.4 6.6 4.8h10.8L19 8.4l-7 5ZM12 12.4v3.4"/>',
  legs: '<path d="M6.6 3.4h10.8l1.4 17.2h-5L12 9.4l-1.8 11.2h-5ZM6.4 6.6h11.2"/>',
  feet: '<path d="M7.4 3.6h6v8.2l5.4 2.4c1.4.6 1.8 1.6 1.8 3.4H7.4ZM7.4 20.4h13.2M7.4 17.6v2.8M20.6 17.6v2.8M10.6 7.4h2.8M10.6 10.4h2.8"/>',
  hand: '<path d="M7.4 12.6V6.4a1.5 1.5 0 0 1 3 0V11V4.6a1.5 1.5 0 0 1 3 0V11V5.8a1.5 1.5 0 0 1 3 0v6.4V8.6a1.4 1.4 0 0 1 2.8 0v6c0 4-2.4 6.4-6 6.4-3 0-4.6-1.2-6-3.6l-2.8-4.6c-.8-1.6 1.2-2.6 2.2-1.4Z"/>',
  fist: '<path d="M5 11.4V8.6a1.8 1.8 0 0 1 3.5 0M8.5 9.4V7a1.8 1.8 0 0 1 3.6 0v2.4M12.1 9.4V7a1.8 1.8 0 0 1 3.6 0v2.4M15.7 9.4V8a1.7 1.7 0 0 1 3.4 0v6c0 4-2.8 6.4-6.8 6.4S5 18.2 5 14.4v-3h6.6a1.9 1.9 0 0 1 0 3.8H9.2"/>',
  gun: '<path d="M2.8 6.4h17v4.2h-7.4l-1 3H8.8l-1 6H3.6l1.6-9H2.8ZM17.4 6.4V4.8"/>',
  rifle: '<path d="M2.4 13.8V9.6h11.4l1.6 1.2h6.2M2.4 13.8l4.6-1.6h1.8l-.8 4.4h2.6l1-4.4h3.8v-1.4M11.6 12.2l1 5h2.6l-1-5M7 9.6V7.4h4.4v2.2"/>',
  holster: '<path d="M8 3.4h8.6v5L13.8 11v8.6H9.2L7 9ZM4.6 7.4h15M9 15.4h4.6"/>',
  safe: '<path d="M4 4h16v14.8H4ZM6.6 18.8v1.8M17.4 18.8v1.8M12 14.6a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4ZM12 8.2v1.6M12 13v1.6M8.8 11.4h1.6M13.6 11.4h1.6"/>',
  lock: '<path d="M5.4 10.6h13.2v9.6H5.4ZM8.2 10.6V7.4a3.8 3.8 0 0 1 7.6 0v3.2M12 14v2.8"/>',
  craft: '<path d="m13 9.8-8.6 8.6 2 2 8.6-8.6M10.4 5.2l3-2.2 7.4 7.4-2.4 2.4-2.6-2.6-1.4 1.4-3.8-3.8Z"/>',
  star: '<path d="m12 3.4 2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.8l-5.3 3 1.2-6L3.4 9.7l6-.7Z"/>',
  bench: '<path d="M2.8 9.2h18.4v3.2H2.8ZM5 12.4v8M19 12.4v8M5 17h14M7 9.2V5.6h5v3.6M15.4 9.2V6.6h2.8"/>',
  fire: '<path d="M12 3c.4 3.4 5.4 5 5.4 10a5.4 5.4 0 0 1-10.8 0c0-2 1-3.2 2-4.2.2 1.6.8 2.4 1.6 2.8C10 8.2 10.2 5.2 12 3ZM4.4 21h15.2"/>',
  flask: '<path d="M9 3.2h6M10.2 3.2v6L4.8 18.4c-.6 1.2 0 2.4 1.4 2.4h11.6c1.4 0 2-1.2 1.4-2.4L13.8 9.2v-6M7.4 14.6h9.2"/>',
  sprout: '<path d="M12 20.6v-9M12 13.8c0-4-2.6-6-7.4-6 0 4.2 2.8 6 7.4 6ZM12 11.6c0-4.4 2.8-6.8 7.6-6.8 0 4.6-3 6.8-7.6 6.8ZM6 20.6h12"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  chevron: '<path d="m6.4 9.4 5.6 5.6 5.6-5.6"/>',
  ground: '<path d="M12 3v10.6M8 9.8l4 4 4-4M3.6 16.2 12 20.8l8.4-4.6"/>',
  reload: '<path d="M19.6 12a7.6 7.6 0 1 1-2.4-5.5M19.8 3.4v4.4h-4.4"/>',
  ammo: '<path d="M5 20.4V9.6c0-2.6 1-4.8 2.2-6 1.2 1.2 2.2 3.4 2.2 6v10.8ZM14.6 20.4V9.6c0-2.6 1-4.8 2.2-6 1.2 1.2 2.2 3.4 2.2 6v10.8ZM5 16.8h4.4M14.6 16.8H19"/>',
  grid: '<path d="M4 4h6.4v6.4H4ZM13.6 4H20v6.4h-6.4ZM4 13.6h6.4V20H4ZM13.6 13.6H20V20h-6.4Z"/>',
  use: '<path d="M4.4 12.6 9.6 18 19.6 6.6"/>',
  blade: '<path d="M20.4 3.6c-6 .6-10.4 5-12 10.2l1.8 1.8c5.2-1.6 9.6-6 10.2-12ZM6.4 12.8l4.8 4.8M8.2 15.8l-4.6 4.6"/>',
  axe: '<path d="M13.6 7.4 4 19l1.6 1.4L15.4 9M11.2 5.2c3-2.4 6-2.4 8.2-1.2.6 3 .2 6-2.6 8.4l-2.8-3.2Z"/>',
  pick: '<path d="M13.2 8.4 4 18.6l1.6 1.6 9.8-9.8M7.6 4.6c5.6-1.2 11.4 4.2 11.2 11.2-1.8-4-6-8.8-11.2-11.2Z"/>',
  wrench: '<path d="M20 7.4 16.8 10.6l-3.4-3.4L16.6 4a5.4 5.4 0 0 0-6.8 6.8l-6.2 6.2 3.4 3.4 6.2-6.2A5.4 5.4 0 0 0 20 7.4Z"/>',
  chip: '<path d="M7 7h10v10H7ZM10 10h4v4h-4ZM9.6 7V3.6M14.4 7V3.6M9.6 20.4V17M14.4 20.4V17M7 9.6H3.6M7 14.4H3.6M20.4 9.6H17M20.4 14.4H17"/>',
  cross: '<path d="M9.4 4h5.2v5.4H20v5.2h-5.4V20H9.4v-5.4H4V9.4h5.4Z"/>',
  key: '<circle cx="8" cy="8" r="4.2"/><path d="m11 11 9 9M16.4 16.4l2.4-2.4M13.8 13.8l2-2"/>',
  coin: '<circle cx="12" cy="12" r="8.4"/><path d="M14.8 9.2c-.6-1-1.6-1.4-2.8-1.4-1.6 0-2.8.8-2.8 2 0 3 5.8 1.4 5.8 4.4 0 1.2-1.2 2-3 2-1.4 0-2.4-.4-3-1.4M12 6v12"/>',
  book: '<path d="M4 4.6h6.2L12 6l1.8-1.4H20v14h-6.2L12 20l-1.8-1.4H4ZM12 6v14"/>',
  bed: '<path d="M3 5.6v13M3 15.6h18v3M21 15.6v-3.2c0-1.6-1-2.6-2.6-2.6H11v5.8M7 13a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z"/>',
} as const;

export type UiIcon = keyof typeof UI;

export function icon(name: UiIcon, className = '') {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', `icon ${className}`.trim());
  svg.dataset.icon = name;
  svg.innerHTML = UI[name];
  return svg;
}

/** Troca o desenho apenas quando o estado muda. */
export function setIcon(host: Element, name: UiIcon) {
  const current = host.querySelector<SVGElement>('.icon');
  if (current?.dataset.icon === name) return;
  const next = icon(name);
  if (current) current.replaceWith(next);
  else host.prepend(next);
}

// ── Itens: silhuetas táticas de 48×48 usadas enquanto não há modelo 3D ─────

const C = {
  steel: '#a9b5b6', iron: '#66757a', dark: '#2f393b', wood: '#9c6d45', olive: '#7d8c54', moss: '#56643f',
  sand: '#c6ab7a', red: '#bd5743', blue: '#6a9bb3', denim: '#4d6b88', amber: '#dba94f', white: '#dfe3da', green: '#6f9d55',
};
const path = (fill: string, d: string) => `<path fill="${fill}" d="${d}"/>`;
const line = (stroke: string, width: number, d: string) =>
  `<path fill="none" stroke="${stroke}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" d="${d}"/>`;
const disc = (fill: string, x: number, y: number, r: number) => `<circle fill="${fill}" cx="${x}" cy="${y}" r="${r}"/>`;
const garment = (main: string, trim: string, details = '') =>
  path(main, 'M17 7 5 13l4 11 5-2v19h20V22l5 2 4-11-12-6c-1 4-4 6-7 6s-6-2-7-6Z') + line(trim, 2, 'M17 7c1 4 4 6 7 6s6-2 7-6') + details;
const trousers = (main: string, trim: string, details = '') =>
  path(main, 'M13 6h22l3 36H27l-3-23-3 23H10Z') + line(trim, 2, 'M13 11h22M24 11v8') + details;
const pack = (main: string, flap: string, scale: string) =>
  `<g transform="${scale}">${line(C.dark, 3, 'M18 9V6h12v3')}${path(main, 'M12 17c0-6 5-9 12-9s12 3 12 9v25H12Z')}${path(flap, 'M12 20c0-8 5-12 12-12s12 4 12 12l-3 4H15Z')}${path(flap, 'M16 29h16v10H16ZM7 25h4v13H7ZM37 25h4v13h-4Z')}${line(C.sand, 2, 'M20 22v5M28 22v5')}</g>`;
const longGun = (stock: string, extra = '') =>
  `<g transform="rotate(-24 24 24)">${path(stock, 'M2 21h11l4 2v5h-4L4 32H2Z')}${path(C.iron, 'M14 20h17v7H14Z')}${path(C.steel, 'M31 21h15v3H31Z')}${path(stock, 'M27 25h11v4H27ZM16 27h5l-1 8h-5Z')}${extra}</g>`;
const bottle = (body: string, label: string) =>
  path(C.dark, 'M20 4h8v5h-8Z') + path(body, 'M21 9h6v5c4 2 6 5 6 9v21H15V23c0-4 2-7 6-9Z') + path(label, 'M15 26h18v10H15Z');
const roll = (outer: string, inner: string) => disc(outer, 24, 24, 17) + disc(inner, 24, 24, 11) + disc(C.dark, 24, 24, 7);
const box = (main: string, lid: string, details = '') => path(main, 'M7 18h34v23H7Z') + path(lid, 'M5 11h38v8H5Z') + details;
const bat = (extra = '') =>
  path(C.wood, 'M37 5c4-2 8 2 6 6L22 33l-6-6Z') + path(C.dark, 'm16 27 5 6-10 9-5-5Z') + extra;

const GLYPHS = {
  knife: path(C.steel, 'M42 5C28 7 18 17 14 27l7 7C32 30 41 20 42 5Z') + path(C.white, 'M42 5C30 10 22 19 18 31l3 3C32 30 41 20 42 5Z') + path(C.dark, 'm11 25 12 12-3 3-12-12ZM12 32l4 4-7 8-5-5Z'),
  axe: line(C.wood, 5, 'M9 42 31 14') + path(C.steel, 'M23 9c8-6 16-5 20-3 1 7-1 14-8 19l-4-7-8-3Z') + line(C.white, 2, 'M43 6c1 7-1 14-8 19'),
  bat: bat(),
  barbedBat: bat(line(C.steel, 2, 'm24 18 9 8M29 13l8 9M34 9l8 7M21 22l8 7M31 9l1 5M40 20l4 1M22 16l-3-2')),
  pistol: path(C.steel, 'M5 11h38v9H5Z') + path(C.iron, 'M8 20h27v4H21l-2 5h-4l-4 14H5l4-19Z') + line(C.steel, 2, 'M21 29h6v-5') + path(C.dark, 'M36 14h4v3h-4Z'),
  rifle: longGun(C.moss, path(C.dark, 'M22 27h6l3 10h-6ZM20 15h8v4h-8Z') + line(C.dark, 2, 'M42 21v-4')),
  shotgun: longGun(C.wood, path(C.iron, 'M31 24h12v3H31Z')),
  medkit: path(C.dark, 'M17 8h14v6h-3v-3h-8v3h-3Z') + path(C.red, 'M5 14h38v27H5Z') + path(C.white, 'M21 19h6v6h6v6h-6v6h-6v-6h-6v-6h6Z'),
  bandage: `<g transform="rotate(-32 24 24)">${path(C.white, 'M4 16h40v16H4Z')}${path(C.sand, 'M16 16h16v16H16Z')}${path(C.red, 'M22 19h4v3h3v4h-3v3h-4v-3h-3v-4h3Z')}</g>`,
  can: path(C.steel, 'M12 8h24v33H12Z') + path(C.red, 'M12 15h24v18H12Z') + path(C.white, 'M16 20h16v7H16Z') + line(C.iron, 2, 'M12 12h24M12 37h24'),
  water: bottle(C.blue, C.white),
  meal: path(C.dark, 'M5 24h38c0 10-7 17-19 17S5 34 5 24Z') + path(C.amber, 'M8 24c2-6 9-8 16-8s14 2 16 8Z') + line(C.white, 2, 'M17 12c-3-3 3-4 0-7M25 12c-3-3 3-4 0-7M33 12c-3-3 3-4 0-7'),
  planks: path(C.wood, 'M4 13h40v8H4ZM4 31h40v8H4Z') + path(C.sand, 'M7 22h38v8H7Z') + line(C.dark, 1.5, 'M10 17h12M16 26h14M9 35h10'),
  nails: box(C.sand, C.wood) + line(C.steel, 3, 'M15 6v14M24 3v17M33 6v14') + line(C.steel, 3, 'M12 6h6M21 3h6M30 6h6'),
  tape: roll(C.steel, C.iron), rope: roll(C.sand, C.wood), wire: roll(C.amber, C.red),
  barbedWire: line(C.steel, 3, 'M24 7a17 17 0 1 0 17 17M24 15a9 9 0 1 0 9 9') + line(C.iron, 3, 'm9 9 5 5M5 27l7-2M13 42l3-7M34 41l-3-6M43 31l-7-2'),
  cloth: path(C.sand, 'm6 14 14-7 9 5 13-3-3 15 4 14-15-2-10 5-11-6 3-10Z') + line(C.wood, 2, 'm14 17 8 6 9-4M17 32l9-3 8 3'),
  chip: path(C.green, 'M6 9h36v30H6Z') + path(C.dark, 'M17 17h14v13H17Z') + line(C.amber, 2, 'M10 14v20M38 14v20M21 13v4M27 13v4M21 30v5M27 30v5'),
  gpu: path(C.dark, 'M4 13h37v21H4Z') + path(C.green, 'M9 34h25v5H9Z') + line(C.steel, 3, 'M43 9v32') + disc(C.iron, 14, 23, 7) + disc(C.iron, 31, 23, 7) + disc(C.steel, 14, 23, 2) + disc(C.steel, 31, 23, 2),
  pipe: line(C.iron, 11, 'M9 39 39 9') + line(C.steel, 5, 'M8 37 37 8') + disc(C.dark, 39, 9, 4),
  powder: path(C.dark, 'M13 14h22l5 27H8Z') + path(C.iron, 'M16 6h16l3 8H13Z') + path(C.amber, 'm24 19 9 16H15Z') + path(C.dark, 'M22.5 24h3v5h-3ZM22.5 30.5h3v3h-3Z'),
  alcohol: bottle(C.amber, C.sand),
  seeds: path(C.sand, 'M10 6h28v36H10Z') + path(C.moss, 'M10 6h28v7H10Z') + line(C.green, 3, 'M24 36V24M24 27c-7 0-8-4-8-7 6 0 8 3 8 7ZM24 24c0-5 3-7 8-7 0 4-2 7-8 7Z'),
  hammer: line(C.wood, 6, 'M11 41 28 20') + path(C.steel, 'M20 11 29 4l14 13-6 7-6-5-4 3Z'),
  wrench: path(C.steel, 'M42 12l-7 7-6-6 7-7c-8-3-16 4-13 13L6 36l6 6 17-17c9 3 16-5 13-13Z'),
  scrap: path(C.iron, 'M21 4h6l1 6 5 2 5-4 4 4-4 5 2 5 6 1v6l-6 1-2 5 4 5-4 4-5-4-5 2-1 6h-6l-1-6-5-2-5 4-4-4 4-5-2-5-6-1v-6l6-1 2-5-4-5 4-4 5 4 5-2Z') + disc(C.dark, 24, 26, 7),
  ammo: path(C.moss, 'M5 19h38v23H5Z') + path(C.olive, 'M5 25h38v3H5Z') + [12, 21, 30].map(x => path(C.amber, `M${x} 21v-9c0-4 1-6 3-8 2 2 3 4 3 8v9Z`)).join(''),
  battery: path(C.dark, 'M5 15h38v26H5Z') + path(C.red, 'M9 9h8v6H9Z') + path(C.iron, 'M31 9h8v6h-8Z') + line(C.white, 3, 'M10 27h8M14 23v8M30 27h8'),
  fuel: path(C.red, 'M9 13h22l8 8v22H9Z') + path(C.dark, 'M13 5h14v5H13ZM33 9l7 6-3 4-7-6Z') + line(C.dark, 2.5, 'm15 24 17 14M32 24 15 38'),
  tire: disc(C.dark, 24, 24, 20) + disc(C.steel, 24, 24, 11) + disc(C.iron, 24, 24, 5) + line(C.iron, 2, 'M24 4v5M24 39v5M4 24h5M39 24h5M10 10l3 3M35 35l3 3M38 10l-3 3M13 35l-3 3'),
  laptop: path(C.iron, 'M9 9h30v23H9Z') + path(C.blue, 'M12 12h24v17H12Z') + path(C.steel, 'M4 34h40l-3 6H7Z'),
  coin: disc(C.amber, 24, 24, 19) + disc('#a97a2c', 24, 24, 14) + line(C.white, 3, 'M19 15v18M19 16h7c6 0 6 8 0 8h-7 8c7 0 7 9 0 9h-8M22 12v4M22 33v4'),
  plant: line(C.moss, 3, 'M24 43V18') + path(C.green, 'M24 5c5 8 4 14 0 20-4-6-5-12 0-20ZM6 15c9 0 15 4 17 13C14 28 8 24 6 15ZM42 15c-9 0-15 4-17 13 9 0 15-4 17-13ZM10 34c6-3 11-1 14 4-6 3-11 1-14-4ZM38 34c-6-3-11-1-14 4 6 3 11 1 14-4Z'),
  pack: path(C.white, 'M8 12h32v28H8Z') + path(C.steel, 'M8 12h32v6H8Z') + path(C.olive, 'M20 12h8v28h-8Z'),
  book: path(C.red, 'M9 6h28v36H13c-3 0-4-2-4-4Z') + path(C.white, 'M13 35h24v5H13Z') + line(C.amber, 2, 'M17 14h13M17 19h9'),
  key: disc(C.amber, 15, 15, 11) + disc(C.dark, 15, 15, 5) + line(C.amber, 5, 'm23 23 18 18M33 33l5-5M38 38l4-4'),
  flashlight: `<g transform="rotate(-35 24 24)">${path(C.dark, 'M4 19h26v10H4Z')}${path(C.iron, 'm30 19 8-5v20l-8-5Z')}${path(C.amber, 'M38 14h5v20h-5Z')}${path(C.red, 'M17 17h6v3h-6Z')}</g>`,
  shirt: garment(C.olive, C.moss),
  jacket: garment(C.moss, C.dark, line(C.dark, 2, 'M24 13v28') + path(C.olive, 'M16 21h6v7h-6ZM26 21h6v7h-6ZM16 32h6v6h-6ZM26 32h6v6h-6Z')),
  jeans: trousers(C.denim, C.sand), cargo: trousers(C.dark, C.iron, path(C.iron, 'M12 24h7v9h-7ZM29 24h7v9h-7Z')),
  pouch: path(C.olive, 'M9 16h30v24H9Z') + path(C.moss, 'M7 9h34v13l-17 6L7 22Z') + path(C.sand, 'M21 23h6v8h-6Z'),
  rig: line(C.moss, 5, 'M14 5v15M34 5v15') + path(C.olive, 'M6 19h36v22H6Z') + path(C.moss, 'M9 24h8v14H9ZM20 24h8v14h-8ZM31 24h8v14h-8Z') + line(C.sand, 2, 'M9 28h8M20 28h8M31 28h8'),
  armor: path(C.iron, 'M13 4h7c0 5 8 5 8 0h7v11l6 6v21H7V21l6-6Z') + path(C.dark, 'M14 18h20v13H14Z') + line(C.steel, 2, 'M7 35h34M18 24h12'),
  smallBag: pack(C.sand, C.wood, 'translate(4 6) scale(.83)'), backpack: pack(C.olive, C.moss, 'translate(1 1) scale(.96)'),
  largeBag: pack(C.moss, C.dark, 'translate(-2 -2) scale(1.08)'),
  boots: path(C.dark, 'M12 5h16v20l12 5c3 1 4 4 4 8H12Z') + path(C.iron, 'M12 38h32v5H12Z') + line(C.sand, 2, 'M20 11h8M20 17h8M22 23h8'),
  sneakers: path(C.blue, 'M5 18c5 3 10 2 13-3l14 11c6 1 11 3 11 9H5Z') + path(C.white, 'M4 34h40v6H4Z') + line(C.white, 2, 'm20 22 4-4M25 26l4-4M9 27h9'),
  belt: path(C.wood, 'M2 18h44v12H2Z') + line(C.amber, 4, 'M15 14h16v20H15Z') + line(C.amber, 3, 'M23 24h8') + disc(C.dark, 38, 24, 1.5) + disc(C.dark, 43, 24, 1.5),
  beanie: path(C.olive, 'M8 32C8 16 14 8 24 8s16 8 16 24Z') + path(C.moss, 'M5 29h38v11H5Z') + disc(C.sand, 24, 7, 4) + line(C.olive, 2, 'M13 32v5M20 32v5M28 32v5M35 32v5'),
  cap: path(C.moss, 'M7 28c0-12 6-18 16-18s16 6 16 18Z') + path(C.dark, 'M7 27h27c7 0 11 3 12 8-10-3-24-3-39-1Z') + disc(C.sand, 23, 9, 2) + line(C.dark, 1.5, 'M23 10c-4 5-5 11-5 17'),
  boonie: path(C.sand, 'M13 28c0-12 3-17 11-17s11 5 11 17Z') + path(C.wood, 'M12 24h24v5H12Z') + path(C.sand, 'M2 31c6-3 13-4 22-4s16 1 22 4c-5 6-12 8-22 8S7 37 2 31Z'),
  sunglasses: path(C.dark, 'M3 17h42v5c-1 8-4 12-10 12s-9-4-10-10h-2c-1 6-4 10-10 10S4 30 3 22Z') + line(C.steel, 2.5, 'M3 17h42') + line(C.blue, 2.5, 'm10 27 5-6M32 27l5-6'),
  balaclava: path(C.iron, 'M8 44V22C8 10 14 4 24 4s16 6 16 18v22Z') + path(C.sand, 'M12 18h24v9H12Z') + disc(C.dark, 18, 22, 2) + disc(C.dark, 30, 22, 2) + line(C.dark, 1.5, 'M20 35h8'),
  lockpick: path(C.dark, 'M7 25h34v18H7Z') + line(C.steel, 3, 'M14 31V8c0-3 5-3 5 0M24 31V6l4 3M34 31V11h4') + path(C.wood, 'M7 31h34v5H7Z'),
  blueprint: path(C.denim, 'M5 9h38v30H5Z') + line(C.white, 2, 'M12 16h13v16H12ZM25 22h10v10H25M12 24h7M31 16h5'),
  scope: `<g transform="rotate(-20 24 24)">${path(C.dark, 'M3 15h12v16H3ZM15 18h18v10H15ZM33 13h12v20H33Z')}${path(C.iron, 'M21 11h7v7h-7ZM18 28h4v6h-4ZM28 28h4v6h-4Z')}${path(C.blue, 'M43 15h3v16h-3Z')}</g>`,
  silencer: `<g transform="rotate(-30 24 24)">${path(C.dark, 'M4 16h34v16H4Z')}${path(C.steel, 'M38 20h7v8h-7Z')}${line(C.iron, 2, 'M11 16v16M18 16v16M25 16v16')}</g>`,
  molotov: bottle(C.green, C.sand) + path(C.red, 'M24 0c5 4 7 7 4 11h-8c-3-4 2-6 4-11Z') + path(C.amber, 'M24 5c3 3 3 4 2 6h-4c-1-2 1-3 2-6Z'),
  barrel: path(C.denim, 'M10 6h28v36H10Z') + line(C.steel, 3, 'M9 7h30M9 18h30M9 30h30M9 41h30'),
  collector: path(C.steel, 'M4 8h40l-13 11H17Z') + path(C.blue, 'M12 20h24v23H12Z') + line(C.white, 2, 'M12 27h24M12 35h24'),
  generator: path(C.dark, 'M4 38h40v4H4Z') + path(C.red, 'M7 12h34v9H7Z') + path(C.iron, 'M7 21h34v17H7Z') + path(C.amber, 'm26 22-8 9h5l-2 6 9-9h-5Z') + line(C.steel, 3, 'M12 12V7h24v5'),
  crate: path(C.wood, 'M6 10h36v31H6Z') + line(C.sand, 4, 'M8 12h32v27H8ZM9 38 39 13'),
};

const GLYPH_OF: Record<ItemId, keyof typeof GLYPHS> = {
  knife: 'knife', melee_axe: 'axe', pistol: 'pistol', rifle: 'rifle', shotgun: 'shotgun',
  medkit: 'medkit', bandage: 'bandage', food_can: 'can', water_bottle: 'water', cooked_meal: 'meal',
  wood_planks: 'planks', nails_box: 'nails', duct_tape: 'tape', cloth_rags: 'cloth', rope: 'rope', wire_spool: 'wire',
  circuit_board: 'chip', steel_pipe: 'pipe', gunpowder: 'powder', alcohol_bottle: 'alcohol', seeds_pack: 'seeds',
  hammer: 'hammer', wrench: 'wrench', scrap_parts: 'scrap', ammo_box: 'ammo', battery: 'battery', fuel_can: 'fuel',
  tire: 'tire', gpu: 'gpu', laptop: 'laptop', crypto_coin: 'coin', drug_plant: 'plant', drug_pack: 'pack', book: 'book',
  key: 'key', flashlight: 'flashlight', tshirt: 'shirt', tactical_jacket: 'jacket', jeans: 'jeans', police_pants: 'cargo',
  tactical_pouch: 'pouch', chest_rig: 'rig', armor_vest: 'armor', small_bag: 'smallBag', backpack: 'backpack',
  large_backpack: 'largeBag', boots: 'boots', sneakers: 'sneakers', belt: 'belt', beanie: 'beanie', cap: 'cap',
  boonie_hat: 'boonie', sunglasses: 'sunglasses', balaclava: 'balaclava', wooden_bat: 'bat', barbed_bat: 'barbedBat',
  barbed_wire: 'barbedWire', lockpick_set: 'lockpick', blueprint: 'blueprint', weapon_scope: 'scope',
  weapon_silencer: 'silencer', molotov: 'molotov', barrel: 'barrel', water_collector: 'collector', generator: 'generator',
};

/** Desenho imediato de um item. Estações e outros modelos usam uma caixa. */
export function getFallbackIcon(id: string) {
  const glyph = GLYPHS[isItemId(id) ? GLYPH_OF[id] : 'crate'];
  return `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="96" height="96">${glyph}</svg>`)}`;
}

// ── Miniaturas dos modelos do jogo ─────────────────────────────────────────

const SIZE = 96;
const cache = new Map<string, string>();
let studio: ReturnType<typeof createStudio> | null = null;
let unavailable = false;

function createStudio() {
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
  renderer.setPixelRatio(2); // Nítido em ecrãs de alta densidade e no cartão das mãos.
  renderer.setSize(SIZE, SIZE, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.setClearColor(0, 0);
  const scene = new THREE.Scene();
  const key = new THREE.DirectionalLight(0xfff4e2, 3.6);
  const rim = new THREE.DirectionalLight(0xcfe2ee, 2.6);
  scene.add(new THREE.HemisphereLight(0xf2f6f7, 0x8a857a, 3), key, key.target, rim, rim.target);
  return { renderer, scene, key, rim, camera: new THREE.OrthographicCamera() };
}

/** Limites do modelo no plano da câmara, vértice a vértice, para o enquadramento ficar justo. */
function viewBounds(model: THREE.Object3D, camera: THREE.Camera) {
  camera.updateMatrixWorld(true);
  const bounds = new THREE.Box3();
  const point = new THREE.Vector3();
  model.traverse(node => {
    if (!(node instanceof THREE.Mesh)) return;
    const position = (node.geometry as THREE.BufferGeometry).getAttribute('position');
    for (let i = 0; i < position.count; i++) {
      bounds.expandByPoint(point.fromBufferAttribute(position, i)
        .applyMatrix4(node.matrixWorld).applyMatrix4(camera.matrixWorldInverse));
    }
  });
  return bounds;
}

/** Exceções de enquadramento. `closeUp` mostra só a ponta, onde está o detalhe que distingue o item. */
const FRAMING: Record<string, { direction?: [number, number, number]; closeUp?: number }> = {
  barbed_bat: { closeUp: 0.55 },
  laptop: { direction: [0.6, 0.6, 1] },
};

function renderModel(asset: ModelAsset, id: string) {
  studio ??= createStudio();
  const { renderer, scene, camera, key, rim } = studio;
  const model = instantiate(asset);
  scene.add(model);
  model.updateMatrixWorld(true);
  try {
    const box = new THREE.Box3().setFromObject(model);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    // A frente dos modelos é -Z. As peças compridas em Z, como as armas, veem-se de lado.
    const framing = FRAMING[id] ?? {};
    const direction = new THREE.Vector3(...framing.direction ?? (size.z > size.x * 1.5 ? [-1, 0.42, -0.3] : [-0.6, 0.55, -1]) as [number, number, number]);
    const distance = size.length() * 2 + 1;
    camera.position.copy(center).addScaledVector(direction.normalize(), distance);
    camera.lookAt(center);
    let bounds = viewBounds(model, camera);
    const ratio = (bounds.max.x - bounds.min.x) / (bounds.max.y - bounds.min.y);
    if (ratio > 2 || ratio < 0.45) {
      camera.rotateZ(ratio > 2 ? -0.6 : 0.6);
      bounds = viewBounds(model, camera);
    }
    const closeUp = framing.closeUp ?? 1;
    const half = Math.max(bounds.max.x - bounds.min.x, bounds.max.y - bounds.min.y) * 0.53 * closeUp;
    const x = closeUp < 1 ? bounds.max.x - half * 0.95 : (bounds.min.x + bounds.max.x) / 2;
    const y = closeUp < 1 ? bounds.max.y - half * 0.95 : (bounds.min.y + bounds.max.y) / 2;
    Object.assign(camera, { left: x - half, right: x + half, top: y + half, bottom: y - half, near: 0.01, far: distance * 2 });
    camera.updateProjectionMatrix();
    key.position.copy(center).add(new THREE.Vector3(-3, 5, -4));
    rim.position.copy(center).add(new THREE.Vector3(4, 3, 2));
    key.target.position.copy(center);
    rim.target.position.copy(center);
    renderer.render(scene, camera);
    return renderer.domElement.toDataURL('image/png');
  } finally {
    model.removeFromParent();
  }
}

/** Miniatura 3D em cache ou, sem modelo carregado, o desenho SVG do item. */
export function getItemIcon(id: string, models?: Models | null): string {
  const cached = cache.get(id);
  if (cached) return cached;
  const asset = models?.get(isItemId(id) ? ITEMS[id].model : id);
  if (!asset || unavailable) return getFallbackIcon(id);
  try {
    const image = renderModel(asset, id);
    cache.set(id, image);
    return image;
  } catch {
    unavailable = true; // Sem um segundo contexto WebGL, ficam os desenhos SVG.
    return getFallbackIcon(id);
  }
}

/** Prepara as miniaturas nos tempos mortos e liberta o contexto WebGL no fim. */
export function warmIcons(ids: readonly string[], models: Models) {
  const pending = ids.filter(id => !cache.has(id) && models.has(isItemId(id) ? ITEMS[id].model : id));
  const schedule = window.requestIdleCallback ?? ((run: () => void) => setTimeout(run, 60));
  const next = () => {
    const id = pending.shift();
    if (id) {
      getItemIcon(id, models);
      schedule(next);
    } else if (studio) {
      studio.renderer.dispose();
      studio.renderer.forceContextLoss();
      studio = null;
    }
  };
  schedule(next);
}
