import type { RectCollider } from '../collision';
import { WORLD_HALF, type Footprint } from './types';

// --- Verificação de layout: sobreposições e limites ---

interface Aabb {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

function toAabb(f: Footprint): Aabb {
  const cos = Math.cos(f.ry), sin = Math.sin(f.ry);
  let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
  for (const [lx, lz] of [[-f.halfW, -f.halfD], [f.halfW, -f.halfD], [-f.halfW, f.halfD], [f.halfW, f.halfD]]) {
    const x = f.x + lx * cos + lz * sin;
    const z = f.z - lx * sin + lz * cos;
    minX = Math.min(minX, x); maxX = Math.max(maxX, x);
    minZ = Math.min(minZ, z); maxZ = Math.max(maxZ, z);
  }
  return { minX, maxX, minZ, maxZ };
}

function overlaps(a: Aabb, b: Aabb, pad = 0.02) {
  return a.minX < b.maxX - pad && a.maxX > b.minX + pad && a.minZ < b.maxZ - pad && a.maxZ > b.minZ + pad;
}

// Eixos separadores dos dois retângulos orientados.
export function rectsOverlap(a: RectCollider, b: RectCollider) {
  function reachesAxis(source: RectCollider, other: RectCollider, angle: number, half: number) {
    const dx = other.x - source.x, dz = other.z - source.z;
    const distance = Math.abs(dx * Math.cos(angle) - dz * Math.sin(angle));
    const localAngle = angle - other.ry;
    const reach = other.halfW * Math.abs(Math.cos(localAngle)) + other.halfD * Math.abs(Math.sin(localAngle));
    return distance < half + reach - 0.02;
  }
  return reachesAxis(a, b, a.ry, a.halfW) && reachesAxis(a, b, a.ry + Math.PI / 2, a.halfD) &&
    reachesAxis(b, a, b.ry, b.halfW) && reachesAxis(b, a, b.ry + Math.PI / 2, b.halfD);
}

const ROAD_STRIPS: Array<{ label: string; aabb: Aabb }> = [
  { label: 'estrada E-O', aabb: { minX: -32, maxX: 32, minZ: -3.5, maxZ: 3.5 } },
  { label: 'estrada N-S', aabb: { minX: -3.5, maxX: 3.5, minZ: -32, maxZ: 32 } },
  { label: 'linha férrea', aabb: { minX: -32, maxX: 32, minZ: 20.7, maxZ: 23.3 } },
];

export function validateLayout(footprints: Footprint[]): string[] {
  const issues: string[] = [];
  const aabbs = footprints.map(f => ({ f, box: toAabb(f) }));

  for (const { f, box } of aabbs) {
    if (box.minX < -WORLD_HALF || box.maxX > WORLD_HALF || box.minZ < -WORLD_HALF || box.maxZ > WORLD_HALF) {
      issues.push(`${f.label} fora dos limites do mundo`);
    }
    if (f.kind === 'building') {
      for (const strip of ROAD_STRIPS) {
        if (overlaps(box, strip.aabb)) issues.push(`${f.label} sobrepõe-se à ${strip.label}`);
      }
    }
  }

  for (let i = 0; i < aabbs.length; i++) {
    for (let j = i + 1; j < aabbs.length; j++) {
      const a = aabbs[i], b = aabbs[j];
      if (overlaps(a.box, b.box) && rectsOverlap(a.f, b.f)) {
        issues.push(`${a.f.label} sobrepõe-se a ${b.f.label}`);
      }
    }
  }
  return issues;
}
