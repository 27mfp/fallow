import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone as skeletonClone } from 'three/examples/jsm/utils/SkeletonUtils.js';

// O Vite inline os .glb (assetsInlineLimit alto no vite.config) para o build
// continuar a ser um único HTML.
const modelUrls = import.meta.glob('../assets/models/*.glb', {
  eager: true,
  query: '?url',
  import: 'default',
}) as Record<string, string>;

const urls = new Map<string, string>();
for (const [path, url] of Object.entries(modelUrls)) {
  const name = path.split('/').pop()!.replace(/\.glb$/, '');
  urls.set(name, url);
}

const loader = new GLTFLoader();

export interface ModelAsset {
  scene: THREE.Group;
  animations: THREE.AnimationClip[];
}

export type Models = Map<string, ModelAsset>;

export async function loadModels(names: string[]): Promise<Models> {
  const models: Models = new Map();
  await Promise.all(
    names.map(async name => {
      const url = urls.get(name);
      if (!url) throw new Error(`Modelo desconhecido: ${name}`);
      const gltf = await loader.loadAsync(url);
      models.set(name, { scene: gltf.scene, animations: gltf.animations });
    }),
  );
  return models;
}

// Cópia independente (SkeletonUtils para personagens com armature).
export function instantiate(asset: ModelAsset): THREE.Group {
  return skeletonClone(asset.scene) as THREE.Group;
}

export function modelNames(): string[] {
  return [...urls.keys()];
}
