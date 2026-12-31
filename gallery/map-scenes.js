import * as THREE from 'three';
import { instantiate, loadModels } from './models.js';
import {
  CITY_HALF, CITY_ROADS, CITY_RAIL, CITY_RAIL_Z, CITY_BUILDINGS, CITY_VEHICLES, CITY_PROPS,
  buildWorld, Stations, ruralScene, WORLD_HALF,
} from './showcase-bundle.js';

function floor(group, bounds, height, color) {
  const { minX, maxX, minZ, maxZ } = bounds;
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(maxX - minX, maxZ - minZ),
    new THREE.MeshLambertMaterial({ color }),
  );
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.set((minX + maxX) / 2, height, (minZ + maxZ) / 2);
  group.add(mesh);
}

export async function makeCity() {
  const group = new THREE.Group();
  const half = CITY_HALF;
  floor(group, { minX: -half, maxX: half, minZ: -half, maxZ: half }, 0, 0x5d6654);
  for (const road of CITY_ROADS) {
    floor(group, road, 0.01, 0x858580);
    const lane = { ...road };
    if (road.axis === 'x') {
      lane.minZ += road.sidewalkWidth;
      lane.maxZ -= road.sidewalkWidth;
    } else {
      lane.minX += road.sidewalkWidth;
      lane.maxX -= road.sidewalkWidth;
    }
    floor(group, lane, 0.02, 0x3c3f43);
    if (road.axis !== 'intersection') {
      const alongX = road.axis === 'x';
      const min = alongX ? lane.minX : lane.minZ;
      const max = alongX ? lane.maxX : lane.maxZ;
      for (let start = min + 1; start + 2 < max; start += 4) {
        const bounds = alongX
          ? { minX: start, maxX: start + 2, minZ: -0.07, maxZ: 0.07 }
          : { minX: -0.07, maxX: 0.07, minZ: start, maxZ: start + 2 };
        floor(group, bounds, 0.03, 0xb8b09a);
      }
    }
  }

  floor(group, CITY_RAIL, 0.01, 0x45413c);
  for (let x = -half + 1; x < half; x += 1.2) {
    floor(group, { minX: x - 0.12, maxX: x + 0.12, minZ: CITY_RAIL_Z - 1.3, maxZ: CITY_RAIL_Z + 1.3 }, 0.02, 0x312922);
  }
  for (const z of [CITY_RAIL_Z - 0.7, CITY_RAIL_Z + 0.7]) {
    floor(group, { ...CITY_RAIL, minZ: z - 0.07, maxZ: z + 0.07 }, 0.03, 0x959799);
  }

  const placements = [...CITY_BUILDINGS, ...CITY_VEHICLES, ...CITY_PROPS];
  const models = await loadModels([...new Set(placements.map(placement => placement.model))]);
  const footprints = [];
  for (const { id, model, x, z, ry } of placements) {
    const object = instantiate(models.get(model));
    if (CITY_BUILDINGS.some(building => building.id === id)) {
      const size = new THREE.Box3().setFromObject(object).getSize(new THREE.Vector3());
      footprints.push({ x, z, ry, halfW: size.x / 2, halfD: size.z / 2, id, label: model });
    }
    object.position.set(x, 0, z);
    object.rotation.y = ry;
    group.add(object);
  }
  return {
    group, footprints, half, roads: CITY_ROADS, rail: CITY_RAIL,
    lamps: CITY_PROPS.filter(prop => prop.model === 'lamp_post'),
  };
}

export async function makeRural() {
  const { footprints } = await buildWorld(new Stations(null));
  const group = new THREE.Group();
  group.add(...ruralScene.children.slice());
  // As superfícies compridas do mundo rural definem as estradas e os carris da planta.
  const roads = [];
  const rails = [];
  for (const mesh of group.children) {
    const dimensions = mesh.geometry?.parameters;
    if (!dimensions || mesh.geometry.type !== 'BoxGeometry') continue;
    const { width, depth } = dimensions;
    if (Math.max(width, depth) !== WORLD_HALF * 2) continue;
    const { x, z } = mesh.position;
    const bounds = { minX: x - width / 2, maxX: x + width / 2, minZ: z - depth / 2, maxZ: z + depth / 2 };
    if (Math.min(width, depth) === 7) roads.push(bounds);
    if (depth < 1) rails.push(bounds);
  }
  const rail = rails.length ? {
    minX: rails[0].minX, maxX: rails[0].maxX,
    minZ: Math.min(...rails.map(bounds => bounds.minZ)) - 0.6,
    maxZ: Math.max(...rails.map(bounds => bounds.maxZ)) + 0.6,
  } : null;
  return {
    group, half: WORLD_HALF, roads, rail,
    footprints: footprints.filter(footprint => footprint.kind === 'building'),
    lamps: footprints.filter(footprint => footprint.label === 'lamp_post'),
  };
}
