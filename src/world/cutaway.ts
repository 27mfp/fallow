import type { Building, CutawayState } from './types';
import { blocksView, contains } from './geometry';

export function updateCutaway(buildings: Building[], px: number, pz: number) {
      for (const b of buildings) {
        const inside = contains(b, px, pz, 0.04);
        if (inside !== b.inside) {
          b.inside = inside;
          for (const piece of b.furniture) piece.visible = inside;
        }
        // Se o edifício fica entre o jogador e a câmara, a linha de visão sobe
        // com o pitch isométrico: só oculta enquanto a parede/cobertura a cruza.
        // Cada cobertura usa a sua própria pegada (beirais/palas incluídos).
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
          // Cada cobertura esconde-se pela sua própria pegada, inclusive beirais
          // e palas. Sob a pala da estação o telhado principal também abre; as
          // coberturas independentes ficam visíveis quando não estão por cima.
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
