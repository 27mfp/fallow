import type { Building, CutawayState } from './types';
import { blocksView, contains } from './geometry';

export function updateCutaway(buildings: Building[], px: number, pz: number) {
      for (const b of buildings) {
        const inside = contains(b, px, pz, 0.04);
        if (inside !== b.inside) {
          b.inside = inside;
          for (const piece of b.furniture) piece.visible = inside;
        }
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
  }));
}
