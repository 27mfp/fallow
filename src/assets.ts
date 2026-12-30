import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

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

export type Models = Map<string, THREE.Group>;

export async function loadModels(names: string[]): Promise<Models> {
  const models: Models = new Map();
  await Promise.all(
    names.map(async name => {
      const url = urls.get(name);
      if (!url) throw new Error(`Modelo desconhecido: ${name}`);
      const gltf = await loader.loadAsync(url);
      models.set(name, gltf.scene);
    }),
  );
  return models;
}

// Cópia independente para colocar várias instâncias do mesmo modelo.
export function cloneModel(source: THREE.Group): THREE.Group {
  const clone = source.clone(true);
  clone.traverse(o => {
    if ((o as THREE.Mesh).isMesh) {
      // Geometria partilhada; materiais partilhados para não multiplicar draws.
      (o as THREE.Mesh).castShadow = false;
      (o as THREE.Mesh).receiveShadow = false;
    }
  });
  return clone;
}

export function modelNames(): string[] {
  return [...urls.keys()];
}
