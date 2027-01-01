import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

/**
 * Merges visible static meshes under `root` by material to cut draw calls.
 * Geometry is baked into `root` space and the original meshes are removed.
 * Returns the new merged meshes (empty when nothing could be merged).
 */
export function mergeStaticMeshes(
  root: THREE.Object3D,
  meshes: readonly THREE.Mesh[],
  name = 'merged',
): THREE.Mesh[] {
  if (meshes.length < 2) return [...meshes];
  root.updateMatrixWorld(true);
  const rootInverse = new THREE.Matrix4().copy(root.matrixWorld).invert();
  const buckets = new Map<THREE.Material, THREE.Mesh[]>();
  for (const mesh of meshes) {
    if (Array.isArray(mesh.material) || mesh instanceof THREE.SkinnedMesh || !mesh.visible) continue;
    let hidden = false;
    for (let current = mesh.parent; current && current !== root; current = current.parent) {
      if (!current.visible) { hidden = true; break; }
    }
    if (hidden) continue;
    const material = mesh.material as THREE.Material;
    const list = buckets.get(material);
    if (list) list.push(mesh);
    else buckets.set(material, [mesh]);
  }
  const added: THREE.Mesh[] = [];
  const removed = new Set<THREE.Mesh>();
  const relative = new THREE.Matrix4();
  for (const [material, group] of buckets) {
    if (group.length < 2) continue;
    const geometries: THREE.BufferGeometry[] = [];
    const signatures = new Set<string>();
    for (const mesh of group) {
      const geometry = mesh.geometry.clone();
      relative.multiplyMatrices(rootInverse, mesh.matrixWorld);
      geometry.applyMatrix4(relative);
      if (!geometry.index) {
        const count = geometry.attributes.position.count;
        const index = new Uint32Array(count);
        for (let i = 0; i < count; i++) index[i] = i;
        geometry.setIndex(new THREE.BufferAttribute(index, 1));
      }
      // mergeGeometries needs matching attribute sets and index types.
      signatures.add(Object.keys(geometry.attributes).sort().join(','));
      geometries.push(geometry);
    }
    const indexed = geometries.every(g => g.index);
    const merged = signatures.size === 1 && indexed ? mergeGeometries(geometries, false) : null;
    for (const geometry of geometries) geometry.dispose();
    if (!merged) continue;
    merged.computeBoundingBox?.();
    merged.computeBoundingSphere();
    const combined = new THREE.Mesh(merged, material);
    combined.name = `${name}:${(material as THREE.Material).name || 'material'}`;
    combined.matrixAutoUpdate = false;
    combined.updateMatrix();
    root.add(combined);
    for (const mesh of group) {
      mesh.removeFromParent();
      removed.add(mesh);
    }
    added.push(combined);
  }
  return [...added, ...meshes.filter(mesh => !removed.has(mesh))];
}

/** Merges every visible static mesh under `root` by material, skipping `keep` matches. */
export function mergeStaticGroup(
  root: THREE.Object3D,
  keep?: (mesh: THREE.Mesh) => boolean,
): THREE.Mesh[] {
  const meshes: THREE.Mesh[] = [];
  const visit = (node: THREE.Object3D) => {
    if (!node.visible) return;
    if (node instanceof THREE.Mesh && !(node instanceof THREE.SkinnedMesh)) {
      if (keep?.(node)) return; // Keep the node and its whole subtree intact.
      if (node !== root) meshes.push(node);
    }
    for (const child of node.children) visit(child);
  };
  visit(root);
  return mergeStaticMeshes(root, meshes, root.name || 'group');
}
