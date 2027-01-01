import * as THREE from 'three';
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
};

function box(w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  scene.add(m);
  return m;
}

export function buildGround() {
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
}

/** 88 × 88 town ground for the raid zone, with the road cross and the railway to the south. */
export function buildRaidGround() {
  box(88, 0.2, 88, MAT.grass, 0, -0.1, 0);
  box(88, 0.22, 7, MAT.asphalt, 0, 0.02, 0);
  box(7, 0.22, 88, MAT.asphalt, 0, 0.021, 0);
  for (let i = -42; i <= 42; i += 4) {
    if (Math.abs(i) < 4) continue;
    box(2, 0.23, 0.35, MAT.roadLine, i, 0.03, 0);
    box(0.35, 0.23, 2, MAT.roadLine, 0, 0.03, i);
  }
  box(14, 0.21, 14, MAT.dirt, 0, 0.005, 0);
  for (let i = -43; i <= 43; i += 1.2) {
    box(0.25, 0.24, 2.6, MAT.sleeper, i, 0.025, 39);
  }
  box(88, 0.26, 0.14, MAT.rail, 0, 0.04, 39 - 0.7);
  box(88, 0.26, 0.14, MAT.rail, 0, 0.04, 39 + 0.7);
}
