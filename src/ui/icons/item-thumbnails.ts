import * as THREE from 'three';
import { instantiate, type ModelAsset, type Models } from '../../assets';
import { isItemId, ITEMS } from '../../items';
import { getFallbackIcon } from './item-glyphs';

// ── Thumbnails of the game models ─────────────────────────────────────────

const SIZE = 96;
const cache = new Map<string, string>();
let studio: ReturnType<typeof createStudio> | null = null;
let unavailable = false;

function createStudio() {
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
  renderer.setPixelRatio(2); // Sharp on high-density screens and in the hands card.
  renderer.setSize(SIZE, SIZE, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.setClearColor(0, 0);
  const scene = new THREE.Scene();
  // Balanced 3-point rig so dark metal, rubber and leather silhouettes separate cleanly on dark tiles.
  const key = new THREE.DirectionalLight(0xfff6e8, 4.0);
  const rim = new THREE.DirectionalLight(0xdbeaf2, 3.2);
  const fill = new THREE.DirectionalLight(0xe6ece2, 1.5);
  scene.add(new THREE.HemisphereLight(0xf5f8f7, 0x98948a, 3.5), key, key.target, rim, rim.target, fill, fill.target);
  return { renderer, scene, key, rim, fill, camera: new THREE.OrthographicCamera() };
}

/** Model bounds in the camera plane, vertex by vertex, so the framing stays tight. */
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

/** Framing exceptions. `closeUp` zooms onto the business end, and `pad` tightens narrow silhouettes. */
const FRAMING: Record<string, { direction?: [number, number, number]; closeUp?: number; pad?: number }> = {
  barbed_bat: { closeUp: 0.52, pad: 0.48 },
  wooden_bat: { pad: 0.49 },
  laptop: { direction: [0.6, 0.6, 1] },
  rifle: { direction: [-1, 0.25, -0.25], pad: 0.48 },
  shotgun: { direction: [-1, 0.25, -0.25], pad: 0.48 },
  pistol: { direction: [-1, 0.25, -0.2], pad: 0.5 },
  weapon_scope: { direction: [-0.95, 0.38, -0.35], pad: 0.49 },
  weapon_silencer: { direction: [-0.95, 0.38, -0.35], pad: 0.49 },
  flashlight: { direction: [-0.95, 0.42, -0.35], pad: 0.49 },
  battery: { direction: [-0.65, 0.65, -0.9], pad: 0.5 },
  gpu: { direction: [-0.55, 0.55, -1], pad: 0.49 },
  wrench: { pad: 0.48 },
  hammer: { pad: 0.48 },
  steel_pipe: { pad: 0.48 },
};

function renderModel(asset: ModelAsset, id: string) {
  studio ??= createStudio();
  const { renderer, scene, camera, key, rim, fill } = studio;
  const model = instantiate(asset);
  scene.add(model);
  model.updateMatrixWorld(true);
  try {
    const box = new THREE.Box3().setFromObject(model);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    // The front of the models is -Z. Long pieces along Z, like weapons, are seen from the side.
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
    const pad = framing.pad ?? 0.51;
    const half = Math.max(bounds.max.x - bounds.min.x, bounds.max.y - bounds.min.y) * pad * closeUp;
    const x = closeUp < 1 ? bounds.max.x - half * 0.95 : (bounds.min.x + bounds.max.x) / 2;
    const y = closeUp < 1 ? bounds.max.y - half * 0.95 : (bounds.min.y + bounds.max.y) / 2;
    Object.assign(camera, { left: x - half, right: x + half, top: y + half, bottom: y - half, near: 0.01, far: distance * 2 });
    camera.updateProjectionMatrix();
    // Place lights relative to the camera direction so side-framed weapons and dark items catch crisp edge highlights.
    const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
    const up = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
    const forward = direction.clone().normalize();
    key.position.copy(center).addScaledVector(forward, 4).addScaledVector(up, 5).addScaledVector(right, -3);
    rim.position.copy(center).addScaledVector(forward, -3).addScaledVector(up, 4).addScaledVector(right, 4);
    fill.position.copy(center).addScaledVector(forward, 5).addScaledVector(up, -1).addScaledVector(right, 2);
    key.target.position.copy(center);
    rim.target.position.copy(center);
    fill.target.position.copy(center);
    renderer.render(scene, camera);
    return renderer.domElement.toDataURL('image/png');
  } finally {
    model.removeFromParent();
  }
}

/**
 * Keys share one 3D model, so each tier keeps its coloured drawing.
 * A few thin/dark items and prompt-sized props also read far more clearly as crisp SVGs at 24–32 px.
 */
const GLYPH_ONLY_IDS: ReadonlySet<string> = new Set([
  'green_key', 'purple_key', 'legendary_key',
  'radio', 'lock', 'sunglasses', 'lockpick_set',
]);

/** Cached 3D thumbnail or, without a loaded model, the item's SVG drawing. */
export function getItemIcon(id: string, models?: Models | null): string {
  if (GLYPH_ONLY_IDS.has(id)) return getFallbackIcon(id);
  const cached = cache.get(id);
  if (cached) return cached;
  const asset = models?.get(isItemId(id) ? ITEMS[id].model : id);
  if (!asset || unavailable) return getFallbackIcon(id);
  try {
    const image = renderModel(asset, id);
    cache.set(id, image);
    return image;
  } catch {
    unavailable = true; // Without a second WebGL context, the SVG drawings are used.
    return getFallbackIcon(id);
  }
}

/** Prepares thumbnails in idle time and frees the WebGL context at the end. */
export function warmIcons(ids: readonly string[], models: Models) {
  const pending = ids.filter(id => !GLYPH_ONLY_IDS.has(id) && !cache.has(id) && models.has(isItemId(id) ? ITEMS[id].model : id));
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
