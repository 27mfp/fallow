import { formatNumber, kg } from '../dom';
import { formatCountdown, formatElapsed } from '../game/raidTimer';
import { BODY_SLOTS, ITEM_IDS, ITEMS, type ItemCategory, type ItemId } from '../items';
import { KEY_ITEMS, KEY_TIER_NAMES, KEY_TIERS, ROLE_NAMES } from '../raid/loot';
import { SKILL_GROUP_NAMES, SKILL_GROUPS, SKILL_NAMES, type SkillId } from '../skills/data';
import { icon, type UiIcon } from '../ui/icons/ui-glyphs';
import { BODY_ICONS, CATEGORY_NAMES, SKILL_ICONS } from '../ui/panel/types';
import { el, iconAt, itemImage, normalize } from './dom';
import {
  BASE_TOKENS, LOW_VITAL, VITAL_COLOR_TOKENS, VITAL_PRESETS, VITAL_PRESET_IDS, VITAL_ROWS,
  moodlesFor, type MoodleDef, type VitalKey, type VitalPresetId,
} from './data';

interface VitalsRefs {
  rows: Map<VitalKey, { row: HTMLElement; bar: HTMLMeterElement; value: HTMLElement }>;
  moodles: HTMLElement;
  armor: HTMLElement;
  weight: HTMLElement;
  slots: HTMLElement;
  weightBadge: HTMLElement;
  stateLabel: HTMLElement;
}

function section(id: string, kicker: string, title: string, note?: string) {
  const node = el('section', 'lab-section');
  node.id = id;
  const head = el('header', 'lab-section-head');
  const titles = el('div', 'lab-section-titles');
  titles.append(el('span', 'lab-kicker', kicker), el('h2', 'lab-section-title', title));
  head.append(titles);
  if (note) head.append(el('p', 'lab-section-note', note));
  node.append(head);
  return node;
}

function sample(title: string, wide = false) {
  const card = el('article', `lab-sample${wide ? ' wide' : ''}`);
  card.append(el('h3', 'lab-sample-title', title));
  return card;
}

function captionTile(tile: HTMLElement, caption: string) {
  const item = el('div', 'lab-tile-item');
  item.append(tile, el('span', 'lab-tile-caption', caption));
  return item;
}

function glyphTile(name: UiIcon) {
  const tile = el('div', 'tile');
  const svg = icon(name);
  svg.classList.add('lab-glyph');
  tile.append(svg);
  return tile;
}

function buildHeader() {
  const header = el('header', 'lab-header');
  const inner = el('div', 'lab-shell lab-header-inner');
  const brand = el('div', 'lab-brand');
  brand.append(
    el('span', 'lab-kicker', 'Fallow · Interface lab'),
    el('h1', 'lab-title', 'Items & UI lab'),
    el('p', 'lab-tagline', 'Every item, icon and interface state in one page, using the game styles and data.'),
  );
  const counts = el('div', 'lab-counts');
  counts.setAttribute('aria-label', 'Content counts');
  const count = (value: string, label: string) => {
    const item = el('span', 'lab-count');
    item.append(el('strong', '', value), document.createTextNode(` ${label}`));
    return item;
  };
  counts.append(
    count(String(ITEM_IDS.length), 'items'),
    count(String(__UI_ICON_NAMES__.length), 'UI icons'),
    count(String(Object.keys(CATEGORY_NAMES).length), 'categories'),
  );
  inner.append(brand, counts);
  header.append(inner);
  return header;
}

function buildToolbar() {
  const toolbar = el('nav', 'lab-toolbar');
  toolbar.setAttribute('aria-label', 'Lab controls');
  const inner = el('div', 'lab-shell lab-toolbar-inner');

  const links = el('div', 'lab-nav');
  for (const [href, label] of [
    ['#items', 'Items'], ['#icons', 'Icons'], ['#vitals-section', 'Vitals'], ['#components', 'Components'],
    ['#typography', 'Type'], ['#palette', 'Palette'], ['#menu-sample', 'Menu'],
  ] as const) {
    const link = el('a', '', label);
    link.href = href;
    links.append(link);
  }

  const vitalsGroup = el('div', 'lab-toolbar-group');
  vitalsGroup.append(el('span', 'lab-control-label', 'Vitals'));
  const segmented = el('div', 'lab-segmented');
  segmented.setAttribute('role', 'group');
  segmented.setAttribute('aria-label', 'Vitals preset');
  const vitalButtons = new Map<VitalPresetId, HTMLButtonElement>();
  for (const id of VITAL_PRESET_IDS) {
    const button = el('button', '', VITAL_PRESETS[id].label);
    button.type = 'button';
    button.dataset.vitals = id;
    button.setAttribute('aria-pressed', String(id === 'full'));
    segmented.append(button);
    vitalButtons.set(id, button);
  }
  vitalsGroup.append(segmented);

  const toggles = el('div', 'lab-toolbar-group');
  const scanlines = el('button', '', 'Scanlines');
  scanlines.type = 'button';
  scanlines.id = 'toggle-scanlines';
  scanlines.setAttribute('aria-pressed', 'true');
  const motion = el('button', '', 'Reduce motion');
  motion.type = 'button';
  motion.id = 'toggle-motion';
  motion.setAttribute('aria-pressed', 'false');
  toggles.append(scanlines, motion);

  const searchWrap = el('label', 'lab-search-wrap');
  searchWrap.append(el('span', 'visually-hidden', 'Search items'));
  const search = el('input', 'lab-search');
  search.id = 'lab-item-search';
  search.type = 'search';
  search.placeholder = 'Search items…';
  search.autocomplete = 'off';
  search.spellcheck = false;
  searchWrap.append(search);

  inner.append(links, vitalsGroup, toggles, searchWrap);
  toolbar.append(inner);
  return { toolbar, vitalButtons, scanlines, motion, search };
}

function buildItemsSection() {
  const node = section('items', 'Content inventory', 'Items', 'Every catalogue entry with its real name, category and id. Rarity keys keep their slot colours.');

  const keyRow = el('div', 'lab-key-row');
  for (const id of ['green_key', 'purple_key', 'legendary_key'] as const) {
    const item = ITEMS[id];
    const card = el('article', 'lab-key-card');
    const tile = el('div', 'tile item-loot');
    tile.append(itemImage(id));
    const copy = el('div', 'lab-key-copy');
    copy.append(el('strong', 'lab-key-name', item.name), el('code', 'lab-item-id', item.id), el('p', 'lab-key-desc', item.description));
    card.append(tile, copy);
    keyRow.append(card);
  }
  node.append(keyRow);

  const bar = el('div', 'lab-item-bar');
  const chips = el('div', 'filter-chips lab-item-chips');
  chips.setAttribute('role', 'group');
  chips.setAttribute('aria-label', 'Filter by category');
  const chipButtons = new Map<string, HTMLButtonElement>();
  const addChip = (value: string, label: string) => {
    const button = el('button', '', label);
    button.type = 'button';
    button.dataset.category = value;
    button.setAttribute('aria-pressed', String(value === 'all'));
    chips.append(button);
    chipButtons.set(value, button);
  };
  addChip('all', `All ${ITEM_IDS.length}`);
  for (const category of Object.keys(CATEGORY_NAMES) as ItemCategory[]) {
    const count = ITEM_IDS.filter(id => ITEMS[id].category === category).length;
    addChip(category, `${CATEGORY_NAMES[category]} ${count}`);
  }
  const countEl = el('span', 'lab-result-count');
  bar.append(chips, countEl);
  node.append(bar);

  const grid = el('div', 'lab-item-grid');
  const cards: { node: HTMLElement; category: ItemCategory; haystack: string }[] = [];
  for (const id of ITEM_IDS) {
    const item = ITEMS[id];
    const card = el('article', 'lab-item-card');
    card.title = item.description;
    const tile = el('div', `tile item-${item.category}`);
    tile.append(itemImage(id));
    const copy = el('div', 'lab-item-copy');
    copy.append(
      el('strong', 'lab-item-name', item.name),
      el('span', 'lab-item-cat', CATEGORY_NAMES[item.category]),
      el('code', 'lab-item-id', item.id),
    );
    card.append(tile, copy);
    grid.append(card);
    cards.push({
      node: card,
      category: item.category,
      haystack: normalize(`${item.name} ${item.id} ${item.category} ${CATEGORY_NAMES[item.category]} ${item.description}`),
    });
  }
  const empty = el('p', 'lab-empty', 'No items match this filter.');
  empty.hidden = true;
  node.append(grid, empty);

  let query = '';
  let category = 'all';
  const apply = () => {
    const term = normalize(query.trim());
    let visible = 0;
    for (const card of cards) {
      const match = (category === 'all' || card.category === category) && (!term || card.haystack.includes(term));
      card.node.hidden = !match;
      if (match) visible++;
    }
    countEl.textContent = `Showing ${visible} of ${cards.length}`;
    empty.hidden = visible > 0;
    for (const [value, button] of chipButtons) button.setAttribute('aria-pressed', String(value === category));
  };
  for (const [value, button] of chipButtons) {
    button.addEventListener('click', () => {
      category = value;
      apply();
    });
  }
  apply();
  return {
    node,
    setQuery(value: string) {
      query = value;
      apply();
    },
  };
}

function buildIconsSection() {
  const names = [...__UI_ICON_NAMES__] as UiIcon[];
  const node = section('icons', 'Interface glyphs', 'UI icons', `${names.length} 24×24 stroke glyphs at 16, 18 and 24 px.`);
  const grid = el('div', 'lab-icon-grid');
  for (const name of names) {
    const card = el('article', 'lab-icon-card');
    const sizes = el('div', 'lab-icon-sizes');
    for (const size of [16, 18, 24] as const) {
      const cell = el('div', 'lab-icon-size');
      const holder = el('span', 'lab-icon-holder');
      holder.append(iconAt(name, size));
      cell.append(holder, el('span', 'lab-icon-px', String(size)));
      sizes.append(cell);
    }
    card.append(sizes, el('code', 'lab-icon-name', name));
    grid.append(card);
  }
  node.append(grid);
  return node;
}

function buildVitalsSection() {
  const node = section('vitals-section', 'Survivor status', 'Vitals', 'Full, medium, low and critical states using the HUD icons, meters and low-vital warning.');

  const preview = el('div', 'lab-preview-frame lab-live-vitals');
  const card = el('section', 'status-card lab-live-card');
  card.setAttribute('aria-label', 'Survivor status');
  const moodles = el('div');
  moodles.id = 'moodles';
  moodles.setAttribute('aria-label', 'Status');
  const vitals = el('div');
  vitals.id = 'vitals';
  const load = el('div', 'load-row');

  const armorBadge = el('span', 'stat');
  armorBadge.id = 'armor-badge';
  const armor = el('strong');
  armor.id = 'armor';
  armorBadge.append(iconAt('shield', 14), armor);

  const weightBadge = el('span', 'stat');
  weightBadge.id = 'weight-badge';
  const weight = el('strong');
  weight.id = 'carry-weight';
  weightBadge.append(iconAt('weight', 14), weight);

  const slotsBadge = el('span', 'stat');
  slotsBadge.id = 'slots-badge';
  const slots = el('strong');
  slots.id = 'carry-slots';
  slotsBadge.append(iconAt('backpack', 14), slots);

  load.append(armorBadge, weightBadge, slotsBadge);
  card.append(moodles, vitals, load);

  const rows: VitalsRefs['rows'] = new Map();
  for (const def of VITAL_ROWS) {
    const row = el('div', `vital vital-${def.key}`);
    row.title = def.label;
    const bar = el('meter');
    bar.max = 100;
    bar.setAttribute('aria-label', def.label);
    const value = el('span', 'vital-value');
    row.append(iconAt(def.icon), bar, value);
    vitals.append(row);
    rows.set(def.key, { row, bar, value });
  }

  const note = el('div', 'lab-live-note');
  const stateLabel = el('strong', 'lab-live-state');
  note.append(
    el('span', 'lab-kicker', 'Live sample'),
    stateLabel,
    el('p', 'lab-section-note', 'Use the Vitals control in the toolbar to switch presets.'),
  );
  preview.append(card, note);
  node.append(preview);

  const states = el('div', 'lab-vital-states');
  for (const id of VITAL_PRESET_IDS) {
    const preset = VITAL_PRESETS[id];
    const stateCard = el('section', 'status-card lab-state-card');
    stateCard.setAttribute('aria-label', `${preset.label} vitals`);
    const head = el('div', 'lab-state-head');
    head.append(el('span', 'lab-kicker', 'Vitals'), el('strong', 'lab-state-name', preset.label));
    const list = el('div', 'vitals-sample');
    for (const def of VITAL_ROWS) {
      const value = preset.values[def.key];
      const row = el('div', `vital vital-${def.key}${value <= LOW_VITAL ? ' low' : ''}`);
      row.title = def.label;
      const bar = el('meter');
      bar.max = 100;
      bar.value = value;
      bar.setAttribute('aria-label', `${def.label} · ${preset.label}`);
      row.append(iconAt(def.icon), bar, el('span', 'vital-value', String(value)));
      list.append(row);
    }
    stateCard.append(head, list);
    states.append(stateCard);
  }
  node.append(states);

  const refs: VitalsRefs = { rows, moodles, armor, weight, slots, weightBadge, stateLabel };

  const applyPreset = (id: VitalPresetId) => {
    const preset = VITAL_PRESETS[id];
    for (const [key, row] of rows) {
      const value = preset.values[key];
      row.bar.value = value;
      row.value.textContent = String(value);
      row.row.classList.toggle('low', value <= LOW_VITAL);
    }
    const chips = moodlesFor(preset.values, preset.weight, preset.maxWeight).map(moodle => {
      const chip = el('span', `moodle moodle-${moodle.severity}`);
      chip.title = moodle.label;
      chip.append(iconAt(moodle.icon, 12), el('span', '', moodle.label));
      return chip;
    });
    moodles.replaceChildren(...chips);
    armor.textContent = `${Math.round(preset.armor * 100)}%`;
    weight.textContent = `${formatNumber(preset.weight)}/${kg(preset.maxWeight)}`;
    slots.textContent = `${preset.slotsUsed}/${preset.slotsTotal}`;
    weightBadge.classList.toggle('low', preset.weight > preset.maxWeight * 0.85);
    stateLabel.textContent = preset.label;
  };

  return { node, applyPreset };
}

function buildComponentsSection() {
  const node = section('components', 'Interface states', 'Components', 'Real classes and markup for controls, slots, overlays and feedback.');

  const grid = el('div', 'lab-sample-grid');

  const buttons = sample('Buttons');
  const buttonRow = el('div', 'lab-row');
  const makeButton = (label: string, options: { className?: string; disabled?: boolean; pressed?: boolean } = {}) => {
    const button = el('button', options.className ?? '', label);
    button.type = 'button';
    if (options.disabled) button.disabled = true;
    if (options.pressed !== undefined) button.setAttribute('aria-pressed', String(options.pressed));
    return button;
  };
  buttonRow.append(
    makeButton('Normal'),
    makeButton('Hover', { className: 'lab-state-hover' }),
    makeButton('Focus', { className: 'lab-state-focus' }),
    makeButton('Pressed', { pressed: true }),
    makeButton('Disabled', { disabled: true }),
  );
  buttons.append(buttonRow);
  grid.append(buttons);

  const chips = sample('Filter chips');
  const chipRow = el('div', 'filter-chips lab-static-chips');
  chipRow.setAttribute('role', 'group');
  chipRow.setAttribute('aria-label', 'Category filter sample');
  for (const [name, label, pressed] of [['grid', 'All', true], ['blade', 'Weapon', false], ['food', 'Consumable', false], ['wrench', 'Material', false]] as const) {
    const button = el('button');
    button.type = 'button';
    button.title = label;
    button.setAttribute('aria-label', label);
    button.setAttribute('aria-pressed', String(pressed));
    button.append(icon(name));
    chipRow.append(button);
  }
  const filteredRow = el('div', 'lab-tile-row');
  const filteredTile = el('div', 'tile item-consumable filtered-out');
  filteredTile.append(itemImage('medkit'));
  filteredRow.append(captionTile(filteredTile, 'Filtered out'));
  chips.append(chipRow, filteredRow);
  grid.append(chips);

  const toasts = sample('Toasts');
  const toastList = el('div');
  toastList.id = 'toasts';
  toastList.setAttribute('role', 'status');
  for (const message of ['Picked up · First aid kit', 'Pockets sorted.', 'Safe unlocked with Green Key.']) {
    toastList.append(el('div', '', message));
  }
  toasts.append(toastList);
  grid.append(toasts);

  const moodlesSample = sample('Moodles');
  const moodleRow = el('div', 'moodles-row');
  const seen = new Set<string>();
  const moodleList: MoodleDef[] = [];
  for (const preset of [VITAL_PRESETS.low, VITAL_PRESETS.critical]) {
    for (const moodle of moodlesFor(preset.values, preset.weight, preset.maxWeight)) {
      const key = `${moodle.label}:${moodle.severity}`;
      if (seen.has(key)) continue;
      seen.add(key);
      moodleList.push(moodle);
    }
  }
  moodleList.push({ label: 'Wet', icon: 'rain', severity: 'warn' });
  for (const moodle of moodleList) {
    const chip = el('span', `moodle moodle-${moodle.severity}`);
    chip.title = moodle.label;
    chip.append(iconAt(moodle.icon, 12), el('span', '', moodle.label));
    moodleRow.append(chip);
  }
  moodlesSample.append(moodleRow);
  grid.append(moodlesSample);

  const tiles = sample('Inventory tiles', true);
  const tileRow = el('div', 'lab-tile-row');
  const tileWith = (id: ItemId, options: { quantity?: number; active?: boolean; caption: string }) => {
    const tile = el('div', `tile item-${ITEMS[id].category}${options.active ? ' active' : ''}`);
    tile.setAttribute('role', 'button');
    tile.setAttribute('aria-label', `${ITEMS[id].name} · ${options.caption}`);
    tile.title = `${ITEMS[id].name} · ${options.caption}`;
    tile.tabIndex = 0;
    tile.append(itemImage(id));
    if (options.quantity && options.quantity > 1) tile.append(el('span', 'quantity', `×${options.quantity}`));
    return captionTile(tile, options.caption);
  };
  tileRow.append(
    tileWith('bandage', { quantity: 3, caption: 'Stack' }),
    tileWith('green_key', { caption: 'Rare · green' }),
    tileWith('purple_key', { caption: 'Rare · purple' }),
    tileWith('legendary_key', { caption: 'Rare · gold' }),
    tileWith('rifle', { active: true, caption: 'Selected' }),
  );
  const emptyTile = el('div', 'tile empty');
  const emptyGlyph = icon('head');
  emptyGlyph.classList.add('placeholder');
  emptyTile.append(emptyGlyph);
  tileRow.append(captionTile(emptyTile, 'Empty'));
  tiles.append(tileRow);
  grid.append(tiles);

  const slots = sample('Empty and equipped slots');
  const gearRow = el('div', 'gear-row lab-gear-row');
  const vacant = el('div', 'gear-card vacant');
  const vacantTile = el('div', 'tile gear');
  const vacantGlyph = icon(BODY_ICONS.head);
  vacantGlyph.classList.add('placeholder');
  vacantTile.append(vacantGlyph);
  const vacantText = el('div', 'gear-text');
  vacantText.append(el('small', '', BODY_SLOTS.head), el('strong', '', 'Empty'));
  vacant.append(vacantTile, vacantText);

  const equipped = el('div', 'gear-card');
  const equippedTile = el('div', 'tile gear item-clothing');
  equippedTile.append(itemImage('armor_vest'));
  const equippedText = el('div', 'gear-text');
  equippedText.append(
    el('small', '', BODY_SLOTS.vest),
    el('strong', '', ITEMS.armor_vest.name),
    el('span', 'gear-meta', `${ITEMS.armor_vest.containerSlots} slots`),
  );
  equipped.append(equippedTile, equippedText);
  gearRow.append(vacant, equipped);
  slots.append(gearRow);
  grid.append(slots);

  const tooltipSample = sample('Item tooltip');
  const tooltip = el('div');
  tooltip.id = 'item-tooltip';
  tooltip.setAttribute('role', 'tooltip');
  const rifle = ITEMS.rifle;
  const weapon = rifle.weapon!;
  tooltip.append(
    el('strong', '', rifle.name),
    el('span', 'tip-meta', `${CATEGORY_NAMES[rifle.category]} · ${kg(rifle.weight)}`),
    el('p', '', rifle.description),
    el('span', 'tip-line', `Damage ${weapon.damage} · Range ${formatNumber(weapon.range)} m`),
    el('span', 'tip-hint', 'Double-click · Put in hands'),
  );
  tooltipSample.append(tooltip);
  grid.append(tooltipSample);

  const promptSample = sample('Interaction prompt');
  const prompt = el('div');
  prompt.id = 'interaction';
  prompt.append(el('kbd', '', 'E'), itemImage('key'), el('span', '', `Unlock ${ROLE_NAMES.pharmacy} · ${KEY_TIER_NAMES.green}`));
  promptSample.append(prompt);
  grid.append(promptSample);

  const doors = sample('Doors and keys');
  const doorRow = el('div', 'lab-tile-row');
  for (const [name, label] of [['doorLocked', 'Locked'], ['doorOpen', 'Open'], ['unlock', 'Unlocked']] as const) {
    doorRow.append(captionTile(glyphTile(name), label));
  }
  for (const tier of KEY_TIERS) {
    const tile = el('div', 'tile item-loot');
    tile.append(itemImage(KEY_ITEMS[tier]));
    doorRow.append(captionTile(tile, KEY_TIER_NAMES[tier]));
  }
  doors.append(doorRow);
  grid.append(doors);

  const raid = sample('Raid card', true);
  const raidGrid = el('div', 'lab-raid-grid');
  const variants = [
    {
      caption: 'Countdown', open: false, kicker: 'Raid 1', state: `Next train in ${formatCountdown(450)}`,
      percent: 38, car: 'Car · 3 parts missing', ready: false, carTitle: 'Missing: Battery, Tire, Fuel can',
    },
    {
      caption: 'Window open', open: true, kicker: 'Raid 1', state: `Train here · leaves in ${formatCountdown(72)}`,
      percent: 82, car: 'Car · 2 parts missing', ready: false, carTitle: 'Missing: Tire, Fuel can',
    },
    {
      caption: 'Car ready', open: false, kicker: 'Raid 2', state: `Next train in ${formatCountdown(125)}`,
      percent: 64, car: 'Car ready', ready: true, carTitle: 'The extraction car is ready to drive.',
    },
    {
      caption: 'Parts missing', open: true, kicker: 'Raid 2', state: `Train here · leaves in ${formatCountdown(48)}`,
      percent: 91, car: 'Car · 1 part missing', ready: false, carTitle: 'Missing: Battery',
    },
  ];
  for (const variant of variants) {
    const wrap = el('div', 'lab-raid-variant');
    wrap.append(el('span', 'lab-variant-label', variant.caption));
    const card = el('section', `raid-card${variant.open ? ' open' : ''}`);
    card.setAttribute('aria-label', 'Raid status');
    const head = el('div', 'raid-head');
    const iconWrap = el('span', 'raid-icon');
    iconWrap.append(iconAt('train', 18));
    const copy = el('div', 'raid-copy');
    copy.append(el('span', 'raid-kicker', variant.kicker), el('strong', 'raid-state', variant.state));
    head.append(iconWrap, copy);
    const progress = el('div', 'raid-progress');
    progress.setAttribute('aria-hidden', 'true');
    const fill = el('span', 'raid-fill');
    fill.style.width = `${variant.percent}%`;
    progress.append(fill);
    const foot = el('div', 'raid-foot');
    const car = el('span', `raid-car${variant.ready ? ' ready' : ''}`);
    car.title = variant.carTitle;
    car.append(iconAt('car', 14), el('span', 'raid-car-text', variant.car));
    foot.append(car);
    card.append(head, progress, foot);
    wrap.append(card);
    raidGrid.append(wrap);
  }
  raid.append(raidGrid);
  grid.append(raid);

  const panels = sample('Pause and extraction summary', true);
  const pair = el('div', 'lab-panel-pair');
  const pause = el('section');
  pause.id = 'pause';
  pause.innerHTML = `
    <div class="pause-panel" role="dialog" aria-modal="true" aria-labelledby="pause-title" aria-describedby="pause-note">
      <header class="pause-header">
        <h2 id="pause-title">Paused</h2>
        <p id="pause-note" class="pause-note">The game is on hold. Nothing moves until you resume.</p>
      </header>
      <div class="pause-actions">
        <button id="pause-resume" type="button" class="pause-button pause-primary"><span>Resume</span><kbd>Esc</kbd></button>
        <button id="pause-help" type="button" class="pause-button"><span>Help &amp; settings</span><kbd>H</kbd></button>
        <button id="pause-quit" type="button" class="pause-button"><span>Save &amp; quit to menu</span></button>
      </div>
    </div>`;
  const summary = el('section');
  summary.id = 'extraction-summary';
  summary.innerHTML = `
    <div class="summary-panel" role="dialog" aria-modal="true" aria-labelledby="extraction-title" aria-describedby="extraction-note">
      <p class="summary-kicker">Back at the hub</p>
      <h2 id="extraction-title">Extraction complete</h2>
      <p id="extraction-note" class="summary-note">You made it out of the raid.</p>
      <dl class="summary-stats">
        <div><dt>Method</dt><dd id="summary-method">Train</dd></div>
        <div><dt>Raid</dt><dd id="summary-raid">1</dd></div>
        <div><dt>Time in raid</dt><dd id="summary-time">${formatElapsed(522)}</dd></div>
        <div><dt>Items carried</dt><dd id="summary-items">14</dd></div>
      </dl>
      <button id="extraction-continue" type="button" class="summary-button">Continue</button>
    </div>`;
  pair.append(pause, summary);
  panels.append(pair);
  grid.append(panels);

  const skills = sample('Skills', true);
  const groups = el('div', 'lab-skill-groups');
  for (const [group, ids] of Object.entries(SKILL_GROUPS) as [keyof typeof SKILL_GROUPS, readonly SkillId[]][]) {
    const column = el('div', 'lab-skill-group');
    column.append(el('span', 'lab-kicker', SKILL_GROUP_NAMES[group]));
    for (const id of ids) {
      const chip = el('span', 'lab-skill-chip');
      chip.append(iconAt(SKILL_ICONS[id], 16), el('span', '', SKILL_NAMES[id]));
      column.append(chip);
    }
    groups.append(column);
  }
  skills.append(groups);
  grid.append(skills);

  node.append(grid);
  return node;
}

function buildTypographySection() {
  const node = section('typography', 'Type scale', 'Typography', 'Pixelify Sans for titles and controls; monospace for labels, body copy and data.');
  const grid = el('div', 'lab-type-grid');
  const specimen = (label: string, child: HTMLElement) => {
    const card = el('div', 'lab-type-card');
    card.append(el('span', 'lab-type-label', label), child);
    return card;
  };

  const title = el('div', 'pause-header');
  title.append(el('h2', '', 'Paused'));

  const button = el('button', 'pause-button pause-primary');
  button.type = 'button';
  button.append(el('span', '', 'Resume'), el('kbd', '', 'Esc'));

  const kicker = el('span', 'raid-kicker', 'Raid 1');
  const body = el('p', 'pause-note', 'The game is on hold. Nothing moves until you resume.');

  const stats = el('dl', 'summary-stats');
  const stat = (name: string, value: string) => {
    const item = el('div');
    item.append(el('dt', '', name), el('dd', '', value));
    return item;
  };
  stats.append(stat('Time in raid', formatElapsed(522)), stat('Items carried', '14'));

  grid.append(
    specimen('Title · Pixelify Sans 600', title),
    specimen('Button · Pixelify Sans 600', button),
    specimen('Label · mono uppercase', kicker),
    specimen('Body · mono 11px', body),
    specimen('Data · mono 700', stats),
  );
  node.append(grid);
  return node;
}

function buildPaletteSection() {
  const node = section('palette', 'Design tokens', 'Palette and tokens', 'Current values read from the live stylesheet tokens.');
  const cards: { value: HTMLElement; read: () => string }[] = [];

  const grid = el('div', 'lab-palette-grid');
  for (const [name, label] of BASE_TOKENS) {
    const card = el('div', 'lab-swatch-card');
    const swatch = el('div', 'lab-swatch');
    swatch.style.setProperty('--swatch', `var(${name})`);
    const copy = el('div', 'lab-swatch-copy');
    copy.append(el('code', 'lab-swatch-name', name), el('span', 'lab-swatch-label', label));
    const value = el('code', 'lab-swatch-value');
    card.append(swatch, copy, value);
    grid.append(card);
    cards.push({ value, read: () => getComputedStyle(document.documentElement).getPropertyValue(name).trim() });
  }
  node.append(grid);

  node.append(el('h3', 'lab-subtitle', 'Vital meters'));
  const vitalGrid = el('div', 'lab-palette-grid');
  for (const token of VITAL_COLOR_TOKENS) {
    const card = el('div', `lab-swatch-card ${token.className}`);
    const swatch = el('div', 'lab-swatch');
    swatch.style.setProperty('--swatch', 'var(--meter)');
    const copy = el('div', 'lab-swatch-copy');
    copy.append(el('code', 'lab-swatch-name', `--meter · ${token.key}`), el('span', 'lab-swatch-label', token.label));
    const value = el('code', 'lab-swatch-value');
    card.append(swatch, copy, value);
    vitalGrid.append(card);
    cards.push({ value, read: () => getComputedStyle(card).getPropertyValue('--meter').trim() });
  }
  node.append(vitalGrid);

  return {
    node,
    fill() {
      for (const card of cards) card.value.textContent = card.read() || '—';
    },
  };
}

function buildMenuSection() {
  const node = el('section', 'lab-section');
  node.id = 'menu-sample';
  const head = el('header', 'lab-section-head');
  const titles = el('div', 'lab-section-titles');
  titles.append(el('span', 'lab-kicker', 'Start menu'), el('h2', 'lab-section-title', 'Menu panel'));
  head.append(titles, el('p', 'lab-section-note', 'Home and settings panels with the real menu classes.'));
  node.append(head);

  const menu = el('div');
  menu.id = 'menu';
  menu.className = 'lab-menu-sample';
  menu.innerHTML = `
    <div class="lab-menu-grid">
      <section class="menu-panel" aria-label="Main menu">
        <div class="menu-actions">
          <button type="button" class="menu-button menu-primary" disabled>
            <span>Continue</span>
            <small class="menu-button-meta">No saves yet</small>
          </button>
          <button type="button" class="menu-button">
            <span>New Game</span>
            <small class="menu-button-meta">Start a new survivor</small>
          </button>
          <button type="button" class="menu-button">
            <span>Load Game</span>
            <small class="menu-button-meta">3 local slots</small>
          </button>
          <button type="button" class="menu-button">
            <span>Settings</span>
            <small class="menu-button-meta">Interface</small>
          </button>
        </div>
      </section>
      <section class="menu-panel" aria-labelledby="lab-menu-settings-title">
        <header class="menu-panel-header">
          <button class="menu-back" type="button">Back</button>
          <h2 id="lab-menu-settings-title">Settings</h2>
        </header>
        <div class="settings-list menu-settings">
          <button type="button" aria-pressed="true"><span>Minimap</span><strong>On</strong></button>
          <button type="button" aria-pressed="true"><span>Moodles</span><strong>On</strong></button>
          <button type="button" aria-pressed="true"><span>Scanlines</span><strong>On</strong></button>
          <button type="button" aria-pressed="false"><span>Reduce motion</span><strong>Off</strong></button>
        </div>
        <button type="button" class="menu-button menu-small menu-reset">Reset settings</button>
        <p class="menu-note">Settings are saved in this browser.</p>
      </section>
    </div>`;
  node.append(menu);
  return node;
}

function main() {
  const root = document.getElementById('lab-root');
  if (!root) throw new Error('Missing lab root element.');

  const hud = el('div', 'lab-hud');
  hud.id = 'hud';
  const header = buildHeader();
  const toolbar = buildToolbar();
  const main = el('main', 'lab-shell');

  const items = buildItemsSection();
  const icons = buildIconsSection();
  const vitals = buildVitalsSection();
  const components = buildComponentsSection();
  const typography = buildTypographySection();
  const palette = buildPaletteSection();
  main.append(items.node, icons, vitals.node, components, typography, palette.node);
  hud.append(header, toolbar.toolbar, main);

  const after = el('div', 'lab-shell lab-after');
  const menu = buildMenuSection();
  after.append(menu);

  root.append(hud, after);
  palette.fill();

  toolbar.search.addEventListener('input', () => items.setQuery(toolbar.search.value));

  const selectVitals = (id: VitalPresetId) => {
    vitals.applyPreset(id);
    for (const [presetId, button] of toolbar.vitalButtons) {
      button.setAttribute('aria-pressed', String(presetId === id));
    }
  };
  for (const [id, button] of toolbar.vitalButtons) {
    button.addEventListener('click', () => selectVitals(id));
  }
  selectVitals('full');

  toolbar.scanlines.addEventListener('click', () => {
    const next = toolbar.scanlines.getAttribute('aria-pressed') !== 'true';
    toolbar.scanlines.setAttribute('aria-pressed', String(next));
    document.documentElement.classList.toggle('ui-no-scanlines', !next);
  });

  toolbar.motion.addEventListener('click', () => {
    const next = toolbar.motion.getAttribute('aria-pressed') !== 'true';
    toolbar.motion.setAttribute('aria-pressed', String(next));
    document.documentElement.classList.toggle('ui-reduce-motion', next);
  });
}

main();
