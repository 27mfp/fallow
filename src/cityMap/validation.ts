import type { Aabb, CityFootprint, CityRoad } from './types';
import { CITY_HALF, CITY_RAIL, CITY_ROADS } from './types';
import { CITY_TRAIN } from './data';

function toAabb(footprint: CityFootprint): Aabb {
  const { x, z, ry, halfW, halfD, localCenterX = 0, localCenterZ = 0 } = footprint;
  const cos = Math.cos(ry), sin = Math.sin(ry);
  const centerX = x + localCenterX * cos + localCenterZ * sin;
  const centerZ = z - localCenterX * sin + localCenterZ * cos;
  const extentX = halfW * Math.abs(cos) + halfD * Math.abs(sin);
  const extentZ = halfW * Math.abs(sin) + halfD * Math.abs(cos);
  return {
    minX: centerX - extentX, maxX: centerX + extentX,
    minZ: centerZ - extentZ, maxZ: centerZ + extentZ,
  };
}

// A mesma tolerância de contacto do layout rural.
const CONTACT_PAD = 0.02;

function overlaps(a: Aabb, b: Aabb) {
  return a.minX < b.maxX - CONTACT_PAD && a.maxX > b.minX + CONTACT_PAD &&
    a.minZ < b.maxZ - CONTACT_PAD && a.maxZ > b.minZ + CONTACT_PAD;
}

function contains(outer: Aabb, inner: Aabb) {
  return inner.minX >= outer.minX && inner.maxX <= outer.maxX &&
    inner.minZ >= outer.minZ && inner.maxZ <= outer.maxZ;
}

const CITY_BOUNDS: Aabb = { minX: -CITY_HALF, maxX: CITY_HALF, minZ: -CITY_HALF, maxZ: CITY_HALF };

function carriageway(road: CityRoad): Aabb {
  const x = road.axis === 'z' ? road.sidewalkWidth : 0;
  const z = road.axis === 'x' ? road.sidewalkWidth : 0;
  return { minX: road.minX + x, maxX: road.maxX - x, minZ: road.minZ + z, maxZ: road.maxZ - z };
}

// Usa o id da instância como label; identifica o vagão que ocupa a linha férrea.
export function validateCityLayout(footprints: readonly CityFootprint[]): string[] {
  const issues: string[] = [];
  const placed = footprints.map(footprint => ({ footprint, box: toAabb(footprint) }));

  for (const { footprint, box } of placed) {
    const { label, kind } = footprint;
    if (!contains(CITY_BOUNDS, box)) issues.push(`${label} fora dos limites da cidade`);

    if (kind === 'vehicle' && label === CITY_TRAIN.id) {
      if (!contains(CITY_RAIL, box)) issues.push(`${label} fora do corredor da linha férrea`);
    } else if (overlaps(box, CITY_RAIL)) {
      issues.push(`${label} sobrepõe-se à linha férrea`);
    }

    for (const road of CITY_ROADS) {
      if (!overlaps(box, road)) continue;
      if (kind === 'vehicle' && road.axis !== 'intersection' && contains(carriageway(road), box)) continue;
      issues.push(`${label} sobrepõe-se a ${road.name}`);
    }
  }

  for (let i = 0; i < placed.length; i++) {
    for (let j = i + 1; j < placed.length; j++) {
      const a = placed[i], b = placed[j];
      if (overlaps(a.box, b.box)) {
        issues.push(`${a.footprint.label} sobrepõe-se a ${b.footprint.label}`);
      }
    }
  }
  return issues;
}
