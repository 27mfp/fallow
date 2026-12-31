import * as THREE from 'three';
import { loadModel } from './models.js';
import { clone as skeletonClone } from 'three/addons/utils/SkeletonUtils.js';

const CHARACTERS = [
  ['survivor_male', 'Sobrevivente (M)'],
  ['survivor_female', 'Sobrevivente (F)'],
  ['survivor', 'Sobrevivente (clássico)'],
  ['raider', 'Saqueador'],
  ['trader', 'Comerciante'],
  ['scavenger', 'Catador'],
  ['zombie_a', 'Zombie A'],
  ['zombie_b', 'Zombie B'],
  ['zombie_c', 'Zombie C'],
  ['boss', 'Chefe'],
];

const WEAPONS = [
  ['knife', 'Faca de combate'],
  ['melee_axe', 'Machado'],
  ['wooden_bat', 'Taco de madeira'],
  ['barbed_bat', 'Taco com arame farpado'],
  ['pistol', 'Pistola 9 mm'],
  ['rifle', 'Rifle de assalto'],
  ['shotgun', 'Caçadeira'],
];

const ITEMS = [
  ['medkit', 'Estojo de primeiros socorros'], ['bandage', 'Ligadura'], ['ammo_box', 'Caixa de munições'],
  ['backpack', 'Mochila'], ['food_can', 'Lata de conserva'], ['water_bottle', 'Garrafa de água'],
  ['cooked_meal', 'Refeição cozinhada'], ['book', 'Livro'], ['key', 'Chave'], ['gpu', 'Placa gráfica'],
  ['laptop', 'Portátil'], ['crypto_coin', 'Moeda cripto'], ['drug_plant', 'Planta ilícita'],
  ['drug_pack', 'Embalagem de droga'], ['flashlight', 'Lanterna'], ['battery', 'Bateria'], ['tire', 'Pneu'],
  ['fuel_can', 'Bidão de combustível'], ['scrap_parts', 'Sucata'], ['wood_planks', 'Tábuas'],
  ['nails_box', 'Caixa de pregos'], ['duct_tape', 'Fita americana'], ['cloth_rags', 'Trapos'],
  ['rope', 'Corda'], ['wire_spool', 'Bobina de fio'], ['circuit_board', 'Placa de circuito'],
  ['steel_pipe', 'Tubo de aço'], ['gunpowder', 'Pólvora'], ['alcohol_bottle', 'Garrafa de álcool'],
  ['seeds_pack', 'Pacote de sementes'], ['hammer', 'Martelo'], ['wrench', 'Chave de bocas'],
  ['lockpick_set', 'Conjunto de gazuas'], ['blueprint', 'Projeto técnico'], ['armor_vest', 'Colete balístico'],
  ['weapon_scope', 'Mira ótica'], ['weapon_silencer', 'Silenciador'], ['molotov', 'Molotov'],
  ['barbed_wire', 'Arame farpado'], ['barrel', 'Barril'],
  ['tshirt', 'Camisola'], ['tactical_jacket', 'Casaco tático'], ['jeans', 'Calças de ganga'],
  ['police_pants', 'Calças de polícia'], ['chest_rig', 'Arnês tático'], ['tactical_pouch', 'Bolsa tática'],
  ['small_bag', 'Mala pequena'], ['large_backpack', 'Mala grande'], ['boots', 'Botas de combate'],
  ['sneakers', 'Sapatilhas'], ['belt', 'Cinto'], ['beanie', 'Gorro'], ['cap', 'Boné'],
  ['boonie_hat', 'Chapéu de abas'], ['sunglasses', 'Óculos de sol'], ['balaclava', 'Balaclava'],
  ['water_collector', 'Recolhedor de água'], ['generator', 'Gerador'],
  ['cargo_weapon_case', 'Caixa de armas'], ['cargo_money_bag', 'Saco de dinheiro'],
  ['cargo_jewelry_box', 'Estojo de joias'], ['cargo_art_statue', 'Estátua dourada'],
  ['cargo_safe', 'Cofre'],
];

const ATTACK_BY_ITEM = {
  knife: 'AttackStab', pistol: 'AttackShoot', rifle: 'AttackShoot', shotgun: 'AttackShotgun',
  melee_axe: 'Attack', wooden_bat: 'Attack', barbed_bat: 'Attack',
};

const GRIP_OFFSETS = { knife: 0.066, melee_axe: 0.21, pistol: -0.024 };
const OUTFIT_PRESETS = {
  base: ['body_head', 'body_torso', 'body_arms', 'body_legs', 'underwear', 'hair_default'],
  civil: ['body_head', 'body_torso', 'body_arms', 'body_legs', 'hair_default', 'top_tshirt', 'pants_jeans', 'shoes_sneakers', 'bag_small'],
  policia: ['body_head', 'body_torso', 'body_arms', 'body_legs', 'head_beanie', 'face_sunglasses', 'top_jacket', 'vest_rig', 'waist_belt', 'waist_pouch', 'pants_police', 'shoes_boots', 'bag_medium'],
  tatico: ['body_head', 'body_torso', 'body_arms', 'body_legs', 'head_hat', 'face_mask', 'top_jacket', 'vest_armor', 'waist_belt', 'waist_pouch', 'waist_holster', 'pants_police', 'shoes_boots', 'bag_large'],
};
const OUTFIT_NODES = new Set([
  'body_head', 'body_torso', 'body_arms', 'body_legs', 'underwear', 'hair_default',
  'head_beanie', 'head_cap', 'head_hat', 'face_sunglasses', 'face_mask',
  'top_tshirt', 'top_jacket', 'top_coat', 'vest_rig', 'vest_armor',
  'waist_belt', 'waist_pouch', 'waist_holster', 'pants_jeans', 'pants_police',
  'shoes_sneakers', 'shoes_boots', 'bag_small', 'bag_medium', 'bag_large',
]);
const MODULAR = new Set(['survivor_male', 'survivor_female']);

const CAMERA_PRESETS = {
  frente: [0, 0.12],
  lado: [Math.PI / 2, 0.1],
  '3/4': [Math.PI / 4, 0.28],
  tras: [Math.PI, 0.14],
};

function applyOutfit(model, nodes) {
  const visible = new Set(nodes);
  model.traverse(obj => {
    if (obj.name && OUTFIT_NODES.has(obj.name)) obj.visible = visible.has(obj.name);
  });
}

function findHand(model) {
  return model.getObjectByName('ArmR') ?? model.getObjectByName('Arm.R')
    ?? model.getObjectByName('UpperArmR') ?? model.getObjectByName('UpperArm.R') ?? null;
}

function fmt(value, digits = 3) {
  return Number(value).toFixed(digits);
}

export function mount(panel) {
  panel.innerHTML = `
    <div class="section-title">
      <h2>Laboratório de Animação</h2>
      <p>Simula cada personagem com qualquer arma ou item na mão. Revê os clips fotograma a fotograma, muda o ângulo da câmara e ajusta a pega para corrigir animações.</p>
    </div>
    <div class="lab-grid">
      <div class="lab-stage">
        <canvas id="lab-canvas" aria-label="Pré-visualização 3D do personagem com item na mão"></canvas>
        <div class="lab-hud">
          <span id="lab-clip-label">Idle</span>
          <span id="lab-frame-label">0 / 0</span>
        </div>
      </div>
      <aside class="lab-controls surface" aria-label="Controlos do laboratório">
        <div class="lab-row">
          <label class="lab-field">Personagem
            <select id="lab-character">
              ${CHARACTERS.map(([id, label]) => `<option value="${id}">${label}</option>`).join('')}
            </select>
          </label>
          <label class="lab-field" id="lab-outfit-field">Fato
            <select id="lab-outfit">
              <option value="base">Base</option>
              <option value="civil" selected>Civil</option>
              <option value="policia">Polícia</option>
              <option value="tatico">Tático</option>
            </select>
          </label>
        </div>
        <label class="lab-field">Item na mão
          <select id="lab-item">
            <option value="">Sem item</option>
            <optgroup label="Armas">
              ${WEAPONS.map(([id, label]) => `<option value="${id}">${label}</option>`).join('')}
            </optgroup>
            <optgroup label="Itens">
              ${ITEMS.map(([id, label]) => `<option value="${id}">${label}</option>`).join('')}
            </optgroup>
          </select>
        </label>
        <p class="hint" id="lab-item-info">Sem item na mão.</p>

        <div class="lab-block">
          <span class="lab-label">Animação</span>
          <div class="button-row" id="lab-clips"></div>
        </div>

        <div class="lab-block">
          <span class="lab-label">Reprodução</span>
          <div class="button-row">
            <button type="button" id="lab-play" aria-pressed="true">Pausa</button>
            <button type="button" id="lab-prev">◀ −1</button>
            <button type="button" id="lab-next">+1 ▶</button>
            <button type="button" id="lab-attack">Ataque da arma</button>
          </div>
          <input type="range" id="lab-frame" min="0" max="0" step="1" value="0" aria-label="Fotograma">
          <div class="lab-inline">
            <label class="lab-check"><input type="checkbox" id="lab-loop" checked> Repetir</label>
            <label class="lab-range">Velocidade <input type="range" id="lab-speed" min="0.1" max="1.6" step="0.05" value="1"><output id="lab-speed-out">1.00×</output></label>
          </div>
        </div>

        <div class="lab-block">
          <span class="lab-label">Câmara</span>
          <div class="button-row">
            <button type="button" data-cam="frente">Frente</button>
            <button type="button" data-cam="lado">Lado</button>
            <button type="button" data-cam="3/4" aria-pressed="true">3/4</button>
            <button type="button" data-cam="tras">Trás</button>
          </div>
        </div>

        <div class="lab-block">
          <span class="lab-label">Pega do item</span>
          <div class="lab-grid-3">
            ${['x', 'y', 'z'].map(axis => `<label class="lab-range">${axis.toUpperCase()} <input type="range" data-grip="pos-${axis}" min="-0.6" max="0.6" step="0.005" value="0"><output data-grip-out="pos-${axis}">0.000</output></label>`).join('')}
            ${['x', 'y', 'z'].map(axis => `<label class="lab-range">Rot ${axis.toUpperCase()} <input type="range" data-grip="rot-${axis}" min="-180" max="180" step="1" value="0"><output data-grip-out="rot-${axis}">0°</output></label>`).join('')}
            <label class="lab-range">Escala <input type="range" data-grip="scale" min="0.2" max="3" step="0.05" value="1.25"><output data-grip-out="scale">1.25×</output></label>
          </div>
          <button type="button" id="lab-grip-reset">Repor pega</button>
        </div>
      </aside>
    </div>`;

  const canvas = panel.querySelector('#lab-canvas');
  const stage = canvas.parentElement;
  const clipLabel = panel.querySelector('#lab-clip-label');
  const frameLabel = panel.querySelector('#lab-frame-label');
  const charSelect = panel.querySelector('#lab-character');
  const outfitField = panel.querySelector('#lab-outfit-field');
  const outfitSelect = panel.querySelector('#lab-outfit');
  const itemSelect = panel.querySelector('#lab-item');
  const itemInfo = panel.querySelector('#lab-item-info');
  const clipsEl = panel.querySelector('#lab-clips');
  const playBtn = panel.querySelector('#lab-play');
  const prevBtn = panel.querySelector('#lab-prev');
  const nextBtn = panel.querySelector('#lab-next');
  const attackBtn = panel.querySelector('#lab-attack');
  const frameSlider = panel.querySelector('#lab-frame');
  const loopInput = panel.querySelector('#lab-loop');
  const speedSlider = panel.querySelector('#lab-speed');
  const speedOut = panel.querySelector('#lab-speed-out');
  const gripReset = panel.querySelector('#lab-grip-reset');

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x12171a);
  scene.fog = new THREE.Fog(0x12171a, 7, 16);
  scene.add(new THREE.HemisphereLight(0xdfe6ea, 0x35322c, 1.15));
  const sun = new THREE.DirectionalLight(0xfff2dc, 1.55);
  sun.position.set(4, 8, 5);
  scene.add(sun);
  const fill = new THREE.DirectionalLight(0xc8d8e6, 0.45);
  fill.position.set(-5, 4, -5);
  scene.add(fill);

  const floor = new THREE.Mesh(
    new THREE.CircleGeometry(4.5, 48),
    new THREE.MeshStandardMaterial({ color: 0x22292c, roughness: 0.95 }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.002;
  scene.add(floor);
  const grid = new THREE.GridHelper(8, 16, 0x3a464a, 0x283236);
  grid.position.y = 0;
  scene.add(grid);
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.62, 0.66, 48),
    new THREE.MeshBasicMaterial({ color: 0x7f8c55, side: THREE.DoubleSide }),
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.002;
  scene.add(ring);

  const camera = new THREE.PerspectiveCamera(34, 1, 0.05, 60);
  let camYaw = CAMERA_PRESETS['3/4'][0];
  let camPitch = CAMERA_PRESETS['3/4'][1];
  let camDist = 3.5;
  let camTargetY = 0.95;

  let visible = true;
  let characterName = 'survivor_male';
  let itemName = '';
  let outfit = 'civil';
  let character = null;
  let characterModel = null;
  let itemModel = null;
  let grip = null;
  let mixer = null;
  let action = null;
  let clip = null;
  let clipName = 'Idle';
  let playing = true;
  let speed = 1;
  let frame = 0;
  const gripAdj = { 'pos-x': 0, 'pos-y': 0, 'pos-z': 0, 'rot-x': 0, 'rot-y': 0, 'rot-z': 0, scale: 1.25 };

  const clipButtons = new Map();
  let loadToken = 0;
  let itemToken = 0;

  function resize() {
    const w = Math.max(320, stage.clientWidth);
    const h = Math.max(280, stage.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(stage);
  resize();

  function updateCamera() {
    const cp = Math.cos(camPitch);
    camera.position.set(
      Math.sin(camYaw) * camDist * cp,
      camTargetY + Math.sin(camPitch) * camDist,
      Math.cos(camYaw) * camDist * cp,
    );
    camera.lookAt(0, camTargetY, 0);
  }

  function itemInfoText(id) {
    if (!id) return 'Sem item na mão.';
    const weapon = ATTACK_BY_ITEM[id];
    const kind = WEAPONS.some(([w]) => w === id) ? 'Arma' : 'Item';
    const attack = weapon ? ` · clip de ataque: ${weapon}` : '';
    return `${kind}${attack} · ajusta a pega abaixo se o modelo não encaixar na mão.`;
  }

  function applyGrip() {
    if (!grip) return;
    const baseZ = GRIP_OFFSETS[itemName] ?? 0;
    grip.position.set(0.018 + gripAdj['pos-x'], 0.57 + gripAdj['pos-y'], baseZ + gripAdj['pos-z']);
    grip.rotation.set(
      Math.PI + THREE.MathUtils.degToRad(gripAdj['rot-x']),
      THREE.MathUtils.degToRad(gripAdj['rot-y']),
      0.12 + THREE.MathUtils.degToRad(gripAdj['rot-z']),
    );
    if (itemModel) itemModel.scale.setScalar(gripAdj.scale);
    panel.querySelectorAll('[data-grip]').forEach(input => {
      const key = input.dataset.grip;
      input.value = String(gripAdj[key]);
      const out = panel.querySelector(`[data-grip-out="${key}"]`);
      if (!out) return;
      out.textContent = key === 'scale' ? `${fmt(gripAdj[key], 2)}×`
        : key.startsWith('rot') ? `${Math.round(gripAdj[key])}°` : fmt(gripAdj[key]);
    });
  }

  async function attachItem() {
    const token = ++itemToken;
    if (!characterModel) return;
    if (grip) {
      grip.removeFromParent();
      grip = null;
      itemModel = null;
    }
    if (!itemName) {
      itemInfo.textContent = itemInfoText('');
      return;
    }
    try {
      const asset = await loadModel(itemName);
      if (token !== itemToken || !characterModel) return;
      const hand = findHand(characterModel);
      if (!hand) {
        itemInfo.textContent = 'Este personagem não tem o osso Arm.R para segurar itens.';
        return;
      }
      itemModel = skeletonClone(asset.scene);
      grip = new THREE.Group();
      hand.add(grip);
      grip.add(itemModel);
      applyGrip();
      itemInfo.textContent = itemInfoText(itemName);
    } catch (error) {
      if (token === itemToken) itemInfo.textContent = `Não foi possível carregar ${itemName}: ${error}`;
    }
  }

  function framesOf(c) {
    return Math.max(1, Math.round(c.duration * 24));
  }

  function setFrame(next, wrap = true) {
    if (!action || !clip) return;
    const max = framesOf(clip);
    const value = wrap ? ((next % max) + max) % max : Math.max(0, Math.min(max - 1, next));
    frame = value;
    action.time = frame / 24;
    action.paused = true;
    playing = false;
    playBtn.textContent = 'Reproduzir';
    playBtn.setAttribute('aria-pressed', 'false');
    frameSlider.value = String(frame);
    mixer?.update(0);
  }

  function selectClip(name) {
    if (!mixer || !character) return;
    const next = character.animations.find(c => c.name === name);
    if (!next) return;
    if (action) action.stop();
    clip = next;
    clipName = name;
    action = mixer.clipAction(clip);
    action.reset();
    action.setEffectiveTimeScale(speed);
    action.setLoop(loopInput.checked ? THREE.LoopRepeat : THREE.LoopOnce, loopInput.checked ? Infinity : 1);
    action.clampWhenFinished = !loopInput.checked;
    action.play();
    action.paused = !playing;
    frame = 0;
    action.time = 0;
    frameSlider.max = String(framesOf(clip) - 1);
    frameSlider.value = '0';
    for (const [n, btn] of clipButtons) {
      btn.classList.toggle('active', n === name);
      btn.setAttribute('aria-pressed', String(n === name));
    }
    clipLabel.textContent = name;
    frameLabel.textContent = `0 / ${framesOf(clip) - 1}`;
    mixer.update(0);
  }

  function buildClipButtons(animations) {
    clipsEl.innerHTML = '';
    clipButtons.clear();
    for (const clip of animations) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = clip.name;
      btn.setAttribute('aria-pressed', 'false');
      btn.addEventListener('click', () => selectClip(clip.name));
      clipsEl.appendChild(btn);
      clipButtons.set(clip.name, btn);
    }
  }

  async function loadCharacter() {
    const token = ++loadToken;
    character = await loadModel(characterName);
    if (token !== loadToken) return;
    if (characterModel) scene.remove(characterModel);
    if (mixer) mixer.stopAllAction();
    characterModel = skeletonClone(character.scene);
    if (MODULAR.has(characterName)) applyOutfit(characterModel, OUTFIT_PRESETS[outfit]);
    scene.add(characterModel);
    outfitField.hidden = !MODULAR.has(characterName);
    const box = new THREE.Box3().setFromObject(characterModel);
    const height = Math.max(0.5, box.max.y - box.min.y);
    camTargetY = height * 0.55;
    camDist = height * 2.05;
    buildClipButtons(character.animations);
    mixer = new THREE.AnimationMixer(characterModel);
    await attachItem();
    if (token !== loadToken) return;
    selectClip(clipButtons.has(clipName) ? clipName : 'Idle');
    updateCamera();
  }

  charSelect.addEventListener('change', () => {
    characterName = charSelect.value;
    void loadCharacter();
  });
  outfitSelect.addEventListener('change', () => {
    outfit = outfitSelect.value;
    if (characterModel && MODULAR.has(characterName)) applyOutfit(characterModel, OUTFIT_PRESETS[outfit]);
  });
  itemSelect.addEventListener('change', () => {
    itemName = itemSelect.value;
    void attachItem();
  });
  playBtn.addEventListener('click', () => {
    if (!action) return;
    playing = !playing;
    if (playing && !loopInput.checked && action.time >= clip.duration - 1e-4) {
      action.reset();
      action.time = 0;
      frame = 0;
    }
    action.paused = !playing;
    playBtn.textContent = playing ? 'Pausa' : 'Reproduzir';
    playBtn.setAttribute('aria-pressed', String(playing));
  });
  prevBtn.addEventListener('click', () => setFrame(frame - 1));
  nextBtn.addEventListener('click', () => setFrame(frame + 1));
  attackBtn.addEventListener('click', () => {
    const recommended = ATTACK_BY_ITEM[itemName];
    if (recommended && clipButtons.has(recommended)) selectClip(recommended);
    else if (clipButtons.has('Attack')) selectClip('Attack');
  });
  frameSlider.addEventListener('input', () => setFrame(Number(frameSlider.value), false));
  loopInput.addEventListener('change', () => {
    if (!action) return;
    action.setLoop(loopInput.checked ? THREE.LoopRepeat : THREE.LoopOnce, loopInput.checked ? Infinity : 1);
    action.clampWhenFinished = !loopInput.checked;
    if (!loopInput.checked && action.time >= clip.duration - 1e-4) {
      action.reset();
      action.play();
      action.time = 0;
      frame = 0;
      mixer?.update(0);
    }
  });
  speedSlider.addEventListener('input', () => {
    speed = Number(speedSlider.value);
    speedOut.textContent = `${fmt(speed, 2)}×`;
    action?.setEffectiveTimeScale(speed);
  });
  for (const input of panel.querySelectorAll('[data-grip]')) {
    input.addEventListener('input', () => {
      gripAdj[input.dataset.grip] = Number(input.value);
      applyGrip();
    });
  }
  gripReset.addEventListener('click', () => {
    Object.assign(gripAdj, { 'pos-x': 0, 'pos-y': 0, 'pos-z': 0, 'rot-x': 0, 'rot-y': 0, 'rot-z': 0, scale: 1.25 });
    applyGrip();
  });
  for (const btn of panel.querySelectorAll('[data-cam]')) {
    btn.addEventListener('click', () => {
      panel.querySelectorAll('[data-cam]').forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
      [camYaw, camPitch] = CAMERA_PRESETS[btn.dataset.cam];
      updateCamera();
    });
  }

  let dragging = false;
  let lastX = 0, lastY = 0;
  canvas.addEventListener('pointerdown', e => {
    dragging = true;
    lastX = e.clientX; lastY = e.clientY;
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener('pointerup', () => { dragging = false; });
  canvas.addEventListener('pointermove', e => {
    if (!dragging) return;
    camYaw -= (e.clientX - lastX) * 0.01;
    camPitch = Math.max(-0.2, Math.min(0.9, camPitch + (e.clientY - lastY) * 0.006));
    lastX = e.clientX; lastY = e.clientY;
    updateCamera();
  });
  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    camDist = Math.max(1.4, Math.min(8, camDist * (1 + e.deltaY * 0.001)));
    updateCamera();
  }, { passive: false });

  let last = performance.now();
  function frameLoop(now) {
    requestAnimationFrame(frameLoop);
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (!visible || !characterModel) return;
    if (playing && action && mixer) {
      mixer.update(dt);
      const max = framesOf(clip);
      if (loopInput.checked) frame = Math.floor(action.time * 24) % max;
      else frame = Math.min(max - 1, Math.floor(action.time * 24));
      frameSlider.value = String(frame);
    }
    frameLabel.textContent = `${frame} / ${clip ? Math.max(0, framesOf(clip) - 1) : 0}`;
    renderer.render(scene, camera);
  }

  resize();
  requestAnimationFrame(frameLoop);
  void loadCharacter().catch(error => {
    itemInfo.textContent = `Não foi possível carregar o personagem: ${error}`;
  });

  return {
    setVisible(next) {
      visible = next;
      last = performance.now();
      if (next) { resize(); updateCamera(); }
    },
  };
}
