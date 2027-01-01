import type { RectCollider } from '../collision';
import { WORLD_HALF, type Footprint } from './types';

// --- Layout check: overlaps and bounds ---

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

// Separating axes of the two oriented rectangles.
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

export function validateLayout(
  footprints: Footprint[], opts: { half?: number; railZ?: number } = {},
): string[] {
  const half = opts.half ?? WORLD_HALF;
  const railZ = opts.railZ ?? 22;
  const strips: Array<{ label: string; aabb: Aabb }> = [
    { label: 'east-west road', aabb: { minX: -half, maxX: half, minZ: -3.5, maxZ: 3.5 } },
    { label: 'north-south road', aabb: { minX: -3.5, maxX: 3.5, minZ: -half, maxZ: half } },
    { label: 'railway line', aabb: { minX: -half, maxX: half, minZ: railZ - 1.3, maxZ: railZ + 1.3 } },
  ];
  const issues: string[] = [];
  const aabbs = footprints.map(f => ({ f, box: toAabb(f) }));

  for (const { f, box } of aabbs) {
    if (box.minX < -half || box.maxX > half || box.minZ < -half || box.maxZ > half) {
      issues.push(`${f.label} outside the world bounds`);
    }
    if (f.kind === 'building') {
      for (const strip of strips) {
        if (overlaps(box, strip.aabb)) issues.push(`${f.label} overlaps ${strip.label}`);
      }
    }
  }

  for (let i = 0; i < aabbs.length; i++) {
    for (let j = i + 1; j < aabbs.length; j++) {
      const a = aabbs[i], b = aabbs[j];
      if (overlaps(a.box, b.box) && rectsOverlap(a.f, b.f)) {
        issues.push(`${a.f.label} overlaps ${b.f.label}`);
      }
    }
  }
  return issues;
}
