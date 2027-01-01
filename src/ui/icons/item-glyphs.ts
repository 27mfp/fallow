import { isItemId, type ItemId } from '../../items';

// ── Items: 48×48 tactical silhouettes used while there is no 3D model ─────

const C = {
  steel: '#a9b5b6', iron: '#66757a', dark: '#2f393b', wood: '#9c6d45', olive: '#7d8c54', moss: '#56643f',
  sand: '#c6ab7a', red: '#bd5743', blue: '#6a9bb3', denim: '#4d6b88', amber: '#dba94f', white: '#dfe3da', green: '#6f9d55',
  keyGreen: '#7fc45f', keyPurple: '#b38ae0', keyGold: '#f0bf55',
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
  key: disc(C.amber, 15, 15, 11) + disc(C.dark, 15, 15, 5) + line(C.amber, 5, 'm23 23 18 18M33 33l5-5M38 38l4-4') + line(C.white, 1.5, 'M8 13a7 7 0 0 1 4-4'),
  greenKey: disc(C.keyGreen, 15, 15, 11) + disc(C.dark, 15, 15, 5) + line(C.keyGreen, 5, 'm23 23 18 18M33 33l5-5M38 38l4-4') + line(C.white, 1.5, 'M8 13a7 7 0 0 1 4-4'),
  purpleKey: disc(C.keyPurple, 15, 15, 11) + disc(C.dark, 15, 15, 5) + line(C.keyPurple, 5, 'm23 23 18 18M33 33l5-5M38 38l4-4') + line(C.white, 1.5, 'M8 13a7 7 0 0 1 4-4'),
  legendaryKey: disc(C.keyGold, 15, 15, 11) + disc(C.white, 15, 15, 5) + line(C.white, 5, 'm23 23 18 18M33 33l5-5M38 38l4-4') + line(C.white, 1.5, 'M8 13a7 7 0 0 1 4-4'),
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
  lock: path(C.dark, 'M9 21h30v22H9Z') + path(C.steel, 'M15 21v-7a9 9 0 0 1 18 0v7h-5v-7a4 4 0 0 0-8 0v7Z') + disc(C.amber, 24, 31, 4) + line(C.amber, 3, 'M24 33v6'),
  trainDepart: path(C.steel, 'M9 6h30v26H9Z') + path(C.dark, 'M13 10h22v11H13Z') + path(C.amber, 'M14 25h5v4h-5ZM29 25h5v4h-5Z') + line(C.iron, 3, 'M9 32h30') + disc(C.iron, 16, 37, 5) + disc(C.iron, 32, 37, 5) + disc(C.steel, 16, 37, 2) + disc(C.steel, 32, 37, 2) + line(C.steel, 3, 'M5 44h38') + line(C.green, 4, 'M40 12h5M42 9l3 3-3 3'),
  trainExtract: path(C.steel, 'M9 6h30v26H9Z') + path(C.dark, 'M13 10h22v11H13Z') + path(C.amber, 'M14 25h5v4h-5ZM29 25h5v4h-5Z') + line(C.iron, 3, 'M9 32h30') + disc(C.iron, 16, 37, 5) + disc(C.iron, 32, 37, 5) + disc(C.steel, 16, 37, 2) + disc(C.steel, 32, 37, 2) + line(C.steel, 3, 'M5 44h38') + line(C.amber, 4, 'M40 12h5M42 9l3 3-3 3'),
  carExtract: path(C.steel, 'M5 24l5-10h21l7 10 5 2v9H5Z') + path(C.dark, 'M12 17h9v7h-9ZM23 17h8l4.5 7H23Z') + disc(C.dark, 14, 36, 6) + disc(C.dark, 35, 36, 6) + disc(C.steel, 14, 36, 2.5) + disc(C.steel, 35, 36, 2.5) + path(C.amber, 'M38 27h4v3h-4Z') + path(C.red, 'M5 27h3v3H5Z') + line(C.green, 4, 'M38 8h6M41 5l3 3-3 3'),
  radio: path(C.dark, 'M8 19h32v22H8Z') + path(C.iron, 'M8 19h32v5H8Z') + disc(C.steel, 17, 31, 7) + disc(C.iron, 17, 31, 3) + disc(C.dark, 17, 31, 1.2) + line(C.amber, 3, 'M28 27h8M28 32h8') + disc(C.amber, 36, 30, 1.5) + disc(C.red, 36, 35, 1.5) + line(C.steel, 3, 'M34 19 40 6') + disc(C.amber, 40, 6, 2),
  workbench: path(C.wood, 'M5 20h38v6H5Z') + path(C.wood, 'M8 26h5v17H8ZM35 26h5v17H35Z') + line(C.wood, 4, 'M10 36h28') + line(C.dark, 2, 'M6 23h36') + path(C.steel, 'M12 12h12v8H12Z') + path(C.iron, 'M24 14h7v4h-7Z') + path(C.steel, 'M29 13h10v3H29ZM33 16v4'),
  campfire: path(C.wood, 'M6 36 38 27l2 7L8 43Z') + path(C.wood, 'M10 27l32 9-2 7-32-9Z') + line(C.dark, 2, 'M11 38l22-6M14 31l20 6') + path(C.red, 'M24 6c1 6 9 9 9 18a9 9 0 0 1-18 0c0-4 2-7 5-9 0 3 1 5 3 6-1-6 0-11 1-15Z') + path(C.amber, 'M24 20c0 4 4 6 4 10a4 4 0 0 1-8 0c0-4 2-6 4-10Z') + disc(C.amber, 12, 22, 1.5) + disc(C.red, 38, 18, 1.5),
  drugLab: path(C.steel, 'M19 6h10v4h-3v8l12 18c2 3 0 7-4 7H14c-4 0-6-4-4-7l12-18v-8h-3Z') + path(C.green, 'M15 32h18l3 5c1 2-1 4-3 4H15c-2 0-4-2-3-4Z') + line(C.dark, 2, 'M17 27h3M28 27h3') + disc(C.white, 20, 36, 2) + disc(C.white, 27, 33, 1.5) + disc(C.amber, 31, 38, 1.5),
  gardenPlot: path(C.wood, 'M4 30h40v12H4Z') + line(C.dark, 2, 'M4 36h40M12 30v12M24 30v12M36 30v12') + line(C.moss, 3, 'M16 30V18M32 30V16') + path(C.green, 'M16 22c-6 0-8-4-8-8 6 0 8 4 8 8ZM16 19c0-5 3-8 8-8 0 5-3 8-8 8ZM32 20c-6 0-8-4-8-8 6 0 8 4 8 8ZM32 17c0-5 3-8 8-8 0 5-3 8-8 8Z'),
  gpuRig: path(C.dark, 'M6 8h36v32H6Z') + path(C.iron, 'M10 12h28v24H10Z') + path(C.green, 'M14 14h22v7H14ZM14 25h22v7H14Z') + disc(C.dark, 19, 17.5, 2) + disc(C.dark, 30, 17.5, 2) + disc(C.dark, 19, 28.5, 2) + disc(C.dark, 30, 28.5, 2) + line(C.amber, 2, 'M10 22h28M10 33h28') + path(C.steel, 'M4 40h40v4H4Z'),
  bed: line(C.wood, 4, 'M5 10v31M5 31h38M43 31v9M43 31v-7c0-4-2-6-6-6H22v13') + disc(C.sand, 13, 24, 4) + path(C.white, 'M22 20h11c3 0 5 2 5 5v6H22Z') + path(C.blue, 'M31 25h10v6H31Z'),
  trader: path(C.olive, 'M11 44V31c0-7 5-11 12-11s12 4 12 11v13Z') + disc(C.sand, 23, 14, 7) + path(C.dark, 'M14 12c1-6 4-9 9-9s8 3 9 9Z') + line(C.dark, 3, 'M13 12h20') + disc(C.amber, 38, 34, 6) + line(C.dark, 2, 'M38 31v6M35.5 34h5'),
  lootBag: path(C.sand, 'M13 18c0-4 4-6 11-6s11 2 11 6l4 20c1 4-2 7-6 7H15c-4 0-7-3-6-7Z') + path(C.wood, 'M15 16h18v4H15Z') + line(C.wood, 3, 'M22 12V8h4v4') + path(C.dark, 'M19 27h10v8H19Z') + line(C.sand, 2, 'M22 27v8M26 27v8'),
};

const GLYPH_OF: Record<ItemId, keyof typeof GLYPHS> = {
  knife: 'knife', melee_axe: 'axe', pistol: 'pistol', rifle: 'rifle', shotgun: 'shotgun',
  medkit: 'medkit', bandage: 'bandage', food_can: 'can', water_bottle: 'water', cooked_meal: 'meal',
  wood_planks: 'planks', nails_box: 'nails', duct_tape: 'tape', cloth_rags: 'cloth', rope: 'rope', wire_spool: 'wire',
  circuit_board: 'chip', steel_pipe: 'pipe', gunpowder: 'powder', alcohol_bottle: 'alcohol', seeds_pack: 'seeds',
  hammer: 'hammer', wrench: 'wrench', scrap_parts: 'scrap', ammo_box: 'ammo', battery: 'battery', fuel_can: 'fuel',
  tire: 'tire', gpu: 'gpu', laptop: 'laptop', crypto_coin: 'coin', drug_plant: 'plant', drug_pack: 'pack', book: 'book',
  key: 'key', green_key: 'greenKey', purple_key: 'purpleKey', legendary_key: 'legendaryKey', flashlight: 'flashlight', tshirt: 'shirt', tactical_jacket: 'jacket', jeans: 'jeans', police_pants: 'cargo',
  tactical_pouch: 'pouch', chest_rig: 'rig', armor_vest: 'armor', small_bag: 'smallBag', backpack: 'backpack',
  large_backpack: 'largeBag', boots: 'boots', sneakers: 'sneakers', belt: 'belt', beanie: 'beanie', cap: 'cap',
  boonie_hat: 'boonie', sunglasses: 'sunglasses', balaclava: 'balaclava', wooden_bat: 'bat', barbed_bat: 'barbedBat',
  barbed_wire: 'barbedWire', lockpick_set: 'lockpick', blueprint: 'blueprint', weapon_scope: 'scope',
  weapon_silencer: 'silencer', molotov: 'molotov', barrel: 'barrel', water_collector: 'collector', generator: 'generator',
};

/** Stations, actions and shared pickups without their own item entry. */
const EXTRA_GLYPH_OF: Partial<Record<string, keyof typeof GLYPHS>> = {
  train_depart: 'trainDepart', train_extract: 'trainExtract', car_extract: 'carExtract',
  radio: 'radio', workbench: 'workbench', campfire: 'campfire', drug_lab: 'drugLab',
  garden_plot: 'gardenPlot', gpu_rig: 'gpuRig', water_collector: 'collector', bed: 'bed',
  trader: 'trader', loot_bag: 'lootBag', lock: 'lock',
};

const RARITY_CLASS: Partial<Record<ItemId, string>> = {
  green_key: 'rarity-green', purple_key: 'rarity-purple', legendary_key: 'rarity-gold',
};

/** Immediate drawing for items, stations and actions. Unknown ids use a crate. */
export function getFallbackIcon(id: string) {
  const glyphKey = isItemId(id) ? GLYPH_OF[id] : EXTRA_GLYPH_OF[id] ?? 'crate';
  const rarity = isItemId(id) ? RARITY_CLASS[id] : undefined;
  const root = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="96" height="96"${rarity ? ` class="${rarity}"` : ''}>`;
  return `data:image/svg+xml,${encodeURIComponent(`${root}${GLYPHS[glyphKey]}</svg>`)}`;
}
