import type { Object3D, Vector3 } from 'three';
import { render } from '../scene';
import type { Building, CutawayState } from './types';
import { blocksView, contains } from './geometry';

const baseScales = new WeakMap<Object3D, Vector3>();
const revealVersions = new WeakMap<Object3D, number>();
const revealed = new WeakSet<Object3D>();

/** Small pop when gated furniture first appears after a door unlocks. */
function revealNode(node: Object3D) {
  if (typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const base = baseScales.get(node) ?? node.scale.clone();
  baseScales.set(node, base);
  const version = (revealVersions.get(node) ?? 0) + 1;
  revealVersions.set(node, version);
  node.scale.copy(base).multiplyScalar(0.86);
  const start = performance.now();
  const duration = 240;
  const tick = (now: number) => {
    if (revealVersions.get(node) !== version) return;
    const t = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - t, 3);
    node.scale.copy(base).multiplyScalar(0.86 + 0.14 * eased);
    render();
    if (t < 1) requestAnimationFrame(tick);
    else {
      node.scale.copy(base);
      revealVersions.delete(node);
    }
  };
  requestAnimationFrame(tick);
}

function updateFurniture(b: Building) {
  for (const piece of b.furniture) {
    let visible = b.inside;
    if (visible && b.gates.length) {
      for (const gate of b.gates) {
        if (gate.node === piece && gate.requires.some(door => door.locked)) {
          visible = false;
          break;
        }
      }
    }
    if (piece.visible === visible) continue;
    const appearing = visible && b.inside && b.gates.some(gate => gate.node === piece) && !revealed.has(piece);
    piece.visible = visible;
    if (appearing) {
      revealed.add(piece);
      revealNode(piece);
    }
  }
}

export function updateCutaway(buildings: Building[], px: number, pz: number) {
      for (const b of buildings) {
        const inside = contains(b, px, pz, 0.04);
        const insideChanged = inside !== b.inside;
        if (insideChanged) b.inside = inside;
        if (insideChanged || (inside && b.gates.length)) updateFurniture(b);
        // If the building is between the player and the camera, the line of sight rises
        // with the isometric pitch: it only hides while the wall/roof crosses it.
        // Each roof uses its own footprint (eaves/canopies included).
        const eyeY = b.floor + 1;
        const wallBlocks = !inside && blocksView(b, b.wallTop, px, pz, eyeY);
        let anyRoofBlocks = false;
        for (const roof of b.roofs) {
          roof.occluding = !inside && blocksView(roof.footprint, roof.top, px, pz, eyeY);
          if (roof.occluding) anyRoofBlocks = true;
        }
        const occluding = wallBlocks || anyRoofBlocks;
        b.occluding = occluding;
        const opened = inside || occluding || b.roofs.some(roof =>
          roof.opensBuilding && contains(roof.footprint, px, pz, 0.02));
        if (opened !== b.opened) {
          b.opened = opened;
          for (const wall of b.walls) {
            wall.material.opacity = opened ? wall.opacity * 0.18 : wall.opacity;
            wall.material.transparent = opened || wall.transparent;
            wall.material.depthWrite = !opened && wall.depthWrite;
            wall.material.needsUpdate = true;
          }
        }
        for (const roof of b.roofs) {
          // Each roof hides by its own footprint, including eaves
          // and canopies. Under the station canopy the main roof also opens;
          // independent roofs stay visible when they are not overhead.
          const under = contains(roof.footprint, px, pz, 0.02);
          const hidden = under || (opened && !roof.external) || roof.occluding;
          if (hidden === roof.hidden) continue;
          roof.hidden = hidden;
          roof.nodes.forEach((node, index) => {
            node.visible = hidden ? false : roof.originalVisible[index];
          });
        }
      }
}

export function cutawayState(buildings: Building[]): CutawayState[] {
  return buildings.map(b => ({
      label: b.label,
      inside: b.inside,
      occluding: b.occluding,
      roofs: b.roofs.map(roof => ({
        label: roof.label, nodes: roof.nodes.map(node => node.name), hidden: roof.hidden,
      })),
      walls: b.walls.map(wall => ({
        opacity: wall.material.opacity, transparent: wall.material.transparent, depthWrite: wall.material.depthWrite,
      })),
      furniture: b.furniture.map(piece => piece.visible),
      furnitureNames: b.furniture.map(piece => piece.name),
  }));
}
