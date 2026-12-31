import {
  CITY_POIS, CITY_ENEMY_SPAWNS, CITY_LOOT_SPAWNS, CITY_EXTRACTIONS, CITY_STATION,
} from './showcase-bundle.js';

export const tierColors = ['#bfd28a', '#8dcad8', '#e6b778', '#e4949f'];
const extractionNames = { train: 'Comboio', car: 'Carro', tunnel: 'Túnel' };
const ruralNames = {
  house_a: 'Casa A', house_b: 'Casa B', shop_small: 'Mercearia', gas_station: 'Posto de abastecimento',
  hideout_shack: 'Esconderijo', farm_barn: 'Celeiro', train_station: 'Estação',
};

function svg(tag, attributes = {}) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function rect({ minX, maxX, minZ, maxZ }, fill) {
  return svg('rect', { x: minX, y: minZ, width: maxX - minX, height: maxZ - minZ, fill });
}

function marker(point, shape, label, attributes) {
  const group = svg('g', { transform: `translate(${point.x} ${point.z})` });
  const title = svg('title');
  title.textContent = label;
  group.append(title, svg(shape, attributes));
  return group;
}

function showDetail(element, title, description, meta = '') {
  const heading = document.createElement('strong');
  heading.textContent = title;
  const text = document.createElement('p');
  text.textContent = description;
  const details = document.createElement('small');
  details.textContent = meta;
  element.replaceChildren(heading, text, details);
}

function itemLabel(id) {
  return id.replaceAll('_', ' ');
}

function extractionDetail(extraction) {
  if (extraction.kind === 'train') {
    return `A cada ${extraction.intervalSeconds / 60} min · embarque durante ${extraction.windowSeconds} s`;
  }
  const items = (extraction.allOf ?? extraction.anyOf).map(itemLabel);
  return extraction.allOf ? items.join(' + ') : items.join(' ou ');
}

export function drawTactical(container, detail, map, isCity, focusMap, layers) {
  const { footprints, roads, rail, half } = map;
  const chart = svg('svg', {
    viewBox: `${-half} ${-half} ${2 * half} ${2 * half}`,
    role: 'group', 'aria-label': 'Planta tática interativa',
  });
  const ground = { minX: -half, maxX: half, minZ: -half, maxZ: half };
  chart.append(rect(ground, '#252d25'));
  const grid = svg('g', { stroke: '#374338', 'stroke-width': 0.12, 'aria-hidden': 'true' });
  for (let i = -half + 4; i < half; i += 4) {
    grid.append(svg('path', { d: `M ${i} ${-half} V ${half} M ${-half} ${i} H ${half}` }));
  }
  chart.append(grid);
  for (const road of roads) chart.append(rect(road, '#454b4d'));
  if (rail) {
    chart.append(rect(rail, '#494031'));
    for (const z of [rail.minZ + 0.7, rail.maxZ - 0.7]) {
      chart.append(svg('path', { d: `M ${rail.minX} ${z} H ${rail.maxX}`, stroke: '#b7a481', 'stroke-width': 0.2 }));
    }
  }

  const byId = new Map(CITY_POIS.map(poi => [poi.id, poi]));
  for (const f of footprints) {
    const color = isCity ? tierColors[byId.get(f.id)?.tier - 1] : '#b7c46a';
    const box = svg('rect', {
      x: -f.halfW, y: -f.halfD, width: f.halfW * 2, height: f.halfD * 2,
      transform: `translate(${f.x} ${f.z}) rotate(${-f.ry * 180 / Math.PI})`,
      fill: color ?? '#aab4ba', 'fill-opacity': 0.22, stroke: color ?? '#aab4ba', 'stroke-width': 0.24,
    });
    chart.append(box);
  }

  const prompts = isCity ? CITY_POIS : footprints.map(f => ({ ...f, name: ruralNames[f.label] ?? f.label }));
  let selected = null;
  const overview = () => showDetail(detail, isCity ? 'Cidade — Raid' : 'Zona Rural — Hub',
    isCity ? 'Seleciona um ponto de interesse ou uma extração.' : 'Seleciona um edifício para o localizar na vista 3D.');
  overview();
  function addTarget(point, node, content) {
    const [label, ...lines] = content;
    node.classList.add('map-target');
    node.setAttribute('role', 'button');
    node.setAttribute('tabindex', '0');
    node.setAttribute('aria-label', label);
    const reveal = () => showDetail(detail, label, ...lines);
    const restore = () => selected ? selected() : overview();
    function select() {
      selected = reveal;
      reveal();
      focusMap(point);
    }
    node.addEventListener('pointerenter', reveal);
    node.addEventListener('pointerleave', restore);
    node.addEventListener('focus', reveal);
    node.addEventListener('blur', restore);
    node.addEventListener('click', select);
    node.addEventListener('keydown', event => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      select();
    });
    chart.append(node);
  }

  if (isCity) {
    for (const point of CITY_ENEMY_SPAWNS) {
      const dot = marker(point, 'path', itemLabel(point.kind), { d: 'M 0 -0.75 L 0.75 0.65 H -0.75 Z', fill: '#f08485' });
      dot.setAttribute('data-layer', 'enemies');
      chart.append(dot);
    }
    for (const point of CITY_LOOT_SPAWNS) {
      const dot = marker(point, 'rect', 'Loot', { x: -0.45, y: -0.45, width: 0.9, height: 0.9, fill: '#ffe394' });
      dot.setAttribute('data-layer', 'loot');
      chart.append(dot);
    }
    const label = svg('text', { x: CITY_STATION.x, y: CITY_STATION.z + 0.7, class: 'map-label' });
    label.textContent = 'Estação';
    chart.append(label);
  }

  for (const point of prompts) {
    const label = point.tier ? `T${point.tier} · ${point.name}` : point.name;
    const dot = marker(point, 'circle', label, {
      r: isCity ? 1.12 : 0.95, fill: tierColors[point.tier - 1] ?? '#bfd28a',
      stroke: '#182022', 'stroke-width': 0.28,
    });
    const text = svg('text', { y: point.id === 'bairro-residencial' ? -3.5 : -1.7, class: 'map-label' });
    text.textContent = point.name;
    dot.append(text);
    addTarget(point, dot, [
      label, point.description ?? `Localização (${point.x}, ${point.z})`,
      point.lootTable ? `${point.enemies.length} inimigos · ${point.lootPoints.length} pontos de loot · ${point.lootTable.map(itemLabel).join(', ')}` : '',
    ]);
  }

  if (isCity) {
    for (const point of CITY_EXTRACTIONS) {
      const label = extractionNames[point.kind];
      const dot = marker(point, 'path', label, { d: 'M 0 -1.35 L 1.35 0 L 0 1.35 L -1.35 0 Z', fill: '#9ae9bd', stroke: '#192a24', 'stroke-width': 0.25 });
      dot.setAttribute('data-layer', 'extractions');
      const text = svg('text', { y: -1.8, class: 'map-label' });
      text.textContent = label;
      dot.append(text);
      addTarget(point, dot, [label, extractionDetail(point)]);
    }
  }

  container.replaceChildren(chart);
  for (const [layer, enabled] of Object.entries(layers)) {
    toggleLayer(container, layer, enabled);
  }
}

export function toggleLayer(container, layer, enabled) {
  for (const marker of container.querySelectorAll(`[data-layer="${layer}"]`)) {
    marker.style.display = enabled ? '' : 'none';
  }
}
