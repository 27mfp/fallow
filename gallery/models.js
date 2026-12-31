import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { clone } from 'three/addons/utils/SkeletonUtils.js';

const loader = new GLTFLoader();
const cache = new Map();

export function loadModel(name) {
  if (!cache.has(name)) {
    const pending = loader.loadAsync(`../assets/models/${name}.glb`).catch(error => {
      cache.delete(name);
      throw error;
    });
    cache.set(name, pending);
  }
  return cache.get(name);
}

export async function loadModels(names) {
  return new Map(await Promise.all(names.map(async name => [name, await loadModel(name)])));
}

export function instantiate(asset) {
  return clone(asset.scene);
}
