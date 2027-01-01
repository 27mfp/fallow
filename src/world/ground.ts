import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { scene } from '../scene';
import { RAIL_Z } from './types';

// Procedural materials for ground/road only (buildings and props come from Blender).
const MAT = {
  grass: new THREE.MeshLambertMaterial({ color: 0x5d6b4a }),
  asphalt: new THREE.MeshLambertMaterial({ color: 0x3c3f43 }),
  roadLine: new THREE.MeshBasicMaterial({ color: 0xb8b09a }),
  dirt: new THREE.MeshLambertMaterial({ color: 0x6b5a3f }),
  rail: new THREE.MeshLambertMaterial({ color: 0x4a4d50 }),
  sleeper: new THREE.MeshLambertMaterial({ color: 0x3a3129 }),
  sidewalk: new THREE.MeshLambertMaterial({ color: 0x77766c }),
  curb: new THREE.MeshLambertMaterial({ color: 0x595952 }),
};

function createBoxes() {
  const buckets = new Map<THREE.Material, THREE.BufferGeometry[]>();
  return {
    box(w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number) {
      const geometry = new THREE.BoxGeometry(w, h, d);
      geometry.translate(x, y, z);
      const list = buckets.get(mat);
      if (list) list.push(geometry);
      else buckets.set(mat, [geometry]);
    },
    finish() {
      for (const [material, geometries] of buckets) {
        const merged = mergeGeometries(geometries, false);
        for (const geometry of geometries) geometry.dispose();
        if (!merged) continue;
        merged.computeBoundingSphere();
        const mesh = new THREE.Mesh(merged, material);
        mesh.matrixAutoUpdate = false;
        scene.add(mesh);
      }
    },
  };
}

export function buildGround() {
  const { box, finish } = createBoxes();
  // 64×64 ground
  box(64, 0.2, 64, MAT.grass, 0, -0.1, 0);

  // Cross-shaped road with centre line
  box(64, 0.22, 7, MAT.asphalt, 0, 0.02, 0);
  box(7, 0.22, 64, MAT.asphalt, 0, 0.021, 0);
  for (let i = -30; i <= 30; i += 4) {
    if (Math.abs(i) < 4) continue;
    box(2, 0.23, 0.35, MAT.roadLine, i, 0.03, 0);
    box(0.35, 0.23, 2, MAT.roadLine, 0, 0.03, i);
  }
  // Packed dirt yard at the crossroads
  box(14, 0.21, 14, MAT.dirt, 0, 0.005, 0);

  // Railway line to the north (the city is on the other side of the line)
  for (let i = -31; i <= 31; i += 1.2) {
    box(0.25, 0.24, 2.6, MAT.sleeper, i, 0.025, RAIL_Z);
  }
  box(64, 0.26, 0.14, MAT.rail, 0, 0.04, RAIL_Z - 0.7);
  box(64, 0.26, 0.14, MAT.rail, 0, 0.04, RAIL_Z + 0.7);
  finish();
}

/** 88 × 88 town ground for the raid zone, with the road cross and the railway to the south. */
export function buildRaidGround() {
  const { box, finish } = createBoxes();
  box(88, 0.2, 88, MAT.grass, 0, -0.1, 0);
  box(88, 0.22, 7, MAT.asphalt, 0, 0.02, 0);
  box(7, 0.22, 88, MAT.asphalt, 0, 0.021, 0);
  for (let i = -42; i <= 42; i += 4) {
    if (Math.abs(i) < 4) continue;
    box(2, 0.23, 0.35, MAT.roadLine, i, 0.03, 0);
    box(0.35, 0.23, 2, MAT.roadLine, 0, 0.03, i);
  }
  box(14, 0.21, 14, MAT.dirt, 0, 0.005, 0);

  // Sidewalks and curbs along the cross road, leaving the central yard open.
  const walk = 1.1;
  const edge = 3.5;
  for (const side of [-1, 1]) {
    const offset = side * (edge + walk / 2);
    for (const [x0, x1] of [[-43.2, -7], [7, 43.2]] as const) {
      const length = x1 - x0;
      box(length, 0.18, walk, MAT.sidewalk, (x0 + x1) / 2, 0.03, offset);
      box(length, 0.21, 0.12, MAT.curb, (x0 + x1) / 2, 0.03, side * (edge + 0.02));
    }
    for (const [z0, z1] of [[-43.2, -7], [7, 36.4]] as const) {
      const length = z1 - z0;
      box(walk, 0.18, length, MAT.sidewalk, offset, 0.031, (z0 + z1) / 2);
      box(0.12, 0.21, length, MAT.curb, side * (edge + 0.02), 0.031, (z0 + z1) / 2);
    }
  }

  // Zebra crossings across the main road, lined up with the shop and house lots.
  for (const x of [-26, -13, 13, 26]) {
    for (let z = -3; z <= 3; z += 1) {
      box(2.2, 0.23, 0.42, MAT.roadLine, x, 0.031, z);
    }
  }
  // Short paved walks from the sidewalk to each building entrance.
  for (const [x, z0, z1] of [
    [-26, 4.6, 6.4], [26, 4.6, 6.4], [-26, -6.4, -4.6], [26, -6.4, -4.6],
    [-12, 4.6, 14.6], [12, 4.6, 14.6], [-14, -18.4, -4.6], [14, -18.4, -4.6],
  ] as const) {
    box(1.5, 0.19, Math.abs(z1 - z0), MAT.sidewalk, x, 0.032, (z0 + z1) / 2);
  }

  for (let i = -43; i <= 43; i += 1.2) {
    box(0.25, 0.24, 2.6, MAT.sleeper, i, 0.025, 39);
  }
  box(88, 0.26, 0.14, MAT.rail, 0, 0.04, 39 - 0.7);
  box(88, 0.26, 0.14, MAT.rail, 0, 0.04, 39 + 0.7);
  finish();
}
