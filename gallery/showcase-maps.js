import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import {
  AtmosphereController, formatClock, CITY_ENEMY_SPAWNS, CITY_LOOT_SPAWNS, CITY_EXTRACTIONS, CITY_POIS, CITY_HALF, WORLD_HALF,
} from './showcase-bundle.js';
import { makeCity, makeRural } from './map-scenes.js';
import { drawTactical, tierColors, toggleLayer } from './tactical-map.js';

const format = new Intl.NumberFormat('pt-PT', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const weatherNames = { limpo: 'Limpo', nublado: 'Nublado', chuva: 'Chuva', tempestade: 'Tempestade' };
const maps = {
  city: { load: makeCity, summary: `${2 * CITY_HALF} × ${2 * CITY_HALF} m · ${CITY_POIS.length} POIs` },
  rural: { load: makeRural, summary: `${2 * WORLD_HALF} × ${2 * WORLD_HALF} m` },
};
const aim = new THREE.Vector3(0, 0, -1);

export function mount(panel) {
  panel.innerHTML = `
    <div class="section-title"><h2>Mapas &amp; Atmosfera</h2><p id="map-summary"></p></div>
    <div class="surface map-controls">
      <div class="stack"><label for="map-choice">Mapa</label>
        <select id="map-choice">
          <option value="city">Cidade — Raid</option>
          <option value="rural">Zona Rural — Hub</option>
        </select>
      </div>
      <label class="range-control"><span>Hora <output id="map-clock">12:00</output></span>
        <input id="map-hour" type="range" min="0" max="1439" value="720" aria-describedby="map-clock">
      </label>
      <div class="stack">Clima
        <div class="button-row" role="group" aria-label="Clima">
          ${Object.entries(weatherNames).map(([id, name]) =>
            `<button data-weather="${id}" aria-pressed="${id === 'limpo'}">${name}</button>`).join('')}
        </div>
      </div>
      <div class="stack map-options">
        <label class="toggle"><input id="map-auto" type="checkbox"> Ciclo automático</label>
        <label class="toggle"><input id="map-cutaway" type="checkbox"> Cutaway transparente</label>
      </div>
    </div>
    <p id="map-danger" class="map-danger"></p>
    <div class="map-views">
      <section class="surface map-3d">
        <div class="card-title"><h3>Vista 3D</h3>
          <div class="button-row">
            <button id="zoom-in" aria-label="Aproximar">+</button>
            <button id="zoom-out" aria-label="Afastar">−</button>
            <button id="reset-camera">Repor vista</button>
          </div>
        </div>
        <div id="map-stage"><canvas id="map-canvas" aria-label="Mapa 3D"></canvas>
          <p id="map-loading" role="status">A carregar modelos…</p>
        </div>
        <p class="hint">Arrasta para orbitar · Usa a roda para ampliar</p>
      </section>
      <section class="surface tactical-card">
        <div class="card-title"><h3>Planta tática</h3></div>
        <div class="map-layers" role="group" aria-label="Camadas da planta">
          <label class="toggle enemies"><input data-markers="enemies" type="checkbox" checked> Inimigos (${CITY_ENEMY_SPAWNS.length})</label>
          <label class="toggle loot"><input data-markers="loot" type="checkbox" checked> Loot (${CITY_LOOT_SPAWNS.length})</label>
          <label class="toggle extractions"><input data-markers="extractions" type="checkbox" checked> Extrações (${CITY_EXTRACTIONS.length})</label>
        </div>
        <div class="tier-legend" aria-label="Níveis dos pontos de interesse">
          ${tierColors.map((color, index) => `<span style="color:${color}">T${index + 1}</span>`).join('')}
        </div>
        <div id="tactical-plot"></div>
        <div id="tactical-detail"></div>
      </section>
    </div>`;

  const choice = panel.querySelector('#map-choice');
  const summary = panel.querySelector('#map-summary');
  const hour = panel.querySelector('#map-hour');
  const clock = panel.querySelector('#map-clock');
  const auto = panel.querySelector('#map-auto');
  const cutaway = panel.querySelector('#map-cutaway');
  const danger = panel.querySelector('#map-danger');
  const stage = panel.querySelector('#map-stage');
  const loadStatus = panel.querySelector('#map-loading');
  const layersControl = panel.querySelector('.map-layers');
  const plot = panel.querySelector('#tactical-plot');
  const detail = panel.querySelector('#tactical-detail');
  const layers = { enemies: true, loot: true, extractions: true };

  const renderer = new THREE.WebGLRenderer({ canvas: panel.querySelector('#map-canvas'), antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 350);
  const orbit = new OrbitControls(camera, renderer.domElement);
  orbit.enableDamping = true;
  orbit.enablePan = true;
  orbit.minPolarAngle = 0.16;
  orbit.maxPolarAngle = Math.PI / 2 - 0.16;
  orbit.minZoom = 0.55;
  orbit.maxZoom = 8;
  const atmosphere = new AtmosphereController(scene, { timeOfDay: 12, weather: 'limpo' });
  const pointer = new THREE.Vector3();
  const cache = new Map();
  let activeMap;
  let request = 0;
  let frame = 0;
  let lastFrame;
  let shownClock;
  let fixedTime = 12;

  function resize() {
    const { clientWidth: width, clientHeight: height } = stage;
    if (!width || !height) return;
    const half = activeMap?.half ?? CITY_HALF;
    const aspect = width / height;
    const vertical = Math.max(half * 1.08, half * 1.34 / aspect);
    camera.top = vertical;
    camera.bottom = -vertical;
    camera.left = -vertical * aspect;
    camera.right = vertical * aspect;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
  }
  new ResizeObserver(resize).observe(stage);

  function resetView() {
    orbit.target.set(0, 1, 0);
    camera.position.set(-49, 80, 56);
    camera.zoom = 1;
    resize();
    orbit.update();
  }

  function focusMap({ x, z }) {
    const target = new THREE.Vector3(x, 1, z);
    camera.position.add(target.clone().sub(orbit.target));
    orbit.target.copy(target);
    camera.zoom = 2.8;
    camera.updateProjectionMatrix();
    orbit.update();
  }

  function zoom(factor) {
    camera.zoom = THREE.MathUtils.clamp(camera.zoom * factor, orbit.minZoom, orbit.maxZoom);
    camera.updateProjectionMatrix();
  }

  function updateClock() {
    const { timeOfDay } = atmosphere.getState();
    const reading = formatClock(timeOfDay);
    if (reading === shownClock) return;
    shownClock = reading;
    const [hours, minutes] = reading.split(':').map(Number);
    hour.value = hours * 60 + minutes;
    hour.setAttribute('aria-valuetext', reading);
    clock.value = reading;
    const { isNight, zombieSpeedMul, zombieAggroMul } = atmosphere.getDangerModifiers();
    danger.textContent = `${isNight ? 'Noite' : 'Dia'} · Zombies: velocidade ×${format.format(zombieSpeedMul)} · agressividade ×${format.format(zombieAggroMul)}`;
  }

  function animate(now) {
    frame = requestAnimationFrame(animate);
    const dt = lastFrame === undefined ? 0 : Math.min((now - lastFrame) / 1000, 0.1);
    lastFrame = now;
    orbit.update();
    pointer.set(orbit.target.x, 0, orbit.target.z);
    atmosphere.update(dt, pointer, aim);
    // Mantém a hora manual enquanto a chuva e a trovoada continuam animadas.
    if (!auto.checked) atmosphere.setTimeOfDay(fixedTime);
    updateClock();
    renderer.render(scene, camera);
  }

  function updateRoofs() {
    const enabled = cutaway.checked;
    activeMap?.group.traverse(object => {
      if (object.name.startsWith('roof')) {
        object.visible = !enabled;
        return;
      }
      if (!object.isMesh) return;
      let isExtWall = false;
      for (let cur = object; cur; cur = cur.parent) {
        if (cur.name.startsWith('wall_ext_')) { isExtWall = true; break; }
      }
      if (!isExtWall) return;
      if (!object.userData.__cutawayMats) {
        const mats = Array.isArray(object.material) ? object.material : [object.material];
        const cloned = mats.map(m => {
          const c = m.clone();
          c.userData.__orig = {
            transparent: m.transparent,
            opacity: m.opacity,
            depthWrite: m.depthWrite,
          };
          return c;
        });
        object.userData.__cutawayMats = cloned;
        object.material = Array.isArray(object.material) ? cloned : cloned[0];
      }
      for (const mat of object.userData.__cutawayMats) {
        if (enabled) {
          mat.transparent = true;
          mat.opacity = 0.24;
          mat.depthWrite = false;
        } else {
          const orig = mat.userData.__orig;
          mat.transparent = orig.transparent;
          mat.opacity = orig.opacity;
          mat.depthWrite = orig.depthWrite;
        }
        mat.needsUpdate = true;
      }
    });
  }

  async function switchMap() {
    const key = choice.value;
    const id = ++request;
    const definition = maps[key];
    summary.textContent = definition.summary;
    layersControl.hidden = key !== 'city';
    panel.querySelector('.tier-legend').hidden = key !== 'city';
    loadStatus.hidden = false;
    loadStatus.textContent = 'A carregar modelos…';
    activeMap?.group.removeFromParent();
    activeMap = undefined;
    plot.replaceChildren();
    detail.replaceChildren();
    if (!cache.has(key)) {
      cache.set(key, definition.load().catch(error => {
        cache.delete(key);
        throw error;
      }));
    }
    try {
      const map = await cache.get(key);
      if (id !== request) return;
      activeMap = map;
      scene.add(map.group);
      atmosphere.registerLampPosts(map.lamps);
      resetView();
      updateRoofs();
      drawTactical(plot, detail, map, key === 'city', focusMap, layers);
      renderer.render(scene, camera);
      loadStatus.hidden = true;
    } catch (error) {
      if (id !== request) return;
      console.error(error);
      loadStatus.textContent = 'Não foi possível carregar os modelos.';
      const retry = document.createElement('button');
      retry.textContent = 'Tentar novamente';
      retry.addEventListener('click', switchMap);
      loadStatus.append(' ', retry);
    }
  }

  choice.addEventListener('change', switchMap);
  hour.addEventListener('input', () => {
    fixedTime = hour.valueAsNumber / 60;
    atmosphere.setTimeOfDay(fixedTime);
    updateClock();
  });
  auto.addEventListener('change', () => { fixedTime = atmosphere.getState().timeOfDay; });
  cutaway.addEventListener('change', updateRoofs);
  const weatherButtons = panel.querySelectorAll('[data-weather]');
  for (const button of weatherButtons) {
    button.addEventListener('click', () => {
      atmosphere.setWeather(button.dataset.weather);
      for (const item of weatherButtons) item.setAttribute('aria-pressed', item === button);
    });
  }
  layersControl.addEventListener('change', event => {
    const { markers } = event.target.dataset;
    layers[markers] = event.target.checked;
    toggleLayer(plot, markers, layers[markers]);
  });
  panel.querySelector('#reset-camera').addEventListener('click', resetView);
  panel.querySelector('#zoom-in').addEventListener('click', () => zoom(1.25));
  panel.querySelector('#zoom-out').addEventListener('click', () => zoom(0.8));

  resetView();
  updateClock();
  void switchMap();
  return {
    setVisible(visible) {
      if (visible && !frame) {
        resize();
        frame = requestAnimationFrame(animate);
      } else if (!visible && frame) {
        cancelAnimationFrame(frame);
        frame = 0;
        lastFrame = undefined;
      }
    },
  };
}
