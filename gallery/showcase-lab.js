import * as THREE from 'three';
import { loadModel } from './models.js';
import { clone as skeletonClone } from 'three/addons/utils/SkeletonUtils.js';
import {
  applyHandGrip, applyHandPose, configureGripNode, createHandPoseRig, getHandGrip,
} from './showcase-bundle.js';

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
  knife: 'AttackStab', rifle: 'AttackShoot', shotgun: 'AttackShotgun',
  melee_axe: 'Attack', wooden_bat: 'Attack', barbed_bat: 'Attack',
  pistol: 'PistolShoot',
};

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
  frente: { yaw: 0, pitch: 0.12, distMul: 2.05, targetMul: 0.55 },
  lado: { yaw: Math.PI / 2, pitch: 0.1, distMul: 2.05, targetMul: 0.55 },
  '3/4': { yaw: Math.PI / 4, pitch: 0.28, distMul: 2.05, targetMul: 0.55 },
  tras: { yaw: Math.PI, pitch: 0.14, distMul: 2.05, targetMul: 0.55 },
  mao: { yaw: 0.48, pitch: 0.08, distMul: 0.72, targetMul: 0.62 },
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
            <label class="lab-check"><input type="checkbox" id="lab-treadmill" checked> Chão rolante</label>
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
            <button type="button" data-cam="mao">Mão (zoom)</button>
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
  const treadmillInput = panel.querySelector('#lab-treadmill');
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

  // Textura de grelha com marcas a cada 0,5 m para ver facilmente o contacto dos pés no chão rolante.
  const floorTexCanvas = document.createElement('canvas');
  floorTexCanvas.width = 256; floorTexCanvas.height = 256;
  const fctx = floorTexCanvas.getContext('2d');
  fctx.fillStyle = '#22292c';
  fctx.fillRect(0, 0, 256, 256);
  fctx.strokeStyle = '#364348';
  fctx.lineWidth = 4;
  fctx.strokeRect(2, 2, 252, 252);
  fctx.strokeStyle = '#2c373b';
  fctx.lineWidth = 2;
  fctx.beginPath();
  fctx.moveTo(128, 0); fctx.lineTo(128, 256);
  fctx.moveTo(0, 128); fctx.lineTo(256, 128);
  fctx.stroke();
  const floorTex = new THREE.CanvasTexture(floorTexCanvas);
  floorTex.wrapS = THREE.RepeatWrapping;
  floorTex.wrapT = THREE.RepeatWrapping;
  floorTex.repeat.set(9, 9);
  floorTex.colorSpace = THREE.SRGBColorSpace;
  const floor = new THREE.Mesh(
    new THREE.CircleGeometry(4.5, 48),
    new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.95 }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.002;
  scene.add(floor);
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.62, 0.66, 48),
    new THREE.MeshBasicMaterial({ color: 0x7f8c55, side: THREE.DoubleSide }),
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.002;
  scene.add(ring);

  // Distância de ciclo (m) por clip para o chão rolante acompanhar os pés a qualquer velocidade.
  const TREADMILL_CYCLE = { Walk: 1.388, Jog: 2.55, Run: 2.65, CrouchWalk: 1.18 };
  let treadmillDist = 0;
  let lastClipTime = 0;

  const camera = new THREE.PerspectiveCamera(34, 1, 0.05, 60);
  let camYaw = CAMERA_PRESETS['3/4'].yaw;
  let camPitch = CAMERA_PRESETS['3/4'].pitch;
  let camDist = 3.5;
  let camTargetX = 0;
  let camTargetY = 0.95;
  let camTargetZ = 0;
  let camHeight = 1.72;
  let camPreset = '3/4';

  let visible = true;
  let characterName = 'survivor_male';
  let itemName = '';
  let outfit = 'civil';
  let character = null;
  let characterModel = null;
  let handPoseRig = null;
  let itemModel = null;
  let grip = null;
  let mixer = null;
  let action = null;
  let clip = null;
  let clipName = 'Idle';
  let playing = true;
  let speed = 1;
  let frame = 0;
  const gripAdj = { 'pos-x': 0, 'pos-y': 0, 'pos-z': 0, 'rot-x': 0, 'rot-y': 0, 'rot-z': 0, scale: 1 };

  function loadDefaultGrip(id) {
    const base = getHandGrip(id);
    Object.assign(gripAdj, {
      'pos-x': base.pos[0], 'pos-y': base.pos[1], 'pos-z': base.pos[2],
      'rot-x': base.rot[0], 'rot-y': base.rot[1], 'rot-z': base.rot[2],
      scale: base.scale,
    });
  }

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
      camTargetX + Math.sin(camYaw) * camDist * cp,
      camTargetY + Math.sin(camPitch) * camDist,
      camTargetZ + Math.cos(camYaw) * camDist * cp,
    );
    camera.lookAt(camTargetX, camTargetY, camTargetZ);
  }

  function itemInfoText(id) {
    if (!id) return 'Sem item na mão.';
    const weapon = ATTACK_BY_ITEM[id];
    const kind = WEAPONS.some(([w]) => w === id) ? 'Arma' : 'Item';
    const attack = weapon ? ` · clip de ataque: ${weapon}` : '';
    return `${kind}${attack} · ajusta a pega abaixo se o modelo não encaixar na mão.`;
  }

  function evalMixerNow() {
    if (!mixer || !action) return;
    const t = action.time;
    const wasPaused = action.paused;
    action.paused = false;
    mixer.update(t > 1e-4 ? -1e-6 : 1e-6);
    action.time = t;
    mixer.update(0);
    action.paused = wasPaused;
  }

  function syncPose(dt = 0) {
    if (!mixer || !characterModel) return;
    const duration = clip?.duration ?? 0;
    const t = action && duration > 0 ? (((action.time % duration) + duration) % duration) : 0;
    if (clipName === 'Jump' && duration > 0) {
      const u = Math.max(0, Math.min(1, t / duration));
      // O clip UAL já eleva a anca (~0,30 m); somamos apenas o arco complementar para manter o enquadramento.
      characterModel.position.y = 0.26 * Math.sin(Math.PI * u);
    } else {
      characterModel.position.y = 0;
    }
    const cycle = TREADMILL_CYCLE[clipName];
    if (treadmillInput.checked && cycle && duration > 0) {
      if (dt > 0) {
        treadmillDist += dt * speed * (cycle / duration);
      } else {
        let delta = t - lastClipTime;
        if (delta < -duration * 0.5) delta += duration;
        else if (delta > duration * 0.5) delta -= duration;
        treadmillDist += (delta / duration) * cycle;
      }
      floorTex.offset.y = -(((treadmillDist % 1) + 1) % 1);
    }
    lastClipTime = t;
    applyHandPose(handPoseRig, grip, itemName || null, clipName, t, dt, duration);
  }

  function applyGrip() {
    if (grip) configureGripNode(grip);
    if (itemModel) {
      applyHandGrip(itemModel, itemName, {
        x: gripAdj['pos-x'], y: gripAdj['pos-y'], z: gripAdj['pos-z'],
        rx: gripAdj['rot-x'], ry: gripAdj['rot-y'], rz: gripAdj['rot-z'],
        scale: gripAdj.scale,
      });
    }
    panel.querySelectorAll('[data-grip]').forEach(input => {
      const key = input.dataset.grip;
      input.value = String(gripAdj[key]);
      const out = panel.querySelector(`[data-grip-out="${key}"]`);
      if (!out) return;
      out.textContent = key === 'scale' ? `${fmt(gripAdj[key], 2)}×`
        : key.startsWith('rot') ? `${Math.round(gripAdj[key])}°` : fmt(gripAdj[key]);
    });
    evalMixerNow();
    syncPose();
  }

  async function attachItem(resetGrip = true) {
    const token = ++itemToken;
    if (!characterModel) return;
    if (grip) {
      grip.removeFromParent();
      grip = null;
      itemModel = null;
    }
    if (!itemName) {
      itemInfo.textContent = itemInfoText('');
      evalMixerNow();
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
      configureGripNode(grip);
      hand.add(grip);
      grip.add(itemModel);
      if (resetGrip) loadDefaultGrip(itemName);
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
    evalMixerNow();
    syncPose();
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
    lastClipTime = 0;
    frameSlider.max = String(framesOf(clip) - 1);
    frameSlider.value = '0';
    for (const [n, btn] of clipButtons) {
      btn.classList.toggle('active', n === name);
      btn.setAttribute('aria-pressed', String(n === name));
    }
    clipLabel.textContent = name;
    frameLabel.textContent = `0 / ${framesOf(clip) - 1}`;
    evalMixerNow();
    syncPose();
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
    camHeight = Math.max(0.5, box.max.y - box.min.y);
    const preset = CAMERA_PRESETS[camPreset] ?? CAMERA_PRESETS['3/4'];
    camTargetY = camHeight * preset.targetMul;
    camDist = camHeight * preset.distMul;
    buildClipButtons(character.animations);
    mixer = new THREE.AnimationMixer(characterModel);
    handPoseRig = createHandPoseRig(characterModel);
    await attachItem(false);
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
      syncPose();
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
    if (itemName) loadDefaultGrip(itemName);
    else Object.assign(gripAdj, { 'pos-x': 0, 'pos-y': 0, 'pos-z': 0, 'rot-x': 0, 'rot-y': 0, 'rot-z': 0, scale: 1 });
    applyGrip();
  });
  for (const btn of panel.querySelectorAll('[data-cam]')) {
    btn.addEventListener('click', () => {
      panel.querySelectorAll('[data-cam]').forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
      camPreset = btn.dataset.cam;
      const preset = CAMERA_PRESETS[camPreset];
      camYaw = preset.yaw;
      camPitch = preset.pitch;
      camDist = camHeight * preset.distMul;
      camTargetX = 0;
      camTargetY = camHeight * preset.targetMul;
      camTargetZ = 0;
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
    camDist = Math.max(0.65, Math.min(8, camDist * (1 + e.deltaY * 0.001)));
    updateCamera();
  }, { passive: false });

  window.__lab = {
    setCamera(yaw, pitch, dist, targetY, targetX = 0, targetZ = 0) {
      camYaw = yaw;
      camPitch = pitch;
      camDist = dist;
      camTargetX = targetX;
      camTargetY = targetY;
      camTargetZ = targetZ;
      updateCamera();
    },
    renderNow() {
      if (characterModel) renderer.render(scene, camera);
    },
    snapshotDataUrl() {
      if (characterModel) renderer.render(scene, camera);
      return canvas.toDataURL('image/png');
    },
    state() {
      const quat = bone => bone.quaternion.toArray().map(n => Number(n.toFixed(3)));
      return {
        item: itemName, clip: clipName, frame,
        hasRig: Boolean(handPoseRig), hasGrip: Boolean(grip),
        armR: handPoseRig ? quat(handPoseRig.armR) : null,
        upperR: handPoseRig ? quat(handPoseRig.upperR) : null,
        foreR: handPoseRig ? quat(handPoseRig.foreR) : null,
        carryState: handPoseRig ? handPoseRig.hasCarryState : null,
      };
    },
  };

  let last = performance.now();
  function frameLoop(now) {
    requestAnimationFrame(frameLoop);
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (!visible || !characterModel) return;
    if (playing && action && mixer) {
      mixer.update(dt);
      syncPose(dt);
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
