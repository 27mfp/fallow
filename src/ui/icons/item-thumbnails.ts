import * as THREE from 'three';
import { instantiate, type ModelAsset, type Models } from '../../assets';
import { isItemId, ITEMS } from '../../items';
import { getFallbackIcon } from './item-glyphs';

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
