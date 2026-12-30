import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { clone as skeletonClone } from 'three/addons/utils/SkeletonUtils.js';

const CATEGORIES = {
  edificios: [
    'house_a', 'house_b', 'shop_small', 'pharmacy', 'electronics_shop', 'gun_shop',
    'hospital_block', 'factory_warehouse', 'mall_entrance', 'train_station', 'farm_barn',
    'gas_station', 'hideout_shack',
  ],
  veiculos: ['car_sedan', 'car_pickup', 'car_van', 'car_wreck', 'train_wagon'],
  props: [
    'dead_tree_a', 'dead_tree_b', 'lamp_post', 'fence_segment', 'barrel', 'crate', 'dumpster',
    'bench', 'generator', 'water_collector', 'gpu_rig', 'workbench', 'garden_plot', 'radio',
    'safe', 'chest', 'loot_bag', 'street_sign',
  ],
  personagens: ['survivor', 'zombie_a', 'zombie_b', 'zombie_c', 'raider', 'trader', 'scavenger', 'boss'],
  armas: ['pistol', 'rifle', 'shotgun', 'melee_axe', 'knife'],
  itens: [
    'medkit', 'bandage', 'ammo_box', 'backpack', 'food_can', 'water_bottle', 'book', 'key',
    'gpu', 'laptop', 'crypto_coin', 'drug_plant', 'drug_pack', 'flashlight', 'battery', 'tire',
    'fuel_can', 'scrap_parts',
  ],
};

const CAT_LABEL = {
  edificios: 'Edifício', veiculos: 'Veículo', props: 'Prop', personagens: 'Personagem',
  armas: 'Arma', itens: 'Item',
};

const allModels = [];
for (const [cat, names] of Object.entries(CATEGORIES)) {
  for (const name of names) allModels.push({ name, cat });
}

const loader = new GLTFLoader();
const grid = document.getElementById('grid');
const loading = document.getElementById('loading');
const countEl = document.getElementById('count');
const viewer = document.getElementById('viewer');
const viewerCanvas = document.getElementById('viewer-canvas');
const viewerName = document.getElementById('viewer-name');
const viewerCat = document.getElementById('viewer-cat');
const viewerInfo = document.getElementById('viewer-info');
const viewerAnims = document.getElementById('viewer-anims');

// --- Renderer partilhado para miniaturas (um só contexto WebGL) ---
const thumbSize = 256;
const thumbRenderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
thumbRenderer.setSize(thumbSize, thumbSize);
thumbRenderer.setPixelRatio(1);
thumbRenderer.outputColorSpace = THREE.SRGBColorSpace;

function makeStage(renderer) {
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xdfe6ea, 0x3a3630, 1.15));
  const sun = new THREE.DirectionalLight(0xfff2dc, 1.5);
  sun.position.set(4, 8, 5);
  scene.add(sun);
  return scene;
}
const thumbScene = makeStage(thumbRenderer);
const thumbCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 1000);

function frameModel(cam, object, isOrtho, aspect) {
  const box = new THREE.Box3().setFromObject(object);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const radius = Math.max(size.x, size.y, size.z) * 0.62 || 1;
  const yaw = Math.PI / 4, pitch = 0.55;
  const dist = radius * 4;
  const dir = new THREE.Vector3(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
  cam.position.copy(center).addScaledVector(dir, dist);
  cam.lookAt(center);
  if (isOrtho) {
    cam.left = -radius * aspect;
    cam.right = radius * aspect;
    cam.top = radius;
    cam.bottom = -radius;
    cam.near = 0.01;
    cam.far = dist * 4 + radius * 4;
    cam.updateProjectionMatrix();
  } else {
    cam.aspect = aspect;
    cam.near = 0.01;
    cam.far = dist * 4 + radius * 4;
    cam.updateProjectionMatrix();
  }
  return { box, size, center };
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
      const gltf = await loader.loadAsync(`../assets/models/${entry.name}.glb`);
      entry.scene = gltf.scene;
      entry.animations = gltf.animations;
      entry.tris = countTriangles(gltf.scene);
      const probe = skeletonClone(gltf.scene);
      const { size } = frameModel(thumbCam, probe, true, 1);
      entry.size = size;
      loaded.set(entry.name, entry);
    } catch (err) {
      entry.error = String(err);
    }
  }));
}

function renderThumb(entry, canvas) {
  const clone = skeletonClone(entry.scene);
  thumbScene.add(clone);
  frameModel(thumbCam, clone, true, 1);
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
    if (entry.error) continue;
    shown++;
    const card = document.createElement('div');
    card.className = 'card';
    const canvas = document.createElement('canvas');
    canvas.width = 256; canvas.height = 256;
    const name = document.createElement('div');
    name.className = 'name';
    name.textContent = entry.name;
    const meta = document.createElement('div');
    meta.className = 'meta';
    const dims = entry.size;
    meta.textContent = `${CAT_LABEL[entry.cat]} · ${entry.tris} tris · ${dims.x.toFixed(1)}×${dims.y.toFixed(1)}×${dims.z.toFixed(1)} m`;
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
let viewYaw = 0.8;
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
  viewYaw = 0.8;
  frameModel(viewCam, viewModel, false, viewerCanvas.width / viewerCanvas.height);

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
