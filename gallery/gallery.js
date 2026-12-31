import * as THREE from 'three';
import { loadModel } from './models.js';
import { clone as skeletonClone } from 'three/addons/utils/SkeletonUtils.js';

const CATEGORIES = {
  edificios: [
    'house_a', 'house_b', 'shop_small', 'pharmacy', 'electronics_shop', 'gun_shop',
    'hospital_block', 'factory_warehouse', 'mall_entrance', 'train_station', 'farm_barn',
    'gas_station', 'hideout_shack',
    'convenience_store', 'hardware_store', 'jewelry_store', 'nightclub_bar',
    'bank', 'police_station', 'hotel', 'museum_gallery', 'trailer_base', 'mansion_base',
  ],
  veiculos: ['car_sedan', 'car_pickup', 'car_van', 'car_wreck', 'train_wagon'],
  props: [
    'dead_tree_a', 'dead_tree_b', 'lamp_post', 'fence_segment', 'barrel', 'crate', 'dumpster',
    'bench', 'generator', 'water_collector', 'gpu_rig', 'workbench', 'garden_plot', 'radio',
    'safe', 'chest', 'loot_bag', 'street_sign',
    'campfire', 'bed', 'drug_lab',
    'fire_hydrant', 'mailbox', 'trash_bin', 'road_barrier', 'vending_machine', 'bus_stop',
    'trash_pile', 'cardboard_boxes',
    'cargo_workbench', 'grow_table',
  ],
  interiores: [
    'fridge', 'stove', 'kitchen_counter', 'dining_table', 'toilet', 'bathroom_sink', 'bathtub',
    'sofa_worn', 'sofa_luxury', 'bookshelf', 'tv_stand', 'bed_poor', 'bed_luxury', 'dresser_poor',
    'wardrobe_luxury', 'hospital_bed', 'medical_cabinet', 'office_desk', 'office_chair',
    'filing_cabinet', 'tool_cabinet', 'metal_shelf', 'basement_boiler', 'washing_machine',
    'cash_register_counter', 'store_fridge', 'store_shelf', 'gun_rack',
  ],
  personagens: ['survivor', 'survivor_male', 'survivor_female', 'zombie_a', 'zombie_b', 'zombie_c', 'raider', 'trader', 'scavenger', 'boss'],
  armas: ['pistol', 'rifle', 'shotgun', 'melee_axe', 'knife', 'barbed_bat', 'wooden_bat'],
  cargo: [
    'cargo_weed_plant', 'cargo_safe', 'cargo_weapon_case', 'cargo_money_bag',
    'cargo_art_statue', 'cargo_jewelry_box',
  ],
  itens: [
    'medkit', 'bandage', 'ammo_box', 'backpack', 'food_can', 'water_bottle', 'book', 'key',
    'gpu', 'laptop', 'crypto_coin', 'drug_plant', 'drug_pack', 'flashlight', 'battery', 'tire',
    'fuel_can', 'scrap_parts',
    'wood_planks', 'nails_box', 'duct_tape', 'cloth_rags', 'rope', 'wire_spool', 'circuit_board',
    'steel_pipe', 'gunpowder', 'alcohol_bottle', 'seeds_pack', 'cooked_meal', 'hammer', 'wrench',
    'lockpick_set', 'blueprint', 'armor_vest', 'weapon_scope', 'weapon_silencer', 'molotov',
    'tshirt', 'tactical_jacket', 'jeans', 'police_pants', 'tactical_pouch', 'chest_rig',
    'small_bag', 'large_backpack', 'barbed_wire',
    'boots', 'sneakers', 'belt', 'beanie', 'cap', 'boonie_hat', 'sunglasses', 'balaclava',
  ],
};

const CAT_LABEL = {
  edificios: 'Edifício', veiculos: 'Veículo', props: 'Prop', interiores: 'Interior',
  personagens: 'Personagem', armas: 'Arma', itens: 'Item', cargo: 'Cargo',
};

const allModels = [];
for (const [cat, names] of Object.entries(CATEGORIES)) {
  for (const name of names) allModels.push({ name, cat });
}

const grid = document.getElementById('grid');
const loading = document.getElementById('loading');
const countEl = document.getElementById('count');
const viewer = document.getElementById('viewer');
const viewerCanvas = document.getElementById('viewer-canvas');
const viewerName = document.getElementById('viewer-name');
const viewerCat = document.getElementById('viewer-cat');
const viewerInfo = document.getElementById('viewer-info');
const viewerAnims = document.getElementById('viewer-anims');
const viewerControls = document.getElementById('viewer-controls');

// --- Renderer partilhado para miniaturas (um só contexto WebGL) ---
const thumbSize = 256;
const thumbRenderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
thumbRenderer.setSize(thumbSize, thumbSize);
thumbRenderer.setPixelRatio(1);
thumbRenderer.outputColorSpace = THREE.SRGBColorSpace;

const WORLD_FRONT_NEG_Z = new Set(['edificios', 'veiculos', 'props', 'interiores', 'cargo']);

function thumbYawFor(cat) {
  // Edifícios, veículos e props têm frente em -Z no glTF; personagens, armas e itens em +Z.
  return WORLD_FRONT_NEG_Z.has(cat) ? -3 * Math.PI / 4 : Math.PI / 4;
}

function makeStage(renderer) {
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xdfe6ea, 0x3a3630, 1.15));
  const sun = new THREE.DirectionalLight(0xfff2dc, 1.5);
  sun.position.set(4, 8, 5);
  scene.add(sun);
  const fill = new THREE.DirectionalLight(0xc8d8e6, 0.45);
  fill.position.set(-5, 4, -5);
  scene.add(fill);
  scene.userData.sun = sun;
  scene.userData.fill = fill;
  return scene;
}
const thumbScene = makeStage(thumbRenderer);
const thumbCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 1000);

function orientStageLights(scene, yaw) {
  const sun = scene.userData.sun;
  const fill = scene.userData.fill;
  if (!sun) return;
  const keyYaw = yaw + 0.35;
  sun.position.set(Math.sin(keyYaw) * 7, 8, Math.cos(keyYaw) * 7);
  if (fill) {
    const fillYaw = yaw + Math.PI - 0.3;
    fill.position.set(Math.sin(fillYaw) * 6, 4, Math.cos(fillYaw) * 6);
  }
}

function frameModel(cam, object, isOrtho, aspect, yaw = Math.PI / 4) {
  const box = new THREE.Box3().setFromObject(object);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const hx = size.x * 0.5, hy = size.y * 0.5, hz = size.z * 0.5;
  const pitch = 0.52;
  const dir = new THREE.Vector3(
    Math.sin(yaw) * Math.cos(pitch),
    Math.sin(pitch),
    Math.cos(yaw) * Math.cos(pitch),
  ).normalize();
  const forward = dir.clone().negate();
  const right = new THREE.Vector3().crossVectors(forward, new THREE.Vector3(0, 1, 0)).normalize();
  const up = new THREE.Vector3().crossVectors(right, forward).normalize();

  // Projeção exata dos 8 vértices da caixa no plano da câmara (evita cortes em cubos como crate/safe)
  const projX = Math.abs(right.x) * hx + Math.abs(right.y) * hy + Math.abs(right.z) * hz;
  const projY = Math.abs(up.x) * hx + Math.abs(up.y) * hy + Math.abs(up.z) * hz;
  const projZ = Math.abs(forward.x) * hx + Math.abs(forward.y) * hy + Math.abs(forward.z) * hz;

  if (isOrtho) {
    const halfH = Math.max(projY, projX / aspect, 0.01) * 1.18;
    const dist = Math.max(projZ * 3, halfH * 4, 2);
    cam.position.copy(center).addScaledVector(dir, dist);
    cam.lookAt(center);
    cam.left = -halfH * aspect;
    cam.right = halfH * aspect;
    cam.top = halfH;
    cam.bottom = -halfH;
    cam.near = 0.01;
    cam.far = dist * 4 + projZ * 4;
    cam.updateProjectionMatrix();
  } else {
    const halfH = Math.max(projY, projX / aspect, 0.01) * 1.24;
    const fovRad = THREE.MathUtils.degToRad(cam.fov);
    const dist = halfH / Math.tan(fovRad * 0.5) + projZ;
    cam.position.copy(center).addScaledVector(dir, dist);
    cam.lookAt(center);
    cam.aspect = aspect;
    cam.near = 0.01;
    cam.far = dist * 4 + projZ * 4;
    cam.updateProjectionMatrix();
  }
  return { box, size, center };
}

const MODULAR_SURVIVORS = new Set(['survivor_male', 'survivor_female']);

const OUTFIT_NODES = [
  'body_head', 'body_torso', 'body_arms', 'body_legs', 'underwear', 'hair_default',
  'head_beanie', 'head_cap', 'head_hat',
  'face_sunglasses', 'face_mask',
  'top_tshirt', 'top_jacket', 'top_coat',
  'vest_rig', 'vest_armor',
  'waist_belt', 'waist_pouch', 'waist_holster',
  'pants_jeans', 'pants_police',
  'shoes_sneakers', 'shoes_boots',
  'bag_small', 'bag_medium', 'bag_large',
];

const OUTFIT_NODE_SET = new Set(OUTFIT_NODES);

const OUTFIT_PRESETS = {
  base: {
    label: 'Base (Nu)',
    head: 'none',
    face: 'none',
    top: 'none',
    vest: 'none',
    waist: [],
    pants: 'none',
    shoes: 'none',
    bag: 'none',
  },
  civil: {
    label: 'Civil',
    head: 'head_cap',
    face: 'none',
    top: 'top_tshirt',
    vest: 'none',
    waist: [],
    pants: 'pants_jeans',
    shoes: 'shoes_sneakers',
    bag: 'bag_small',
  },
  policia: {
    label: 'Polícia',
    head: 'head_beanie',
    face: 'face_sunglasses',
    top: 'top_jacket',
    vest: 'vest_rig',
    waist: ['waist_belt', 'waist_pouch'],
    pants: 'pants_police',
    shoes: 'shoes_boots',
    bag: 'bag_medium',
  },
  tatico: {
    label: 'Tático',
    head: 'head_hat',
    face: 'face_mask',
    top: 'top_jacket',
    vest: 'vest_armor',
    waist: ['waist_belt', 'waist_pouch', 'waist_holster'],
    pants: 'pants_police',
    shoes: 'shoes_boots',
    bag: 'bag_large',
  },
};

function applyOutfit(model, state, female = false) {
  const visible = new Set(['body_head', 'body_torso', 'body_arms', 'body_legs']);
  const hasTop = state.top && state.top !== 'none';
  const hasPants = state.pants && state.pants !== 'none';
  // No modelo feminino a peça inclui o top, tal como no jogo.
  if (!hasPants || (female && !hasTop)) visible.add('underwear');
  const hasHead = state.head && state.head !== 'none';
  const hasGlasses = state.face === 'face_sunglasses' || state.face === 'both';
  const hasMask = state.face === 'face_mask' || state.face === 'both';
  if (!hasHead && !hasMask) visible.add('hair_default');
  if (hasHead) visible.add(state.head);
  if (hasGlasses) visible.add('face_sunglasses');
  if (hasMask) visible.add('face_mask');
  if (hasTop) visible.add(state.top);
  if (state.vest && state.vest !== 'none') visible.add(state.vest);
  if (Array.isArray(state.waist)) {
    for (const w of state.waist) visible.add(w);
  }
  if (hasPants) visible.add(state.pants);
  if (state.shoes && state.shoes !== 'none') visible.add(state.shoes);
  if (state.bag && state.bag !== 'none') visible.add(state.bag);

  model.traverse(obj => {
    if (!obj.name || !OUTFIT_NODE_SET.has(obj.name)) return;
    obj.visible = visible.has(obj.name);
  });
}

function cloneOutfitState(preset) {
  return { ...preset, waist: [...preset.waist] };
}

function countTriangles(object) {
  let tris = 0;
  object.traverse(o => {
    if (o.isMesh && o.geometry) {
      const g = o.geometry;
      tris += g.index ? g.index.count / 3 : (g.attributes.position?.count ?? 0) / 3;
    }
  });
  return Math.round(tris);
}

// --- Carregar tudo e desenhar as miniaturas ---
const loaded = new Map();

async function loadAll() {
  await Promise.all(allModels.map(async entry => {
    try {
      const gltf = await loadModel(entry.name);
      entry.scene = gltf.scene;
      entry.animations = gltf.animations;
      entry.tris = countTriangles(gltf.scene);
      const probe = skeletonClone(gltf.scene);
      if (MODULAR_SURVIVORS.has(entry.name)) applyOutfit(probe, OUTFIT_PRESETS.base, entry.name === 'survivor_female');
      const { size } = frameModel(thumbCam, probe, true, 1, thumbYawFor(entry.cat));
      entry.size = size;
      loaded.set(entry.name, entry);
    } catch (err) {
      entry.error = String(err);
    }
  }));
}

function renderThumb(entry, canvas) {
  const clone = skeletonClone(entry.scene);
  if (MODULAR_SURVIVORS.has(entry.name)) applyOutfit(clone, OUTFIT_PRESETS.base, entry.name === 'survivor_female');
  const yaw = thumbYawFor(entry.cat);
  thumbScene.add(clone);
  orientStageLights(thumbScene, yaw);
  frameModel(thumbCam, clone, true, 1, yaw);
  thumbRenderer.setClearColor(0x000000, 0);
  thumbRenderer.render(thumbScene, thumbCam);
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(thumbRenderer.domElement, 0, 0, canvas.width, canvas.height);
  thumbScene.remove(clone);
}

let activeCat = 'all';
let searchTerm = '';

function buildGrid() {
  grid.innerHTML = '';
  let shown = 0;
  for (const entry of allModels) {
    if (activeCat !== 'all' && entry.cat !== activeCat) continue;
    if (searchTerm && !entry.name.includes(searchTerm)) continue;
    if (entry.error || !entry.size) continue;
    shown++;
    const card = document.createElement('button');
    card.className = 'card';
    const canvas = document.createElement('canvas');
    canvas.width = 256; canvas.height = 256;
    const name = document.createElement('span');
    name.className = 'name';
    name.textContent = entry.name;
    const meta = document.createElement('span');
    meta.className = 'meta';
    const dims = entry.size;
    const animTag = entry.animations.length ? ` · ${entry.animations.length} anims` : '';
    meta.textContent = `${CAT_LABEL[entry.cat]} · ${entry.tris} tris · ${dims.x.toFixed(1)}×${dims.y.toFixed(1)}×${dims.z.toFixed(1)} m${animTag}`;
    card.append(canvas, name, meta);
    card.addEventListener('click', () => openViewer(entry));
    grid.appendChild(card);
    renderThumb(entry, canvas);
  }
  countEl.textContent = `${shown} de ${allModels.length} modelos · ${loaded.size} carregados`;
  loading.style.display = 'none';
}

// --- Visualizador com rotação e animações ---
let viewEntry = null;
let viewMixer = null;
let viewAction = null;
let viewModel = null;
let viewYaw = 0;
let viewDragging = false;
let viewLastX = 0;

const viewRenderer = new THREE.WebGLRenderer({ canvas: viewerCanvas, antialias: true });
viewRenderer.setPixelRatio(Math.min(devicePixelRatio, 2));
viewRenderer.outputColorSpace = THREE.SRGBColorSpace;
const viewScene = makeStage(viewRenderer);
const viewCam = new THREE.PerspectiveCamera(35, viewerCanvas.width / viewerCanvas.height, 0.01, 1000);

function openViewer(entry) {
  viewEntry = entry;
  viewer.classList.add('open');
  viewerName.textContent = entry.name;
  viewerCat.textContent = CAT_LABEL[entry.cat];
  viewerInfo.textContent = `${entry.tris} triângulos · ${entry.size.x.toFixed(2)}×${entry.size.y.toFixed(2)}×${entry.size.z.toFixed(2)} m` +
    (entry.animations.length ? ` · animações: ${entry.animations.map(a => `${a.name} (${a.duration.toFixed(2)}s)`).join(', ')}` : ' · sem animações');

  if (viewModel) viewScene.remove(viewModel);
  if (viewMixer) viewMixer.stopAllAction();
  viewMixer = null;
  viewAction = null;
  viewModel = skeletonClone(entry.scene);
  viewScene.add(viewModel);
  // Abrir sempre de frente conforme a convenção da categoria
  viewYaw = WORLD_FRONT_NEG_Z.has(entry.cat) ? Math.PI : 0;
  viewModel.rotation.y = viewYaw;
  orientStageLights(viewScene, Math.PI / 4);
  frameModel(viewCam, viewModel, false, viewerCanvas.width / viewerCanvas.height, Math.PI / 4);

  setupViewerControls(entry, viewModel);

  viewerAnims.innerHTML = '';
  if (entry.animations.length) {
    viewMixer = new THREE.AnimationMixer(viewModel);
    for (const clip of entry.animations) {
      const btn = document.createElement('button');
      btn.textContent = clip.name;
      btn.addEventListener('click', () => {
        viewerAnims.querySelectorAll('button').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        if (viewAction) viewAction.stop();
        viewAction = viewMixer.clipAction(clip);
        viewAction.reset().play();
      });
      viewerAnims.appendChild(btn);
    }
    // Começa na Idle se existir, senão na primeira
    const first = entry.animations.find(c => c.name === 'Idle') ?? entry.animations[0];
    const btn = [...viewerAnims.querySelectorAll('button')].find(b => b.textContent === first.name);
    btn?.click();
  }
}

function applyBuildingCutaway(root, enabled) {
  root.traverse(obj => {
    if (obj.name.startsWith('roof')) {
      obj.visible = !enabled;
      return;
    }
    if (!obj.isMesh) return;
    let isExtWall = false;
    for (let cur = obj; cur; cur = cur.parent) {
      if (cur.name.startsWith('wall_ext_')) { isExtWall = true; break; }
    }
    if (!isExtWall) return;
    if (!obj.userData.__cutawayMats) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      const cloned = mats.map(m => {
        const c = m.clone();
        c.userData.__orig = {
          transparent: m.transparent,
          opacity: m.opacity,
          depthWrite: m.depthWrite,
        };
        return c;
      });
      obj.userData.__cutawayMats = cloned;
      obj.material = Array.isArray(obj.material) ? cloned : cloned[0];
    }
    for (const mat of obj.userData.__cutawayMats) {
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

function makeToggle(labelText, checked, onChange) {
  const label = document.createElement('label');
  label.className = 'ctrl-toggle';
  const input = document.createElement('input');
  input.type = 'checkbox';
  input.checked = checked;
  input.addEventListener('change', () => onChange(input.checked));
  label.append(input, document.createTextNode(labelText));
  return { label, input };
}

function makeStageButtons(levels, initial, onSelect) {
  const group = document.createElement('div');
  group.className = 'btn-group';
  const buttons = [];
  for (const lvl of levels) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = lvl.label;
    btn.dataset.stage = String(lvl.value);
    if (lvl.value === initial) btn.classList.add('active');
    btn.addEventListener('click', () => {
      for (const b of buttons) b.classList.toggle('active', b === btn);
      onSelect(lvl.value);
    });
    buttons.push(btn);
    group.appendChild(btn);
  }
  return { group, buttons };
}

function setNodePrefixVisible(root, check) {
  root.traverse(obj => {
    if (!obj.name) return;
    const vis = check(obj.name);
    if (vis !== undefined) obj.visible = vis;
  });
}

function setupViewerControls(entry, model) {
  viewerControls.innerHTML = '';

  if (MODULAR_SURVIVORS.has(entry.name)) {
    let state = cloneOutfitState(OUTFIT_PRESETS.base);
    const wrap = document.createElement('div');
    wrap.className = 'provador';

    const presetRow = document.createElement('div');
    presetRow.className = 'provador-row';
    const presetLabel = document.createElement('span');
    presetLabel.className = 'ctrl-label';
    presetLabel.textContent = 'Provador:';

    const presetButtons = new Map();
    const presetGroup = document.createElement('div');
    presetGroup.className = 'btn-group';

    const selects = {};
    const waistInputs = {};

    const syncControls = (activePresetKey = null) => {
      for (const [k, b] of presetButtons) {
        b.classList.toggle('active', k === activePresetKey);
      }
      for (const [key, sel] of Object.entries(selects)) {
        sel.value = state[key];
      }
      for (const [wName, input] of Object.entries(waistInputs)) {
        input.checked = state.waist.includes(wName);
      }
      applyOutfit(model, state, entry.name === 'survivor_female');
    };

    for (const [key, preset] of Object.entries(OUTFIT_PRESETS)) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = preset.label;
      btn.dataset.preset = key;
      btn.addEventListener('click', () => {
        state = cloneOutfitState(preset);
        syncControls(key);
      });
      presetButtons.set(key, btn);
      presetGroup.appendChild(btn);
    }
    presetRow.append(presetLabel, presetGroup);

    const gridEl = document.createElement('div');
    gridEl.className = 'provador-grid';

    const slots = [
      ['head', 'Cabeça', [
        ['none', 'Nenhum'],
        ['head_beanie', 'Gorro'],
        ['head_cap', 'Boné'],
        ['head_hat', 'Chapéu'],
      ]],
      ['face', 'Rosto', [
        ['none', 'Nenhum'],
        ['face_sunglasses', 'Óculos'],
        ['face_mask', 'Balaclava'],
        ['both', 'Ambos'],
      ]],
      ['top', 'Tronco', [
        ['none', 'Nenhum'],
        ['top_tshirt', 'T-shirt'],
        ['top_jacket', 'Casaco'],
        ['top_coat', 'Sobretudo'],
      ]],
      ['vest', 'Colete', [
        ['none', 'Nenhum'],
        ['vest_rig', 'Rig'],
        ['vest_armor', 'Tático'],
      ]],
      ['pants', 'Pernas', [
        ['none', 'Nenhum'],
        ['pants_jeans', 'Jeans'],
        ['pants_police', 'Polícia'],
      ]],
      ['shoes', 'Pés', [
        ['none', 'Nenhum'],
        ['shoes_sneakers', 'Ténis'],
        ['shoes_boots', 'Botas'],
      ]],
      ['bag', 'Costas', [
        ['none', 'Nenhum'],
        ['bag_small', 'Pequena'],
        ['bag_medium', 'Média'],
        ['bag_large', 'Grande'],
      ]],
    ];

    for (const [key, labelText, options] of slots) {
      const field = document.createElement('label');
      field.className = 'provador-field';
      const title = document.createElement('span');
      title.textContent = labelText;
      const sel = document.createElement('select');
      sel.dataset.slot = key;
      for (const [val, txt] of options) {
        const opt = document.createElement('option');
        opt.value = val;
        opt.textContent = txt;
        sel.appendChild(opt);
      }
      sel.addEventListener('change', () => {
        state[key] = sel.value;
        syncControls(null);
      });
      selects[key] = sel;
      field.append(title, sel);
      gridEl.appendChild(field);
    }

    const waistRow = document.createElement('div');
    waistRow.className = 'provador-waist';
    const waistLbl = document.createElement('span');
    waistLbl.className = 'ctrl-label';
    waistLbl.textContent = 'Cintura:';
    waistRow.appendChild(waistLbl);

    for (const [wName, wText] of [
      ['waist_belt', 'Cinto'],
      ['waist_pouch', 'Bolsa'],
      ['waist_holster', 'Coldre'],
    ]) {
      const { label: cbLabel, input } = makeToggle(wText, false, checked => {
        if (checked) {
          if (!state.waist.includes(wName)) state.waist.push(wName);
        } else {
          state.waist = state.waist.filter(w => w !== wName);
        }
        syncControls(null);
      });
      input.dataset.waist = wName;
      waistInputs[wName] = input;
      waistRow.appendChild(cbLabel);
    }

    wrap.append(presetRow, gridEl, waistRow);
    viewerControls.appendChild(wrap);
    viewerControls.hidden = false;
    syncControls('base');
    return;
  }

  if (entry.cat === 'edificios') {
    const label = document.createElement('span');
    label.className = 'ctrl-label';
    label.textContent = 'Visualização:';
    const { label: toggle } = makeToggle('Cutaway transparente (telhado oculto + paredes a 24%)', false, on => {
      applyBuildingCutaway(model, on);
    });
    viewerControls.append(label, toggle);
    viewerControls.hidden = false;
    return;
  }

  if (entry.name === 'gpu_rig') {
    let gpuCount = 9;
    let coolingOn = true;
    const applyGpu = () => {
      setNodePrefixVisible(model, name => {
        const m = /^slot_gpu_0([1-9])$/.exec(name);
        if (m) return Number(m[1]) <= gpuCount;
        if (name === 'upgrade_cooling_fans') return coolingOn;
        return undefined;
      });
    };

    const lbl = document.createElement('span');
    lbl.className = 'ctrl-label';
    lbl.textContent = 'GPUs:';
    const out = document.createElement('output');
    out.textContent = `${gpuCount}/9`;
    const slider = document.createElement('input');
    slider.type = 'range';
    slider.min = '0';
    slider.max = '9';
    slider.value = String(gpuCount);
    slider.setAttribute('aria-label', 'Número de GPUs instaladas');

    const { group, buttons } = makeStageButtons(
      Array.from({ length: 10 }, (_, i) => ({ value: i, label: String(i) })),
      gpuCount,
      val => {
        gpuCount = val;
        slider.value = String(val);
        out.textContent = `${val}/9`;
        applyGpu();
      },
    );

    slider.addEventListener('input', () => {
      gpuCount = Number(slider.value);
      out.textContent = `${gpuCount}/9`;
      for (const b of buttons) b.classList.toggle('active', Number(b.dataset.stage) === gpuCount);
      applyGpu();
    });

    const { label: coolingToggle } = makeToggle('Arrefecimento', coolingOn, on => {
      coolingOn = on;
      applyGpu();
    });

    viewerControls.append(lbl, slider, out, group, coolingToggle);
    viewerControls.hidden = false;
    applyGpu();
    return;
  }

  if (entry.name === 'drug_lab') {
    const apply = lvl => {
      setNodePrefixVisible(model, name => {
        if (name.startsWith('stage_01')) return lvl >= 1;
        if (name.startsWith('stage_02')) return lvl >= 2;
        if (name.startsWith('stage_03')) return lvl >= 3;
        if (name.startsWith('stage_04')) return lvl >= 4;
        return undefined;
      });
    };
    const lbl = document.createElement('span');
    lbl.className = 'ctrl-label';
    lbl.textContent = 'Estágio:';
    const { group } = makeStageButtons([
      { value: 0, label: 'Base' },
      { value: 1, label: 'Nível 1' },
      { value: 2, label: 'Nível 2' },
      { value: 3, label: 'Nível 3' },
      { value: 4, label: 'Nível 4' },
    ], 4, apply);
    viewerControls.append(lbl, group);
    viewerControls.hidden = false;
    apply(4);
    return;
  }

  if (entry.name === 'garden_plot') {
    const apply = lvl => {
      setNodePrefixVisible(model, name => {
        if (name.startsWith('stage_01')) return lvl >= 1;
        if (name.startsWith('stage_02')) return lvl >= 2;
        if (name.startsWith('stage_03')) return lvl >= 3;
        return undefined;
      });
    };
    const lbl = document.createElement('span');
    lbl.className = 'ctrl-label';
    lbl.textContent = 'Estágio:';
    const { group } = makeStageButtons([
      { value: 0, label: 'Base' },
      { value: 1, label: 'Nível 1' },
      { value: 2, label: 'Nível 2' },
      { value: 3, label: 'Nível 3' },
    ], 3, apply);
    viewerControls.append(lbl, group);
    viewerControls.hidden = false;
    apply(3);
    return;
  }

  if (entry.name === 'grow_table') {
    let plants = 4;
    let lightsOn = true;
    const apply = () => {
      setNodePrefixVisible(model, name => {
        const slot = /^slot_plant_0([1-4])$/.exec(name);
        if (slot) return Number(slot[1]) <= plants;
        if (name === 'upgrade_uv_lights') return lightsOn;
        return undefined;
      });
    };
    const label = document.createElement('span');
    label.className = 'ctrl-label';
    label.textContent = 'Vasos:';
    const { group } = makeStageButtons(
      Array.from({ length: 5 }, (_, value) => ({ value, label: String(value) })),
      plants,
      value => { plants = value; apply(); },
    );
    const { label: lightsToggle } = makeToggle('Iluminação UV', lightsOn, on => {
      lightsOn = on;
      apply();
    });
    viewerControls.append(label, group, lightsToggle);
    viewerControls.hidden = false;
    apply();
    return;
  }

  if (entry.name === 'workbench' || entry.name === 'cargo_workbench') {
    const apply = lvl => {
      setNodePrefixVisible(model, name => {
        if (name.startsWith('upgrade_01')) return lvl >= 1;
        if (name.startsWith('upgrade_02')) return lvl >= 2;
        if (name.startsWith('upgrade_03')) return lvl >= 3;
        return undefined;
      });
    };
    const lbl = document.createElement('span');
    lbl.className = 'ctrl-label';
    lbl.textContent = 'Estágio:';
    const labels = entry.name === 'cargo_workbench'
      ? ['Base', 'Torno', 'Serra', 'Ferramentas de fechaduras']
      : ['Base', 'Nível 1', 'Nível 2', 'Nível 3'];
    const { group } = makeStageButtons(labels.map((label, value) => ({ value, label })), 3, apply);
    viewerControls.append(lbl, group);
    viewerControls.hidden = false;
    apply(3);
    return;
  }

  if (entry.name === 'water_collector') {
    let waterLvl = 3;
    let filterOn = true;
    const apply = () => {
      setNodePrefixVisible(model, name => {
        if (name.startsWith('level_01')) return waterLvl >= 1;
        if (name.startsWith('level_02')) return waterLvl >= 2;
        if (name.startsWith('level_03')) return waterLvl >= 3;
        if (name === 'upgrade_filter_carbon') return filterOn;
        return undefined;
      });
    };
    const lbl = document.createElement('span');
    lbl.className = 'ctrl-label';
    lbl.textContent = 'Água:';
    const { group } = makeStageButtons([
      { value: 0, label: 'Base' },
      { value: 1, label: 'Nível 1' },
      { value: 2, label: 'Nível 2' },
      { value: 3, label: 'Nível 3' },
    ], waterLvl, val => { waterLvl = val; apply(); });
    const { label: filterToggle } = makeToggle('Filtro', filterOn, on => {
      filterOn = on;
      apply();
    });
    viewerControls.append(lbl, group, filterToggle);
    viewerControls.hidden = false;
    apply();
    return;
  }

  viewerControls.hidden = true;
}

document.getElementById('viewer-close').addEventListener('click', () => viewer.classList.remove('open'));
viewer.addEventListener('click', e => { if (e.target === viewer) viewer.classList.remove('open'); });
addEventListener('keydown', e => { if (e.key === 'Escape') viewer.classList.remove('open'); });

viewerCanvas.addEventListener('pointerdown', e => { viewDragging = true; viewLastX = e.clientX; viewerCanvas.setPointerCapture(e.pointerId); });
viewerCanvas.addEventListener('pointerup', () => { viewDragging = false; });
viewerCanvas.addEventListener('pointermove', e => {
  if (!viewDragging) return;
  viewYaw += (e.clientX - viewLastX) * 0.01;
  viewLastX = e.clientX;
});

let lastT = performance.now();
function animate(now) {
  requestAnimationFrame(animate);
  const dt = Math.min(0.1, (now - lastT) / 1000);
  lastT = now;
  if (!viewer.classList.contains('open') || !viewModel) return;
  if (!viewDragging) viewYaw += dt * 0.6;
  viewModel.rotation.y = viewYaw;
  if (viewMixer) viewMixer.update(dt);
  viewRenderer.setSize(viewerCanvas.clientWidth, viewerCanvas.clientHeight, false);
  frameModel(viewCam, viewModel, false, viewerCanvas.width / viewerCanvas.height);
  viewRenderer.render(viewScene, viewCam);
}

document.querySelectorAll('#filters button[data-cat]').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#filters button[data-cat]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    activeCat = btn.dataset.cat;
    buildGrid();
  });
});
document.getElementById('search').addEventListener('input', e => {
  searchTerm = e.target.value.trim().toLowerCase();
  buildGrid();
});

loadAll().then(() => {
  buildGrid();
  requestAnimationFrame(animate);
  // Acesso direto: #nome abre o modelo
  const hash = location.hash.replace('#', '');
  if (hash && loaded.has(hash)) openViewer(loaded.get(hash));
});
