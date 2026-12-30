import * as THREE from 'three';
import { scene } from './scene';

// Mundo de teste para validar a câmara isométrica.
// Blocos cinzentos de propósito: os modelos finais vêm do Blender.

const MAT = {
  grass: new THREE.MeshLambertMaterial({ color: 0x5d6b4a }),
  asphalt: new THREE.MeshLambertMaterial({ color: 0x3c3f43 }),
  roadLine: new THREE.MeshBasicMaterial({ color: 0xb8b09a }),
  wall: new THREE.MeshLambertMaterial({ color: 0x8b8177 }),
  wallAlt: new THREE.MeshLambertMaterial({ color: 0x7a7568 }),
  roof: new THREE.MeshLambertMaterial({ color: 0x4a4038 }),
  metal: new THREE.MeshLambertMaterial({ color: 0x5c636a }),
  tire: new THREE.MeshLambertMaterial({ color: 0x1e2022 }),
  dirt: new THREE.MeshLambertMaterial({ color: 0x6b5a3f }),
  deadTree: new THREE.MeshLambertMaterial({ color: 0x4d4238 }),
  glass: new THREE.MeshLambertMaterial({ color: 0x2e3a42 }),
};

function box(w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number, ry = 0) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  m.rotation.y = ry;
  return m;
}

// Telhados ficam marcados: quando se entra num edifício escondem-se (cutaway PZ).
function markRoof(m: THREE.Mesh) {
  m.userData.cutaway = true;
  return m;
}

export const WORLD_HALF = 28;

export function buildWorld() {
  // Chão 56×56
  const ground = box(56, 0.2, 56, MAT.grass, 0, -0.1, 0);
  scene.add(ground);

  // Estrada em cruz (asfalto) com linha central
  scene.add(box(56, 0.22, 7, MAT.asphalt, 0, 0.02, 0));
  scene.add(box(7, 0.22, 56, MAT.asphalt, 0, 0.021, 0));
  for (let i = -26; i <= 26; i += 4) {
    if (Math.abs(i) < 4) continue;
    scene.add(box(2, 0.23, 0.35, MAT.roadLine, i, 0.03, 0));
    scene.add(box(0.35, 0.23, 2, MAT.roadLine, 0, 0.03, i));
  }

  // Terreno batido à volta do cruzamento
  scene.add(box(14, 0.21, 14, MAT.dirt, 0, 0.005, 0));

  // Casa 1 — a sul-oeste, alinhada com o ecrã (rotação 45° menos 45° = 0:
  // com yaw fixo a 45°, as casas viradas para a estrada ficam a 45° no mundo).
  addHouse(-13, -13, 0, MAT.wall);
  // Casa 2 — a norte, maior (futura loja T1)
  addHouse(13, -13, Math.PI, MAT.wallAlt, 1.5);
  // Posto de abastecimento placeholder a este
  addHouse(14, 12, -Math.PI / 2, MAT.wall, 2);

  // Carros abandonados na estrada
  addCar(-6, 2.2, 0.4);
  addCar(8, -2.2, Math.PI + 0.2);
  addCar(2.5, 15, Math.PI / 2);

  // Árvores mortas dispersas
  const spots = [[-22, -6], [-20, -20], [22, -22], [-22, 20], [20, 22], [8, -22], [-8, 22], [24, 4], [-24, 2]];
  for (const [x, z] of spots) addDeadTree(x, z);
}

function addHouse(x: number, z: number, ry: number, wallMat: THREE.Material, height = 1) {
  const g = new THREE.Group();
  const w = 6, d = 8, h = 2.6 * height;
  g.add(box(w, h, d, wallMat, 0, h / 2, 0));
  // Telhado a duas águas (prisma triangular extrudido ao longo do comprimento)
  const rh = 1.6;
  const shape = new THREE.Shape();
  shape.moveTo(-w / 2 - 0.4, 0);
  shape.lineTo(w / 2 + 0.4, 0);
  shape.lineTo(0, rh);
  shape.closePath();
  const roofGeo = new THREE.ExtrudeGeometry(shape, { depth: d + 0.6, bevelEnabled: false });
  roofGeo.translate(0, 0, -(d + 0.6) / 2);
  const roof = new THREE.Mesh(roofGeo, MAT.roof);
  roof.position.y = h;
  markRoof(roof);
  g.add(roof);
  // Janelas e porta (vidro escuro)
  g.add(box(0.1, 1.1, 1.4, MAT.glass, w / 2 + 0.02, 1.4, -1.6));
  g.add(box(0.1, 1.1, 1.4, MAT.glass, w / 2 + 0.02, 1.4, 1.6));
  g.add(box(1.2, 2.0, 0.12, MAT.glass, 0, 1.0, d / 2 + 0.02));
  g.position.set(x, 0, z);
  g.rotation.y = ry;
  scene.add(g);
}

function addCar(x: number, z: number, ry: number) {
  const g = new THREE.Group();
  g.add(box(2.1, 0.55, 4.4, MAT.metal, 0, 0.55, 0));
  g.add(box(1.9, 0.5, 2.2, MAT.glass, 0, 1.05, -0.2));
  for (const [wx, wz] of [[-1.05, 1.5], [1.05, 1.5], [-1.05, -1.5], [1.05, -1.5]]) {
    const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.22, 10), MAT.tire);
    wheel.rotation.z = Math.PI / 2;
    wheel.position.set(wx, 0.32, wz);
    g.add(wheel);
  }
  g.position.set(x, 0, z);
  g.rotation.y = ry;
  scene.add(g);
}

function addDeadTree(x: number, z: number) {
  const g = new THREE.Group();
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.26, 3.2, 6), MAT.deadTree);
  trunk.position.y = 1.6;
  g.add(trunk);
  const c1 = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.13, 1.6, 5), MAT.deadTree);
  c1.position.set(0.35, 2.6, 0);
  c1.rotation.z = -0.7;
  g.add(c1);
  const c2 = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.12, 1.4, 5), MAT.deadTree);
  c2.position.set(-0.3, 2.4, 0.15);
  c2.rotation.z = 0.8;
  g.add(c2);
  g.position.set(x, 0, z);
  // Rotação determinística (posição → ângulo): o cenário é sempre igual.
  g.rotation.y = (x * 1.7 + z * 0.9) % (Math.PI * 2);
  scene.add(g);
}

// Jogador placeholder (cápsula) — será substituído pelo modelo do Blender.
export function createPlayer() {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.36, 1.15, 8), new THREE.MeshLambertMaterial({ color: 0x3f5a6b }));
  body.position.y = 0.78;
  g.add(body);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.26, 10, 8), new THREE.MeshLambertMaterial({ color: 0xc9a67f }));
  head.position.y = 1.62;
  g.add(head);
  scene.add(g);
  return g;
}
