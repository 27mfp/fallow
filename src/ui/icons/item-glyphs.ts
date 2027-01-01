import { isItemId, type ItemId } from '../../items';

// ── Items: 48×48 tactical silhouettes used while there is no 3D model ─────

const C = {
  ink: '#171d1b',
  dark: '#2b3537',
  slate: '#49565a',
  iron: '#6b7b80',
  steel: '#a9b7b8',
  steelHi: '#d4dedb',
  white: '#e3e7dc',
  woodDark: '#694427',
  wood: '#9c6d45',
  woodHi: '#c49262',
  sandDark: '#998055',
  sand: '#c9ae7d',
  sandHi: '#e3cfa5',
  moss: '#4f5e3b',
  olive: '#7d8f53',
  oliveHi: '#a9bb68',
  greenDark: '#477038',
  green: '#6f9d55',
  greenHi: '#9ad078',
  redDark: '#873829',
  red: '#c25742',
  redHi: '#e37a62',
  denimDark: '#364d63',
  denim: '#4f708e',
  blue: '#6ea2bb',
  blueHi: '#a5d2e6',
  amberDark: '#9e6f24',
  amber: '#dca84b',
  amberHi: '#f4ce7d',
  keyGreenDark: '#447d34',
  keyGreen: '#7fc45f',
  keyGreenHi: '#c3f4a8',
  keyPurpleDark: '#6e4a98',
  keyPurple: '#b38ae0',
  keyPurpleHi: '#e2ccfa',
  keyGoldDark: '#a6711c',
  keyGold: '#f0bf55',
  keyGoldHi: '#fff1b8',
};

const p = (fill: string, d: string) => `<path fill="${fill}" d="${d}"/>`;
const r = (fill: string, x: number, y: number, w: number, h: number, rx = 0) =>
  `<rect fill="${fill}" x="${x}" y="${y}" width="${w}" height="${h}"${rx ? ` rx="${rx}"` : ''}/>`;
const s = (stroke: string, width: number, d: string, cap: 'round' | 'square' = 'round') =>
  `<path fill="none" stroke="${stroke}" stroke-width="${width}" stroke-linecap="${cap}" stroke-linejoin="round" d="${d}"/>`;
const c = (fill: string, cx: number, cy: number, rad: number) => `<circle fill="${fill}" cx="${cx}" cy="${cy}" r="${rad}"/>`;
const poly = (fill: string, pts: string) => `<polygon fill="${fill}" points="${pts}"/>`;

/** Shared base silhouette for the two baseball bats. */
const batBase = (woodMain: string, woodHi: string, woodDark: string, extra = '') =>
  p(woodMain, 'M35 5c3-2 7-1 8 2 1 3 0 6-2 8L20 35l-6-6Z') +
  p(woodHi, 'M35 5c2-1 4-1 6 0L18 32l-4-3Z') +
  p(woodDark, 'M41 15 20 35l-2-2 21-20Z') +
  p(C.white, 'M15 29l5 5-8 8-5-5Z') +
  s(C.slate, 2, 'M13 31l5 5M10 34l5 5') +
  p(C.woodDark, 'M7 36l6 6-3 3c-2 1-4 0-5-2-1-2-1-4 2-7Z') +
  extra;

/** Front-facing train chassis shared by train departure and extraction badges. */
const trainBase = (badgeColor: string, badgeHi: string, arrow: string) =>
  p(C.slate, 'M7 9h28v25H7Z') +
  p(C.steel, 'M9 7h24l2 2v23H7V9Z') +
  p(C.steelHi, 'M9 7h24v3H9Z') +
  r(C.ink, 11, 12, 20, 10, 1) +
  p(C.blueHi, 'M12 13h8v8h-8ZM22 13h8v8h-8Z') +
  p(C.blue, 'M12 17h8v4h-8ZM22 17h8v4h-8Z') +
  r(C.amber, 11, 25, 5, 4, 1) +
  r(C.amber, 26, 25, 5, 4, 1) +
  r(C.amberHi, 12, 25.5, 2.5, 2) +
  r(C.amberHi, 27, 25.5, 2.5, 2) +
  r(C.iron, 18, 25, 6, 4) +
  p(C.dark, 'M7 31h28v4H7Z') +
  p(C.iron, 'M9 35h24l-3 4H12Z') +
  c(C.slate, 14, 38, 4) + c(C.steel, 14, 38, 1.8) +
  c(C.slate, 28, 38, 4) + c(C.steel, 28, 38, 1.8) +
  s(C.steel, 2.5, 'M4 43h34', 'square') +
  c(C.ink, 37, 13, 9.5) +
  c(badgeColor, 37, 13, 8) +
  s(badgeHi, 1.5, 'M31.5 8.5a7 7 0 0 1 9 0') +
  arrow;

const GLYPHS = {
  // ── Melee weapons ───────────────────────────────────────────────────────
  knife:
    p(C.steel, 'M41 5 26 14 17 24l7 7 11-9c5-4 7-10 6-17Z') +
    p(C.steelHi, 'M41 5 26 14 17 24l3 3 16-14c3-3 5-5 5-8Z') +
    s(C.iron, 2, 'M25 22l9-8') +
    p(C.iron, 'M13 21l14 14-3 3-14-14Z') +
    p(C.steelHi, 'M13 21l14 14-1.5 1.5-14-14Z') +
    p(C.dark, 'M14 29l5 5-9 9-5-5Z') +
    s(C.slate, 2, 'M12 31l5 5M9 34l5 5') +
    p(C.steel, 'M5 38l5 5-3 2-4-4Z'),

  axe:
    p(C.wood, 'M6 39 28 16l4 4L10 43c-2 1-4-1-4-4Z') +
    p(C.woodHi, 'M7 39 28 16l2 2L9 40Z') +
    p(C.woodDark, 'M6 39l4 4-2 2-4-4Z') +
    p(C.iron, 'M23 13l5-6c6 0 12 3 16 9-2 6-6 11-11 14-3-4-4-8-3-11l-7-6Z') +
    p(C.steel, 'M28 7c6 0 12 3 16 9-2 6-6 11-11 14-2-3-3-6-2-9 4-3 6-6 7-10-3-2-6-3-10-4Z') +
    s(C.steelHi, 2.5, 'M43 16c-2 5-5 10-10 13') +
    p(C.dark, 'M21 15l5-5 4 4-5 5Z'),

  bat: batBase(C.wood, C.woodHi, C.woodDark),

  barbedBat: batBase(
    C.woodDark, C.wood, C.ink,
    // Bold protruding steel wire wraps & barbs clearly visible outside silhouette at 24px
    s(C.steel, 2.4, 'M23 19l8 8M27 14l9 9M32 9l9 9') +
    s(C.steelHi, 2.2, 'M22 15l3 3M26 10l3 3M31 6l3 2M37 22l4 2M32 27l4 2M27 31l3 3M19 22l-3-2'),
  ),

  // ── Firearms ────────────────────────────────────────────────────────────
  pistol:
    p(C.steel, 'M6 12h34l2 2v7H6Z') +
    p(C.steelHi, 'M6 12h34v3H6Z') +
    r(C.dark, 25, 13, 6, 4) +
    s(C.slate, 2, 'M10 14v5M14 14v5') +
    p(C.steelHi, 'M37 12l2-2.5h2V12Z') +
    p(C.iron, 'M8 21h31v4H20l-2 4h-5l-4 13H4l4-17Z') +
    p(C.dark, 'M8 25h8l-4 17H4Z') +
    p(C.slate, 'M9 27h5l-3 12H6Z') +
    s(C.steel, 2.2, 'M17 25v6h8v-6') +
    s(C.amber, 2, 'M21 26l-1 3'),

  rifle:
    `<g transform="rotate(-32 24 24)">` +
    // Skeleton/tactical stock
    p(C.moss, 'M2 19h11l3 2v6h-4L4 31H2Z') +
    p(C.dark, 'M5 23h5v3H5Z') +
    // Receiver & top rail/optic
    r(C.slate, 13, 19, 14, 8) +
    r(C.steel, 13, 19, 14, 2.5) +
    p(C.iron, 'M16 14h8v5h-8Z') +
    r(C.steelHi, 17, 15, 6, 1.8) +
    // Iconic curved banana magazine
    p(C.amberDark, 'M21 27h6l4 12-6 1-4-13Z') +
    p(C.amber, 'M22 27h3l3.5 11.5-2.5.5Z') +
    // Pistol grip
    p(C.dark, 'M14 27h5l-2 9h-4Z') +
    // Olive handguard + gas tube + long barrel & front sight
    r(C.olive, 27, 19.5, 11, 6.5, 1) +
    r(C.oliveHi, 27, 19.5, 11, 2) +
    r(C.steel, 38, 21, 9, 3) +
    r(C.steelHi, 38, 21, 9, 1.2) +
    p(C.steel, 'M40 16h3v5h-3Z') +
    `</g>`,

  shotgun:
    `<g transform="rotate(-32 24 24)">` +
    // Classic warm wood hunting stock (distinct silhouette: no magazine, sloped grip)
    p(C.wood, 'M1 21h12l3 2v5h-4L3 33H1Z') +
    p(C.woodHi, 'M2 21h11l2 2H2Z') +
    p(C.woodDark, 'M1 21h2.5v12H1Z') +
    // Steel receiver
    r(C.iron, 13, 20, 12, 7) +
    r(C.steelHi, 14, 20.5, 10, 2) +
    r(C.dark, 17, 22.5, 5, 2.5) +
    // Long upper barrel + parallel under-barrel tube magazine
    r(C.steel, 25, 19.5, 22, 3.2) +
    r(C.steelHi, 25, 19.5, 22, 1.2) +
    r(C.iron, 25, 23.2, 18, 2.8) +
    // Chunky ribbed wooden pump forend
    r(C.wood, 28, 22.5, 11, 6, 1) +
    r(C.woodHi, 28, 22.5, 11, 2) +
    s(C.woodDark, 1.6, 'M31 23v5M34 23v5M37 23v5') +
    `</g>`,

  // ── Consumables ─────────────────────────────────────────────────────────
  medkit:
    p(C.steel, 'M16 7h16v7h-4v-3h-8v3h-4Z') +
    r(C.redDark, 5, 14, 38, 28, 3) +
    r(C.red, 5, 13, 38, 26, 3) +
    p(C.redHi, 'M8 13h32c2 0 3 1 3 3H5c0-2 1-3 3-3Z') +
    r(C.steelHi, 10, 12, 5, 4, 1) +
    r(C.steelHi, 33, 12, 5, 4, 1) +
    p(C.white, 'M20 18h8v6h6v8h-6v6h-8v-6h-6v-8h6Z'),

  bandage:
    // Crisp angled adhesive/gauze bandage wrap with center sterile pad & bold red cross
    `<g transform="rotate(-35 24 24)">` +
    r(C.steel, 3, 14, 42, 20, 6) +
    r(C.white, 3, 13, 42, 19, 6) +
    r(C.steelHi, 5, 14, 38, 4, 2) +
    r(C.sandHi, 15, 13, 18, 19) +
    s(C.sandDark, 1.8, 'M15 14v17M33 14v17') +
    r(C.red, 22, 17, 4, 11) +
    r(C.red, 18.5, 20.5, 11, 4) +
    c(C.steel, 9, 19, 1.3) + c(C.steel, 9, 26, 1.3) +
    c(C.steel, 39, 19, 1.3) + c(C.steel, 39, 26, 1.3) +
    `</g>`,

  can:
    // Perspective tin can with metallic top lid + pull ring + bold crimson label
    r(C.iron, 11, 10, 26, 31, 3) +
    r(C.steel, 11, 10, 24, 30, 3) +
    r(C.redDark, 11, 17, 26, 17) +
    r(C.red, 11, 17, 23, 17) +
    r(C.sandHi, 15, 21, 16, 8, 1) +
    r(C.red, 18, 23.5, 10, 3) +
    `<ellipse cx="24" cy="10" rx="13" ry="4.5" fill="${C.steelHi}"/>` +
    `<ellipse cx="24" cy="10" rx="10" ry="3" fill="${C.steel}"/>` +
    c(C.iron, 26, 10, 2.2) +
    s(C.steelHi, 2, 'M14 17v17'),

  water:
    // Ribbed sport water bottle with clear sky-blue water fill & white cap
    r(C.white, 19, 4, 10, 5, 1) +
    r(C.steel, 18, 8, 12, 2.5, 1) +
    p(C.blue, 'M20 10.5h8v4.5l5 5v21c0 2-1.5 3-3 3H18c-1.5 0-3-1-3-3V20l5-5Z') +
    p(C.blueHi, 'M20 10.5h4v4.5l-5 5v21c0 1.5.5 2.5 1.5 3H18c-1.5 0-3-1-3-3V20l5-5Z') +
    r(C.white, 15, 23, 18, 9) +
    r(C.blueHi, 17, 25.5, 14, 4) +
    s(C.denim, 2, 'M16 35h16M16 39h16'),

  meal:
    // Steel camp bowl (bright rim for dark BG contrast) + hearty stew + bold steam
    p(C.iron, 'M5 24h38c0 11-7 18-19 18S5 35 5 24Z') +
    p(C.steel, 'M5 24h34c0 9-6 15-16 15S5 33 5 24Z') +
    `<ellipse cx="24" cy="24" rx="19" ry="6" fill="${C.steelHi}"/>` +
    `<ellipse cx="24" cy="24" rx="16" ry="4.5" fill="${C.amberDark}"/>` +
    `<ellipse cx="24" cy="24.5" rx="14" ry="3.5" fill="${C.amber}"/>` +
    c(C.redHi, 18, 24, 2.4) + c(C.greenHi, 26, 23, 2.2) + c(C.sandHi, 31, 25, 2) +
    s(C.white, 2.5, 'M16 15c-2-3 2-5 0-8M24 14c-2-3 2-5 0-8M32 15c-2-3 2-5 0-8'),

  // ── Materials ───────────────────────────────────────────────────────────
  planks:
    // Stacked 3D-beveled timber boards with light end-grain cuts
    p(C.woodDark, 'M4 27h38l4 5v8H8l-4-5Z') +
    p(C.wood, 'M4 27h36v8H4Z') +
    p(C.woodHi, 'M4 27h36v2.5H4Z') +
    p(C.sand, 'M40 27l4 4v8l-4-4Z') +
    p(C.woodDark, 'M6 12h36l4 4v8H10l-4-4Z') +
    p(C.woodHi, 'M6 12h34v8H6Z') +
    p(C.sandHi, 'M40 12l4 4v8l-4-4Z') +
    s(C.woodDark, 2, 'M10 16h12M27 16h8M9 31h14M28 31h7'),

  nails:
    // Open crate/box of gleaming steel nails sticking boldly out the top
    p(C.steelHi, 'M13 5h8v3h-2.5v13h-3V8H13ZM21 3h8v3h-2.5v15h-3V6H21ZM29 6h8v3h-2.5v12h-3V9H29Z') +
    p(C.iron, 'M17 8h1.5v13H17ZM25 6h1.5v15H25ZM33 9h1.5v12H33Z') +
    r(C.woodDark, 6, 20, 36, 22, 2) +
    r(C.sand, 8, 22, 32, 18, 1) +
    r(C.wood, 5, 17, 38, 6, 1) +
    r(C.woodHi, 5, 17, 38, 2) +
    // Embossed flat-headed nail emblem on box label (no medical cross confusion)
    r(C.woodDark, 15, 26, 18, 11, 1) +
    p(C.sandHi, 'M18 28h12v2.5H18ZM22.5 30.5h3v3.5l-1.5 2-1.5-2Z'),

  tape:
    // 3/4 silver duct tape roll with a peeled sticky tab sticking out to the right
    p(C.steel, 'M24 31h20v8H22Z') +
    p(C.steelHi, 'M24 31h20v3H24Z') +
    c(C.iron, 21, 24, 16) +
    c(C.steel, 20, 23, 15.5) +
    s(C.steelHi, 3, 'M10 15a13 13 0 0 1 16-4') +
    c(C.wood, 20, 23, 8.5) +
    c(C.ink, 20, 23, 6),

  rope:
    // Tied hank/bundle of coiled hemp rope bound across the waist (distinct from tape/wire!)
    p(C.woodDark, 'M12 10c0-4 4-6 12-6s12 2 12 6v28c0 4-4 6-12 6s-12-2-12-6Z') +
    p(C.sand, 'M14 11c0-3 3-5 10-5s10 2 10 5v26c0 3-3 5-10 5s-10-2-10-5Z') +
    r(C.ink, 20, 11, 8, 26, 3) +
    s(C.woodDark, 2.2, 'M14 12l5 4M14 18l5 4M14 31l5 4M29 12l5 4M29 18l5 4M29 31l5 4') +
    r(C.wood, 11, 20, 26, 9, 2) +
    r(C.sandHi, 12, 21, 24, 3, 1) +
    s(C.woodDark, 2, 'M12 25h24') +
    s(C.sand, 3.5, 'M35 28c4 2 6 6 5 11'),

  wire:
    // Flanged industrial copper wire spool in side-3/4 view + loose copper tail
    s(C.amber, 3, 'M34 33c5 1 8 3 9 7') +
    r(C.amberDark, 14, 11, 20, 26) +
    r(C.amber, 14, 11, 18, 24) +
    s(C.amberHi, 2.4, 'M16 15h14M16 21h14M16 27h14M16 33h14') +
    r(C.slate, 8, 6, 32, 6, 2) +
    r(C.steel, 8, 6, 32, 2.5, 1) +
    r(C.slate, 8, 36, 32, 6, 2) +
    r(C.steel, 8, 36, 32, 2.5, 1) +
    r(C.steelHi, 41, 39, 3, 3),

  barbedWire:
    // Coiled steel concertina wire with bold protruding barbs
    s(C.iron, 3.5, 'M24 8a16 16 0 1 0 16 16') +
    s(C.steel, 3, 'M24 8a16 16 0 1 0 15.5 19M24 15a9 9 0 1 0 9 9') +
    s(C.steelHi, 2.4, 'M10 10l6 6M15 9l-5 6M6 25l7-2M8 21l3 7M15 41l4-7M13 36l7 2M33 41l-3-7M30 39l7-3M42 29l-7-3M40 24l-3 7'),

  cloth:
    // Folded layered linen/canvas rags with crisp highlights & ragged lower edge
    p(C.sandDark, 'M7 13l18-5 17 5-4 27-9-3-7 4-9-4-6 3Z') +
    p(C.sand, 'M8 11l16-4 16 5-3 24-9-3-7 4-9-3-4 2Z') +
    p(C.sandHi, 'M10 12l14-3 13 4-2 9-12-3-13 4Z') +
    s(C.woodDark, 2.2, 'M11 22l13-3 12 3M13 29l11-2 10 2'),

  chip:
    // Green PCB with gold edge fingers, central IC chip, and crisp gold traces
    p(C.greenDark, 'M6 9h31l5 5v25H6Z') +
    p(C.green, 'M6 9h30l4 4v24H6Z') +
    r(C.amber, 10, 35, 4, 5) + r(C.amber, 17, 35, 4, 5) + r(C.amber, 24, 35, 4, 5) + r(C.amber, 31, 35, 4, 5) +
    r(C.ink, 15, 16, 18, 14, 1) +
    r(C.slate, 17, 18, 14, 10) +
    s(C.amberHi, 2.2, 'M10 14v18M38 16v16M19 12v4M24 12v4M29 12v4M19 30v4M24 30v4M29 30v4') +
    c(C.steelHi, 10, 13, 1.5),

  gpu:
    // Dual-fan graphics card with bright silver bracket, PCB edge & high-contrast twin turbines
    r(C.steelHi, 40, 8, 4, 32, 1) +
    r(C.steel, 40, 8, 4, 5) +
    r(C.slate, 4, 12, 37, 23, 2) +
    r(C.steel, 4, 12, 37, 3) +
    r(C.dark, 6, 15, 33, 18) +
    r(C.green, 9, 35, 25, 5) +
    r(C.amber, 11, 38, 21, 2.5) +
    c(C.iron, 15, 24, 7.5) + c(C.ink, 15, 24, 5.5) +
    s(C.steelHi, 2, 'M15 19v10M10 24h10') + c(C.steelHi, 15, 24, 2.2) +
    c(C.iron, 31, 24, 7.5) + c(C.ink, 31, 24, 5.5) +
    s(C.steelHi, 2, 'M31 19v10M26 24h10') + c(C.steelHi, 31, 24, 2.2),

  pipe:
    // Heavy angled cylindrical steel pipe with dual coupling collars & hollow dark bore
    s(C.iron, 10, 'M11 37 37 11') +
    s(C.steel, 6.5, 'M10.5 36.5 36.5 10.5') +
    s(C.steelHi, 2.4, 'M10 34 34 10') +
    // Rounded lower coupling flange
    c(C.iron, 11, 37, 6) +
    c(C.steel, 11, 37, 4.5) +
    c(C.slate, 11, 37, 2.2) +
    // Upper coupling flange + open hollow dark bore
    c(C.steel, 37, 11, 6.5) +
    c(C.steelHi, 36, 10, 5.5) +
    c(C.steel, 37, 11, 5.2) +
    c(C.ink, 37, 11, 3.6),

  powder:
    // Faceted metal gunpowder tin with screw cap, bright rim & bold amber hazard diamond
    r(C.steel, 18, 5, 12, 5, 1) +
    r(C.steelHi, 19, 5, 10, 2) +
    p(C.slate, 'M12 10h24l6 8v23H6V18Z') +
    p(C.dark, 'M14 13h20l5 6v20H9V19Z') +
    p(C.iron, 'M12 10h24l2 3H10Z') +
    poly(C.amber, '24,18 35,28 24,38 13,28') +
    poly(C.amberHi, '24,20 32,28 24,36 16,28') +
    r(C.ink, 22.5, 22.5, 3, 6.5, 1) +
    c(C.ink, 24, 32, 1.8),

  alcohol:
    // Tall long-necked amber glass spirits bottle with cork & vintage square label
    r(C.woodHi, 20.5, 4, 7, 4, 1) +
    r(C.red, 20, 7, 8, 5) +
    p(C.amberDark, 'M20.5 12h7v7c4 2 6.5 5 6.5 9v15H14V28c0-4 2.5-7 6.5-9Z') +
    p(C.amber, 'M21 12h5v7c3.5 2 5.5 5 5.5 9v14H15.5V28c0-4 2-7 5.5-9Z') +
    s(C.amberHi, 2.2, 'M18 27v12') +
    r(C.sandHi, 16, 26, 16, 11, 1) +
    r(C.red, 18, 29, 12, 2.5) +
    r(C.woodDark, 19, 33, 10, 2),

  seeds:
    // Kraft seed packet with crimped top band & vivid sprout graphic
    r(C.sandDark, 9, 6, 30, 36, 2) +
    r(C.sand, 9, 6, 28, 35, 2) +
    r(C.moss, 9, 6, 30, 7, 1) +
    r(C.olive, 9, 6, 28, 3, 1) +
    r(C.white, 13, 16, 22, 21, 1) +
    s(C.greenDark, 3, 'M24 34V22') +
    p(C.green, 'M24 27c-6 0-8-4-8-8 6 0 8 4 8 8ZM24 25c0-5 3-8 8-8 0 5-3 8-8 8Z') +
    p(C.greenHi, 'M24 25c0-4 2-6 6-7-1 3-3 5-6 7Z'),

  hammer:
    // Classic claw hammer at -45°: curved wood grip, split claw back, flat cylindrical strike face
    p(C.wood, 'M7 38 25 19l4 4L11 43c-2 1-4-1-4-5Z') +
    p(C.woodHi, 'M8 38 25 19l2 2L10 40Z') +
    p(C.dark, 'M7 38l4 5-2 1-4-4Z') +
    p(C.iron, 'M20 15c1-5 5-9 10-10l-3 5 3 2 7-4 5 5-6 6-4-4-6 4Z') +
    p(C.steel, 'M29 12l8-4 5 5-6 6-4-4-4 2Z') +
    p(C.steelHi, 'M37 8l5 5-2 2-5-5Z'),

  wrench:
    // Combination spanner at -45°: crisp open C-jaw + recessed I-beam shank + box ring end
    p(C.steel, 'M41 11l-7 7-5-5 7-7c-7-3-14 3-12 11L9 32a7 7 0 1 0 7 7l15-15c8 2 14-5 10-13Z') +
    p(C.steelHi, 'M16 32l12-12 2 2-12 12Z') +
    c(C.ink, 11.5, 36.5, 3.2) +
    s(C.iron, 2.2, 'M17 31l12-12'),

  scrap:
    // Salvaged metal scrap cluster: notched broken gear + bolted steel plate + bright hex nut
    p(C.iron, 'M21 5h6l1 5 4 2 4-3 4 4-3 4 2 4 5 1v6l-5 1-2 4 3 4-4 4-4-3-4 2-1 5h-6l-1-5-4-2-4 3-4-4 3-4-2-4-5-1v-6l5-1 2-4-3-4 4-4 4 3 4-2Z') +
    c(C.ink, 24, 24, 7) +
    p(C.steel, 'M20 20l18-5 4 14-18 5Z') +
    p(C.steelHi, 'M20 20l18-5 1 3-18 5Z') +
    c(C.dark, 24, 24, 1.8) + c(C.dark, 36, 21, 1.8) +
    poly(C.amber, '13,29 19,29 22,34 19,39 13,39 10,34') +
    c(C.ink, 16, 34, 2.4),

  ammo:
    // Olive military ammo box + 3 crisp gleaming brass cartridges standing proud above
    [13, 21, 29].map(x =>
      p(C.amber, `M${x} 21v-10c0-3 1.5-5.5 3-7 1.5 1.5 3 4 3 7v10Z`) +
      p(C.amberHi, `M${x + 1} 21v-10c0-2 .8-4 2-5.5V21Z`) +
      r(C.red, x, 11, 6, 2),
    ).join('') +
    r(C.moss, 5, 20, 38, 22, 2) +
    r(C.olive, 5, 20, 38, 6, 1) +
    r(C.oliveHi, 5, 20, 38, 2) +
    r(C.amber, 21, 24, 6, 5, 1) +
    s(C.ink, 2, 'M5 26h38'),

  battery:
    // High-contrast 12V car battery: slate-iron casing with steel top cap, red + / steel - posts
    r(C.red, 9, 8, 8, 7, 1) +
    r(C.redHi, 10, 8, 6, 2.5) +
    r(C.steel, 31, 8, 8, 7, 1) +
    r(C.steelHi, 32, 8, 6, 2.5) +
    r(C.iron, 5, 14, 38, 28, 2) +
    r(C.steel, 5, 14, 38, 5, 1) +
    r(C.dark, 7, 19, 34, 21) +
    s(C.redHi, 3, 'M11 29h8M15 25v8') +
    s(C.steelHi, 3, 'M29 29h8') +
    p(C.amber, 'M25 22l-4 7h3l-1 6 5-7h-3Z'),

  fuel:
    // Classic red military jerrycan with top carry handle, angled spout & bold embossed X
    p(C.steel, 'M32 7l8 7-3 3-8-7Z') +
    p(C.redDark, 'M11 6h17v6h-4V9h-9v3h-4Z') +
    p(C.redDark, 'M8 12h23l9 9v21H8Z') +
    p(C.red, 'M8 12h21l9 9v19H8Z') +
    p(C.redHi, 'M8 12h21l2 2.5H8Z') +
    s(C.redDark, 3.5, 'M14 22l18 14M32 22 14 36') +
    s(C.redHi, 1.5, 'M14 21l18 14'),

  tire:
    // Chunky treaded rubber tire with bright outer tread blocks & crisp 5-spoke steel wheel rim
    c(C.slate, 24, 24, 19.5) +
    s(C.iron, 3.5, 'M24 3v4M24 41v4M3 24h4M41 24h4M9 9l3 3M36 36l3 3M39 9l-3 3M12 36l-3 3', 'square') +
    c(C.dark, 24, 24, 17.5) +
    c(C.steel, 24, 24, 11) +
    c(C.ink, 24, 24, 8.5) +
    s(C.steelHi, 2.5, 'M24 15v18M16.2 19.5l15.6 9M16.2 28.5l15.6-9') +
    c(C.steelHi, 24, 24, 4) +
    c(C.dark, 24, 24, 1.6),

  laptop:
    // Open ruggedized laptop with glowing sky-blue screen, code lines & angled silver deck
    r(C.iron, 8, 8, 32, 23, 2) +
    r(C.steel, 8, 8, 32, 2.5, 1) +
    r(C.denimDark, 11, 11, 26, 17) +
    r(C.blue, 12, 12, 24, 15) +
    p(C.blueHi, 'M12 12h24l-14 15H12Z') +
    s(C.white, 2, 'M15 16h9M15 20h14M15 24h6') +
    p(C.steel, 'M4 32h40l-3 8H7Z') +
    p(C.steelHi, 'M5 32h38v2.5H5Z') +
    r(C.dark, 18, 35.5, 12, 2.5, 1),

  coin:
    // Gleaming embossed crypto token with milled gold rim & crisp currency mark
    c(C.amberDark, 24, 24, 20) +
    c(C.amber, 24, 24, 18.5) +
    s(C.amberHi, 2.5, 'M11 13a16 16 0 0 1 20-3') +
    c(C.amberDark, 24, 24, 13.5) +
    c(C.amber, 24, 24, 12) +
    s(C.white, 3, 'M19 15v18M19 16h6.5c4.5 0 4.5 7.5 0 7.5H19h7.5c5 0 5 8.5 0 8.5H19M22 12v3M22 33v3'),

  plant:
    // Lush unmistakable 5-leaf serrated botanical herb
    s(C.moss, 3, 'M24 43V20') +
    p(C.green, 'M24 5c4 7 4 14 0 21-4-7-4-14 0-21Z') +
    p(C.greenHi, 'M24 5c2 6 2 13 0 20V5Z') +
    p(C.green, 'M7 15c8-1 14 4 17 13-9 0-15-5-17-13ZM41 15c-8-1-14 4-17 13 9 0 15-5 17-13Z') +
    p(C.greenHi, 'M8 16c6 0 11 3 14 10-7-1-12-4-14-10ZM40 16c-6 0-11 3-14 10 7-1 12-4 14-10Z') +
    p(C.moss, 'M10 34c5-4 10-3 14 3-6 2-11 1-14-3ZM38 34c-5-4-10-3-14 3 6 2 11 1 14-3Z'),

  pack:
    // Taped contraband brick parcel with true isometric projection
    p(C.steel, 'M5 16l7-6h29v22l-7 6H5Z') +
    p(C.white, 'M5 16h29v22H5Z') +
    p(C.steelHi, 'M5 16l7-6h29l-7 6Z') +
    p(C.olive, 'M16 16h7v22h-7Z') +
    p(C.oliveHi, 'M16 16l7-6h7l-7 6Z') +
    p(C.olive, 'M5 25h29v5H5Z') +
    p(C.moss, 'M34 25l7-6v5l-7 6Z'),

  book:
    // Thick hardcover field manual in 3/4 view with visible cream page block & bookmark
    p(C.redDark, 'M9 6h27l3 3v31H12c-2 0-3-1.5-3-3.5Z') +
    p(C.red, 'M12 6h25v29H12Z') +
    p(C.redHi, 'M12 6h3v29h-3Z') +
    p(C.white, 'M12 35h25v5H12c-1.5 0-2.5-1-2.5-2.5S10.5 35 12 35Z') +
    s(C.steel, 1.5, 'M13 37.5h23') +
    r(C.amber, 17, 13, 15, 3, 1) +
    r(C.amberHi, 17, 19, 10, 2.5, 1) +
    p(C.amber, 'M29 38v7l3-2.5 3 2.5v-7Z'),

  // ── Keys: every tier has its OWN signature bow shape + colour + bitting ──
  key:
    // Salvaged brass/steel house key — classic round bow, straight blade, 2 simple teeth
    c(C.amberDark, 15, 15, 11) +
    c(C.amber, 14.5, 14.5, 10) +
    c(C.ink, 14.5, 14.5, 4.5) +
    s(C.amberHi, 2, 'M9 12a7 7 0 0 1 7-4') +
    s(C.amberDark, 6.5, 'M23 23 41 41') +
    s(C.amber, 4.5, 'M22.5 22.5 40.5 40.5') +
    s(C.amber, 4, 'M32 32l5-5M37 37l4-4'),

  greenKey:
    // Green Safe Key — bold angular OCTAGONAL security bow + notched collar + double safe bit
    poly(C.keyGreenDark, '11,4 21,4 27,10 27,20 21,26 11,26 5,20 5,10') +
    poly(C.keyGreen, '11.5,5.5 20.5,5.5 25.5,10.5 25.5,19.5 20.5,24.5 11.5,24.5 6.5,19.5 6.5,10.5') +
    poly(C.keyGreenHi, '11.5,5.5 20.5,5.5 24,9 11,9 6.5,13.5 6.5,10.5') +
    r(C.ink, 12.5, 11.5, 7, 7, 1) +
    // Security collar + shaft + stepped safe bitting
    s(C.keyGreenHi, 3.5, 'M23 27l4-4') +
    s(C.keyGreenDark, 6.5, 'M24 24 42 42') +
    s(C.keyGreen, 4.5, 'M23.5 23.5 41.5 41.5') +
    p(C.keyGreen, 'M31 31l5-5 3 3-2 2 2 2 3-3 3 3-6 6Z') +
    s(C.keyGreenHi, 2, 'M25 23 41 39'),

  purpleKey:
    // Purple Special Room Key — ornate DIAMOND/RHOMBUS bow + twin collar + 3-tooth warded bit
    poly(C.keyPurpleDark, '16,3 29,16 16,29 3,16') +
    poly(C.keyPurple, '16,5 27,16 16,27 5,16') +
    poly(C.keyPurpleHi, '16,5 25,14 16,11 7,14') +
    poly(C.ink, '16,11 21,16 16,21 11,16') +
    // Double collar ring + shaft + 3 warded teeth
    s(C.keyPurpleHi, 3, 'M24 28l4-4M27 31l4-4') +
    s(C.keyPurpleDark, 6.5, 'M24 24 42 42') +
    s(C.keyPurple, 4.5, 'M23.5 23.5 41.5 41.5') +
    s(C.keyPurple, 3.8, 'M32 32l6-6M36 36l4-4M40 40l4-4') +
    s(C.keyPurpleHi, 2, 'M25 23 41 39'),

  legendaryKey:
    // Legendary Inner Vault Key — regal CROWNED QUATREFOIL bow + crisp jewel + twin-sided vault bit
    poly(C.keyGold, '6,10 8,3 14,8 20,3 22,10') +
    poly(C.keyGoldHi, '7,9 8.5,4.5 14,8.5 19.5,4.5 21,9') +
    c(C.keyGoldDark, 14, 16, 10.5) +
    c(C.keyGold, 10, 12, 5.5) + c(C.keyGold, 18, 12, 5.5) + c(C.keyGold, 10, 20, 5.5) + c(C.keyGold, 18, 20, 5.5) +
    c(C.keyGoldHi, 14, 16, 7.5) +
    c(C.keyGold, 14, 16, 6.2) +
    poly(C.ink, '14,11 19,16 14,21 9,16') +
    poly(C.white, '14,13 17,16 14,19 11,16') +
    // Ornate collar + gilded shaft + twin-sided master vault bit
    s(C.keyGoldHi, 4, 'M21 27l5-5') +
    s(C.keyGoldDark, 7, 'M23 24 42 42') +
    s(C.keyGold, 5, 'M22.5 23.5 41.5 41.5') +
    p(C.keyGold, 'M31 32l7-7 3 3-3 3 3 3 3-3 3 3-7 7Z') +
    s(C.keyGoldHi, 3, 'M32 35l-4 4M36 39l-3 3') +
    s(C.keyGoldHi, 2, 'M24 23 41 39'),

  flashlight:
    // Tactical aluminum torch at -35° with glowing amber lens & crisp beam rays
    `<g transform="rotate(-35 24 24)">` +
    r(C.slate, 3, 18, 23, 12, 2) +
    r(C.iron, 3, 18, 23, 4, 1) +
    s(C.dark, 2, 'M8 19v10M12 19v10') +
    r(C.redHi, 16, 15.5, 6, 3.5, 1) +
    p(C.steel, 'M26 18l8-5v22l-8-5Z') +
    p(C.steelHi, 'M26 18l8-5v5l-8 3Z') +
    r(C.amber, 34, 13, 4, 22, 1) +
    r(C.amberHi, 35, 15, 2.5, 18) +
    s(C.amberHi, 2.4, 'M41 16l5-3M41 24h6M41 32l5 3') +
    `</g>`,

  // ── Clothing & Gear ─────────────────────────────────────────────────────
  shirt:
    // Simple short-sleeve crew-neck olive T-shirt
    p(C.moss, 'M17 8 5 15l4 10 6-2v18h18V23l6 2 4-10-12-7c-1 4-4 6-7 6s-6-2-7-6Z') +
    p(C.olive, 'M17 8 6 15l3.5 8.5 5.5-2V39h18V21.5l5.5 2L42 15l-11-7c-1 4-4 6-7 6s-6-2-7-6Z') +
    p(C.oliveHi, 'M17 8 6 15l2 4 9-5c1 3 4 5 7 5s6-2 7-5l9 5 2-4-11-7c-1 4-4 6-7 6s-6-2-7-6Z') +
    s(C.moss, 2.2, 'M17 8c1 4 4 6 7 6s6-2 7-6'),

  jacket:
    // Structured long-sleeve field jacket with standing collar, front zip & 4 utility pockets
    p(C.moss, 'M16 6h16l11 8-2 22h-6l-1-14v20H14V22l-1 14H7L5 14Z') +
    p(C.olive, 'M15 11h18v30H15Z') +
    p(C.oliveHi, 'M16 6h16l2 5H14Z') +
    p(C.dark, 'M18 6h12l-6 7Z') +
    s(C.ink, 2.5, 'M24 13v29') +
    s(C.steel, 1.5, 'M24 14v27') +
    r(C.moss, 16, 17, 6, 7, 1) + r(C.moss, 26, 17, 6, 7, 1) +
    r(C.moss, 16, 28, 6, 9, 1) + r(C.moss, 26, 28, 6, 9, 1) +
    s(C.sand, 1.8, 'M16 19h6M26 19h6M16 30h6M26 30h6'),

  jeans:
    // Classic indigo denim jeans with amber stitching & cuffed hems
    p(C.denimDark, 'M12 6h24l3 36H27l-3-22-3 22H9Z') +
    p(C.denim, 'M13 6h22l2.5 34H27.5l-3.5-23-3.5 23H10.5Z') +
    p(C.blue, 'M13 10h6v18h-4Z') +
    s(C.amber, 2, 'M12 10h24M24 10v8') +
    s(C.sandHi, 2, 'M13 14c3 0 5-1 6-4M35 14c-3 0-5-1-6-4') +
    r(C.blueHi, 9.5, 39, 11, 3) + r(C.blueHi, 27.5, 39, 11, 3),

  cargo:
    // Tactical slate-navy police duty pants with steel-buckled belt & bold protruding thigh cargo pockets
    p(C.iron, 'M12 6h24l3 36H27l-3-21-3 21H9Z') +
    p(C.slate, 'M13 10h22l2.5 30H27.5l-3.5-22-3.5 22H10.5Z') +
    // Protruding cargo bellows pockets on outer thighs (distinct silhouette!)
    r(C.iron, 7, 21, 7, 11, 1) + r(C.iron, 34, 21, 7, 11, 1) +
    r(C.steel, 7, 21, 7, 3) + r(C.steel, 34, 21, 7, 3) +
    // Duty belt & silver buckle
    r(C.dark, 11, 6, 26, 4.5) +
    r(C.steelHi, 21, 5.5, 6, 5.5, 1) +
    // Reinforced knee pads
    r(C.dark, 12, 31, 7, 6, 1) + r(C.dark, 29, 31, 7, 6, 1) +
    s(C.iron, 1.8, 'M13 33h5M30 33h5'),

  pouch:
    // Compact MOLLE utility belt pouch with angled top flap & central buckle strap
    r(C.moss, 8, 12, 32, 29, 3) +
    r(C.olive, 10, 14, 28, 25, 2) +
    p(C.moss, 'M7 10h34v12l-17 6L7 22Z') +
    p(C.oliveHi, 'M7 10h34v4H7Z') +
    r(C.sand, 20, 21, 8, 11, 1) +
    r(C.ink, 22, 25, 4, 4) +
    s(C.moss, 2.5, 'M7 28h3M38 28h3M7 34h3M38 34h3'),

  rig:
    // Open H-harness tactical chest rig with 3 distinct magazine pouches & visible mag tops
    s(C.olive, 4.5, 'M13 6v14M35 6v14', 'square') +
    s(C.sand, 2, 'M11 12h4M33 12h4') +
    r(C.moss, 6, 19, 36, 22, 2) +
    // Three brass/dark mag tops peeking out above pouches
    r(C.slate, 10, 16, 6, 6) + r(C.slate, 21, 16, 6, 6) + r(C.slate, 32, 16, 6, 6) +
    r(C.olive, 8, 22, 9, 16, 1) + r(C.olive, 19.5, 22, 9, 16, 1) + r(C.olive, 31, 22, 9, 16, 1) +
    s(C.sandHi, 2.2, 'M9 26h7M20.5 26h7M32 26h7'),

  armor:
    // Heavy ballistic plate carrier vest with broad shoulders, collar & beveled strike plate
    p(C.iron, 'M12 5h8c0 5 8 5 8 0h8v10l6 6v21H6V21l6-6Z') +
    p(C.steel, 'M12 5h8c0 5 8 5 8 0h8v4H12Z') +
    p(C.slate, 'M13 16h22l3 4v18H10V20Z') +
    p(C.steelHi, 'M17 17h14l3 4v10H14V21Z') +
    p(C.iron, 'M18 19h12l2 3v7H16v-7Z') +
    s(C.steelHi, 2.4, 'M7 35h34M19 24h10'),

  smallBag:
    // Compact tan canvas sling/daypack (rounder, smaller silhouette, single buckle flap)
    s(C.woodDark, 3.5, 'M18 11V8h12v3') +
    p(C.wood, 'M13 17c0-5 4-7 11-7s11 2 11 7v22c0 2-2 3-4 3H17c-2 0-4-1-4-3Z') +
    p(C.sand, 'M14 17c0-4 4-6 10-6s10 2 10 6v21H14Z') +
    p(C.sandHi, 'M13 17c0-4 4-6 11-6s11 2 11 6l-3 8H16Z') +
    r(C.woodDark, 21, 20, 6, 10, 1) +
    r(C.amber, 22, 24, 4, 4),

  backpack:
    // Classic olive military rucksack with arched top lid, twin straps & side pouches
    s(C.ink, 3.5, 'M18 9V6h12v3') +
    r(C.moss, 6, 22, 6, 15, 2) + r(C.moss, 36, 22, 6, 15, 2) +
    p(C.olive, 'M11 16c0-6 5-8 13-8s13 2 13 8v26H11Z') +
    p(C.oliveHi, 'M11 17c0-6 5-9 13-9s13 3 13 9l-3 5H14Z') +
    r(C.moss, 15, 27, 18, 12, 2) +
    r(C.sand, 17, 17, 3, 12, 1) + r(C.sand, 28, 17, 3, 12, 1) +
    r(C.amber, 17, 22, 3, 3) + r(C.amber, 28, 22, 3, 3),

  largeBag:
    // Massive framed expedition cargo pack with rolled sleeping pad on top & wide side pods
    r(C.sand, 7, 4, 34, 9, 4) +
    r(C.sandHi, 9, 5, 30, 3, 1) +
    c(C.woodDark, 10, 8.5, 3) +
    r(C.ink, 15, 4, 3, 10) + r(C.ink, 30, 4, 3, 10) +
    r(C.iron, 4, 18, 7, 21, 2) + r(C.iron, 37, 18, 7, 21, 2) +
    r(C.moss, 10, 13, 28, 30, 2) +
    r(C.olive, 13, 15, 22, 12, 1) +
    r(C.slate, 13, 29, 22, 11, 1) +
    r(C.steel, 9, 39, 30, 4, 1) +
    r(C.amber, 21, 39, 6, 4, 1),

  boots:
    // Tall heavy laced combat boot with lighter charcoal highlights & chunky lugged sole
    p(C.slate, 'M10 6h17v19l12 5c3 1 5 4 5 8v4H10Z') +
    p(C.iron, 'M12 6h14v19l11 5c2 1 4 3 4 6H12Z') +
    p(C.dark, 'M12 10h12v17H12Z') +
    p(C.steel, 'M10 38h34v5H10Z') +
    s(C.ink, 2.5, 'M14 43v-2M20 43v-2M26 43v-2M32 43v-2M38 43v-2', 'square') +
    s(C.sandHi, 2.4, 'M20 11h7M20 16h7M20 21h7M23 26h7'),

  sneakers:
    // Sleek athletic runner in sky-blue & crisp white curved midsole
    p(C.denim, 'M6 17c5 3 9 2 12-3l14 11c6 1 11 4 11 10H6Z') +
    p(C.blue, 'M7 18c5 3 8 2 11-2l13 10c5 1 10 3 10 8H7Z') +
    p(C.white, 'M4 33h40v6c0 1-1 2-2 2H6c-1 0-2-1-2-2Z') +
    p(C.steel, 'M4 38h40v2.5H4Z') +
    s(C.white, 2.5, 'M20 21l4-4M25 25l4-4M10 27h11'),

  belt:
    // Thick leather utility belt with gleaming brass roller buckle & punched holes
    r(C.woodDark, 3, 17, 42, 14, 2) +
    r(C.wood, 3, 18, 42, 11, 1) +
    r(C.woodHi, 3, 18, 42, 3) +
    r(C.amberDark, 13, 13, 17, 22, 2) +
    r(C.amber, 14, 14, 15, 20, 2) +
    r(C.ink, 17, 17, 9, 14, 1) +
    r(C.amberHi, 21, 22.5, 9, 3, 1) +
    r(C.woodDark, 8, 16, 4, 16, 1) +
    c(C.ink, 35, 24, 1.8) + c(C.ink, 40, 24, 1.8),

  beanie:
    // Ribbed knit survival watch cap with thick folded cuff
    p(C.olive, 'M9 30C9 15 15 8 24 8s15 7 15 22Z') +
    p(C.oliveHi, 'M13 28c0-11 4-17 11-18-4 4-6 10-6 18Z') +
    r(C.moss, 6, 28, 36, 12, 3) +
    r(C.olive, 6, 28, 36, 4, 2) +
    s(C.oliveHi, 2.2, 'M12 31v6M18 31v6M24 31v6M30 31v6M36 31v6'),

  cap:
    // Baseball/patrol cap in crisp side profile with long jutting front visor bill
    p(C.olive, 'M6 28C6 16 12 9 22 9s15 7 15 19Z') +
    p(C.oliveHi, 'M10 27c0-10 4-15 11-16-4 4-6 9-6 16Z') +
    c(C.sandHi, 21, 8.5, 2.4) +
    p(C.moss, 'M6 26h28c7 0 11 3 12 8-10-3-24-3-40-1Z') +
    s(C.oliveHi, 2, 'M8 27h26c5 0 8 1.5 10 4'),

  boonie:
    // Wide-brimmed khaki jungle boonie hat with foliage band & chin cord
    p(C.sand, 'M13 26c0-11 3-15 11-15s11 4 11 15Z') +
    p(C.sandHi, 'M14 25c0-9 3-13 9-13-3 3-5 7-5 13Z') +
    r(C.olive, 12, 21, 24, 5) +
    s(C.moss, 2, 'M16 21v5M24 21v5M32 21v5') +
    p(C.sandDark, 'M3 30c6-4 13-5 21-5s15 1 21 5c-5 5-12 7-21 7S8 35 3 30Z') +
    p(C.sand, 'M4 29c6-3 12-4 20-4s14 1 20 4c-5 4-12 5-20 5S9 33 4 29Z') +
    s(C.wood, 2.2, 'M17 34c2 6 12 6 14 0'),

  sunglasses:
    // Tactical aviator shades: gunmetal frame with crisp steel brow bar & cyan-glinted dark lenses
    p(C.steel, 'M3 15h42v5l-1 2c-1 8-5 13-11 13s-9-4-10-10h-2c-1 6-4 10-10 10S5 30 4 22l-1-2Z') +
    r(C.steelHi, 3, 15, 42, 3, 1) +
    p(C.ink, 'M6 19h15l-1 7c-.8 5-3 7-7 7s-6-3-6.5-8Z') +
    p(C.ink, 'M27 19h15l-.5 6c-.5 5-2.5 8-6.5 8s-6.2-2-7-7Z') +
    p(C.denimDark, 'M7 20h12l-.8 5.5c-.6 4-2.5 5.5-5.5 5.5s-4.7-2-5.2-6Z') +
    p(C.denimDark, 'M28 20h12l-.5 5c-.5 4-2 6-5.2 6s-4.9-1.5-5.5-5.5Z') +
    s(C.blueHi, 2.6, 'M9 28l6-6M30 28l6-6'),

  balaclava:
    // Full-head tactical knit mask with contoured slate hood, shadowed eye slit & ribbed mouth vent
    p(C.slate, 'M8 43V21C8 10 14 4 24 4s16 6 16 17v22l-8 2H16Z') +
    p(C.iron, 'M10 21C10 11 15 6 24 6c-5 2-9 7-9 15v21h-5Z') +
    p(C.ink, 'M11 18c4-3 22-3 26 0v6c-4 2-22 2-26 0Z') +
    p(C.sandDark, 'M13 19.5c4-1.5 18-1.5 22 0v3.5c-4 1-18 1-22 0Z') +
    p(C.ink, 'M15 19.5h6l-1 2.8h-4ZM27 19.5h6l-1 2.8h-4Z') +
    s(C.dark, 2.2, 'M18 32h12M19 36h10M20 40h8'),

  // ── Specialty Loot & Mods ───────────────────────────────────────────────
  lockpick:
    // Open leather roll pouch displaying 3 gleaming distinct steel lockpicks
    r(C.woodDark, 6, 24, 36, 19, 2) +
    r(C.wood, 6, 24, 36, 6, 1) +
    r(C.sand, 6, 29, 36, 4) +
    s(C.steelHi, 3, 'M13 28V10c0-3 5-3 6 0') +
    s(C.steelHi, 3, 'M24 28V17l-2-3 4-3-2-4') +
    s(C.steelHi, 3, 'M35 28V9h6') +
    r(C.slate, 11, 25, 4, 14, 1) + r(C.slate, 22, 25, 4, 14, 1) + r(C.slate, 33, 25, 4, 14, 1),

  blueprint:
    // Unrolled cobalt schematic scroll with curled paper edges & technical grid/target
    r(C.denimDark, 5, 9, 38, 30, 2) +
    r(C.denim, 6, 10, 36, 28, 1) +
    r(C.blueHi, 4, 7, 40, 4, 2) +
    r(C.blueHi, 4, 37, 40, 4, 2) +
    s(C.white, 2, 'M11 16h13v16H11ZM24 22h12v10H24M11 24h7') +
    c(C.blueHi, 31, 17, 2.5),

  scope:
    // Tactical rifle optic at -25° with bright gunmetal body, turret, mounts & cyan lens
    `<g transform="rotate(-25 24 24)">` +
    r(C.iron, 15, 29, 5, 6, 1) + r(C.iron, 28, 29, 5, 6, 1) +
    r(C.steel, 21, 11, 7, 6, 1) +
    r(C.slate, 4, 15, 11, 16, 2) +
    r(C.iron, 15, 18, 16, 10) +
    r(C.slate, 31, 12, 12, 22, 2) +
    r(C.steelHi, 5, 16, 9, 3) +
    r(C.steelHi, 15, 18.5, 16, 2.5) +
    r(C.steelHi, 32, 13, 9, 3) +
    r(C.blueHi, 41, 14, 4, 18, 1) +
    `</g>`,

  silencer:
    // Fluted gunmetal suppressor at -35° with bright metallic ports & threaded muzzle collar
    `<g transform="rotate(-35 24 24)">` +
    r(C.slate, 4, 15, 32, 18, 2) +
    r(C.iron, 4, 15, 32, 5, 1) +
    r(C.steelHi, 6, 16.5, 28, 2) +
    s(C.steel, 2.5, 'M11 22v8M18 22v8M25 22v8') +
    r(C.steel, 36, 18, 8, 12, 1) +
    s(C.ink, 1.8, 'M39 18v12M42 18v12') +
    `</g>`,

  molotov:
    // Green glass bottle + stuffed cloth rag + large vibrant 3-tone incendiary flame
    p(C.red, 'M25 2c5 4 8 8 6 14H18c-3-5 1-10 7-14Z') +
    p(C.amber, 'M25 6c3 3 5 6 4 10h-8c-2-3 1-7 4-10Z') +
    p(C.white, 'M25 10c1.5 2 2 3.5 1.5 5.5h-3C23 13.5 24 12 25 10Z') +
    r(C.sandHi, 21, 14, 6, 5, 1) +
    p(C.greenDark, 'M20 18h8v4c5 2 7 6 7 10v11H13V32c0-4 2-8 7-10Z') +
    p(C.green, 'M20.5 18h6v4c4 2 6 6 6 10v10H14.5V32c0-4 2-8 6-10Z') +
    s(C.greenHi, 2.2, 'M17 31v8') +
    r(C.amber, 14.5, 31, 19, 6),

  barrel:
    // 55-gallon ribbed industrial steel drum with specular side & top bung caps
    r(C.denimDark, 10, 7, 28, 36, 2) +
    r(C.denim, 10, 7, 24, 35, 2) +
    r(C.blue, 13, 8, 5, 33) +
    r(C.steel, 8, 7, 32, 3.5, 1) +
    r(C.steel, 8, 18, 32, 3.5, 1) +
    r(C.steel, 8, 29, 32, 3.5, 1) +
    r(C.steel, 8, 40, 32, 3.5, 1) +
    r(C.steelHi, 14, 4, 5, 3, 1) + r(C.steelHi, 29, 4, 4, 3, 1),

  collector:
    // Rainwater collector: wide angled metal funnel + cyan droplets + strapped blue tank & spigot
    p(C.steel, 'M4 8h40l-12 11H16Z') +
    p(C.steelHi, 'M4 8h40v3H4Z') +
    p(C.blueHi, 'M12 11h24l-5 4H17Z') +
    r(C.denimDark, 12, 19, 24, 24, 2) +
    r(C.blue, 13, 20, 20, 22, 1) +
    r(C.blueHi, 15, 21, 5, 20) +
    s(C.steel, 2.6, 'M11 26h26M11 35h26') +
    s(C.steelHi, 3, 'M36 37h5v3'),

  generator:
    // Caged portable field generator with tubular frame, red tank, engine block & amber bolt
    s(C.steel, 3.2, 'M7 10h34v30H7Z') +
    r(C.red, 10, 12, 28, 8, 1) +
    r(C.redHi, 10, 12, 28, 3) +
    r(C.slate, 10, 20, 28, 18) +
    r(C.dark, 12, 22, 24, 14) +
    p(C.amber, 'M26 22l-8 8h5l-2 6 9-8h-5Z') +
    r(C.steelHi, 5, 39, 38, 4, 1),

  crate:
    // Reinforced nailed wooden supply crate (default unknown fallback)
    r(C.woodDark, 6, 8, 36, 32, 2) +
    r(C.wood, 10, 12, 28, 24) +
    s(C.woodDark, 2, 'M10 18h28M10 24h28M10 30h28') +
    s(C.sand, 4, 'M11 35 37 13') +
    s(C.sandHi, 3.5, 'M8 10h32v28H8Z', 'square'),

  // ── Stations, Actions & Shared Pickups ──────────────────────────────────
  lock:
    // Heavy beveled steel-iron security padlock with glowing amber keyhole
    s(C.steelHi, 5.5, 'M15 21v-7a9 9 0 0 1 18 0v7') +
    s(C.iron, 2, 'M15 21v-7a9 9 0 0 1 18 0v7') +
    r(C.steel, 8, 20, 32, 23, 3) +
    r(C.slate, 10, 22, 28, 19, 2) +
    r(C.dark, 12, 24, 24, 15, 1) +
    c(C.amberHi, 24, 30, 4) +
    p(C.amber, 'M22 32h4l1 6h-6Z'),

  trainDepart: trainBase(
    C.olive, C.oliveHi,
    s(C.ink, 3, 'M33 13h8M38 9.5 41.5 13 38 16.5') +
    s(C.white, 2.2, 'M33 13h8M38 9.5 41.5 13 38 16.5'),
  ),

  trainExtract: trainBase(
    C.amber, C.amberHi,
    s(C.ink, 3, 'M41 13h-8M36 9.5 32.5 13 36 16.5') +
    s(C.white, 2.2, 'M41 13h-8M36 9.5 32.5 13 36 16.5'),
  ),

  carExtract:
    // Rugged escape vehicle + bold green escape badge cleanly inside bounds
    p(C.steel, 'M4 25l5-9h19l7 9 7 2v9H4Z') +
    p(C.steelHi, 'M9 16h19l2 2.5H8Z') +
    p(C.denimDark, 'M11 18h8v7h-8ZM21 18h7l4 7H21Z') +
    p(C.blueHi, 'M12 19h5v4h-5ZM22 19h5l2 4h-7Z') +
    r(C.amberHi, 37, 28, 5, 3, 1) +
    r(C.redHi, 4, 28, 4, 3, 1) +
    c(C.ink, 13, 36, 6) + c(C.steel, 13, 36, 3.2) + c(C.dark, 13, 36, 1.3) +
    c(C.ink, 33, 36, 6) + c(C.steel, 33, 36, 3.2) + c(C.dark, 33, 36, 1.3) +
    c(C.ink, 38, 11, 8.5) +
    c(C.olive, 38, 11, 7) +
    s(C.white, 2.2, 'M34.5 11h7M38.5 8l3 3-3 3'),

  radio:
    // Military field transceiver with steel chassis rim, speaker grille, glowing amber dial & antenna waves
    s(C.steelHi, 3, 'M33 17 40 5') +
    c(C.amberHi, 40, 5, 2.2) +
    s(C.amber, 2, 'M30 8a6 6 0 0 1 5 2M27 5a10 10 0 0 1 9 3') +
    r(C.steel, 6, 17, 36, 25, 3) +
    r(C.slate, 8, 19, 32, 21, 2) +
    r(C.dark, 10, 21, 28, 17, 1) +
    c(C.iron, 17, 30, 6.5) +
    c(C.ink, 17, 30, 4.2) +
    c(C.steel, 17, 30, 1.8) +
    r(C.amber, 26, 23, 10, 5, 1) +
    r(C.amberHi, 28, 24.5, 4, 2) +
    c(C.steelHi, 28.5, 33.5, 2.3) +
    c(C.redHi, 34, 33.5, 2.2),

  workbench:
    // Sturdy workshop bench with mounted steel vise & resting tool silhouette
    r(C.woodDark, 8, 25, 5, 18) + r(C.woodDark, 35, 25, 5, 18) +
    r(C.wood, 9, 25, 3, 18) + r(C.wood, 36, 25, 3, 18) +
    r(C.wood, 10, 35, 28, 4) +
    r(C.woodDark, 4, 20, 40, 6, 1) +
    r(C.woodHi, 4, 20, 40, 3, 1) +
    r(C.steel, 9, 11, 12, 9, 1) +
    r(C.steelHi, 9, 11, 12, 3) +
    s(C.amber, 2.5, 'M21 15h6') +
    r(C.iron, 28, 14, 12, 3, 1) +
    r(C.steelHi, 34, 11, 5, 9, 1),

  campfire:
    // Crossed charred logs + layered 3-tone flame & sparks
    p(C.woodDark, 'M6 36 39 27l2 6L8 42Z') +
    p(C.wood, 'M9 27l33 9-2 6L7 33Z') +
    p(C.red, 'M24 5c2 6 10 10 10 19a10 10 0 0 1-20 0c0-4 2-8 5-11 0 3 1 5 3 7-1-6 0-11 2-15Z') +
    p(C.amber, 'M24 14c1 4 6 6 6 12a6 6 0 0 1-12 0c0-4 3-7 6-12Z') +
    p(C.white, 'M24 22c1 2 3 3 3 6a3 3 0 0 1-6 0c0-3 1.5-4 3-6Z') +
    c(C.amberHi, 11, 19, 1.8) + c(C.redHi, 38, 15, 1.8),

  drugLab:
    // Glowing Erlenmeyer chemistry flask with bubbling emerald reagent
    p(C.steelHi, 'M18 5h12v4h-3v9l12 18c2 3 0 7-4 7H13c-4 0-6-4-4-7l12-18V9h-3Z') +
    p(C.slate, 'M21 9h6v9l10 15c1.5 2.5 0 6-3 6H14c-3 0-4.5-3.5-3-6l10-15Z') +
    p(C.green, 'M14 29h20l4 6c1 2-1 4-3 4H13c-2 0-4-2-3-4Z') +
    p(C.greenHi, 'M16 29h16v3H16Z') +
    c(C.white, 20, 35, 2) + c(C.white, 27, 32, 1.6) + c(C.amberHi, 25, 22, 1.8),

  gardenPlot:
    // Raised timber garden bed with dark soil & 3 vigorous leafy sprouts
    r(C.woodDark, 4, 29, 40, 14, 2) +
    r(C.wood, 6, 31, 36, 10, 1) +
    r(C.ink, 6, 28, 36, 4) +
    s(C.woodDark, 2, 'M4 36h40M15 29v14M33 29v14') +
    s(C.moss, 3, 'M14 29V17M24 29V13M34 29V17') +
    p(C.green, 'M14 21c-5 0-7-3-7-7 5 0 7 3 7 7ZM24 18c-6 0-8-4-8-8 6 0 8 4 8 8ZM24 15c0-5 3-8 8-8 0 5-3 8-8 8ZM34 21c5 0 7-3 7-7-5 0-7 3-7 7Z') +
    p(C.greenHi, 'M24 15c0-4 2-6 6-7-1 3-3 5-6 7Z'),

  gpuRig:
    // Open-frame multi-tier aluminum mining rack with glowing GPU blades & amber LEDs
    r(C.steel, 6, 7, 36, 34, 2) +
    r(C.ink, 9, 10, 30, 28) +
    r(C.green, 11, 12, 26, 9, 1) +
    r(C.green, 11, 25, 26, 9, 1) +
    c(C.dark, 17, 16.5, 3) + c(C.steelHi, 17, 16.5, 1.2) +
    c(C.dark, 26, 16.5, 3) + c(C.steelHi, 26, 16.5, 1.2) +
    c(C.dark, 17, 29.5, 3) + c(C.steelHi, 17, 29.5, 1.2) +
    c(C.dark, 26, 29.5, 3) + c(C.steelHi, 26, 29.5, 1.2) +
    c(C.amberHi, 34, 15, 1.8) + c(C.amberHi, 34, 28, 1.8) +
    r(C.steelHi, 4, 40, 40, 4, 1),

  bed:
    // Wooden hideout bed with crisp pillow & folded slate-blue blanket
    r(C.wood, 5, 11, 4, 30, 1) +
    r(C.wood, 39, 19, 4, 22, 1) +
    r(C.woodDark, 5, 31, 38, 5) +
    r(C.white, 10, 21, 11, 9, 3) +
    r(C.blue, 19, 20, 20, 11, 2) +
    r(C.blueHi, 19, 20, 12, 4, 1) +
    r(C.denim, 19, 27, 20, 4),

  trader:
    // Wasteland merchant silhouette with field hat, olive coat & bold gold trade coin badge
    p(C.moss, 'M9 43V32c0-7 5-11 13-11s13 4 13 11v11Z') +
    p(C.olive, 'M11 43V32c0-5 4-9 11-9s11 4 11 9v11Z') +
    p(C.sand, 'M18 22l4 5 4-5Z') +
    c(C.sand, 22, 14, 6.5) +
    p(C.woodDark, 'M11 12c2-6 5-8 11-8s9 2 11 8Z') +
    r(C.wood, 9, 11, 26, 3.5, 1) +
    c(C.ink, 36, 34, 9) +
    c(C.amber, 36, 34, 7.5) +
    s(C.ink, 1.9, 'M38.2 31.6c-.4-.7-1.2-1-2.2-1-1.3 0-2.1.6-2.1 1.4 0 1.8 4.4 1 4.4 3.1 0 .9-.9 1.6-2.3 1.6-1 0-1.9-.4-2.3-1.1M36 29.2v9.6'),

  lootBag:
    // Plump cinched canvas loot sack tied at the neck with a rope knot
    p(C.sandDark, 'M17 7h14l-3 8h-8Z') +
    p(C.sand, 'M18 7h12l-2 7h-8Z') +
    p(C.sandDark, 'M12 19c0-4 4-6 12-6s12 2 12 6l5 16c1 5-2 8-7 8H14c-5 0-8-3-7-8Z') +
    p(C.sand, 'M13 19c0-4 4-5.5 11-5.5s11 1.5 11 5.5l4.5 15.5c1 4.5-2 7-6.5 7H15c-4.5 0-7.5-2.5-6.5-7Z') +
    p(C.sandHi, 'M15 21c1-3 3-4 6-5l-4 17c-2-1-3-3-3-6Z') +
    r(C.wood, 15, 13, 18, 4.5, 2) +
    r(C.amber, 21, 13, 6, 4.5, 1) +
    r(C.woodDark, 19, 27, 10, 8, 1) +
    s(C.sandHi, 2, 'M22 28v6M26 28v6'),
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
