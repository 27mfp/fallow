import * as THREE from 'three';
import { scene } from '../scene';
import { createAnimSet, createMob, playAnim, type Mob, type MobKind } from '../entities';
import { getModel, type ModelAsset, type Models } from '../assets';
import { faceTo } from './data';
import type { WorldBuilder } from './builder';
import { RAIL_Z } from './types';

export function placeBuildingsAndVehicles(builder: WorldBuilder) {
  // Buildings around the crossroads (64×64, cross-shaped road, rail line at z=22)
  builder.placeBuilding('house_a', -12, -11, Math.PI);
  builder.placeBuilding('house_b', 14, -13, Math.PI);
  builder.placeBuilding('shop_small', 26.5, -13, Math.PI / 2);
  builder.placeBuilding('gas_station', -15, 12.35, 0);
  builder.placeBuilding('hideout_shack', -26, -8, Math.PI);
  builder.placeBuilding('farm_barn', -22.35, -22.6, Math.PI);
  builder.placeBuilding('train_station', 13, 15.2, 0);

  // Vehicles
  builder.place('car_sedan', -10, 2.0, Math.PI / 2, { collider: 'full', kind: 'vehicle' });
  builder.place('car_pickup', 10, -2.0, -Math.PI / 2, { collider: 'full', kind: 'vehicle' });
  builder.place('car_van', -2.0, -14, Math.PI, { collider: 'full', kind: 'vehicle' });
  builder.place('car_wreck', 1.2, 11, 0.3, { collider: 'full', kind: 'vehicle' });
  builder.place('train_wagon', 12, RAIL_Z, Math.PI / 2, { collider: 'full', kind: 'vehicle' });
}

export function placeLamps(builder: WorldBuilder) {
  // Lamp posts along the roads
  for (const [x, z] of [[-24, 4.3], [10, 4.3], [-10, -4.3], [10, -4.3], [4.3, -9], [-4.3, -9], [4.3, 7], [-4.3, 7], [-24.8, -14.85]]) {
    const post = builder.place('lamp_post', x, z, faceTo(x, z, 0, 0), { collider: 'shrink' });
    const diffuser = post.getObjectByName('diffuser');
    if (diffuser instanceof THREE.Mesh && diffuser.material instanceof THREE.MeshStandardMaterial) {
      diffuser.material = diffuser.material.clone();
      diffuser.material.emissive.setHex(0xffbb72);
      builder.lampMaterials.push(diffuser.material);
    }
    builder.lamps.push({ x, z });
  }
}

export function placeProps(builder: WorldBuilder) {
  // Square and street
  builder.place('street_sign', 4.9, 4.9, Math.PI / 4, { collider: 'shrink' });
  builder.place('bench', -6.5, 4.9, faceTo(-6.5, 4.9, 0, 0), { collider: 'shrink' });
  builder.place('dumpster', 24, 12, 0.2, { collider: 'full' });
  builder.place('barrel', -22.8, 8, 0.4, { collider: 'shrink' });
  builder.place('crate', -23.3, 9.6, 0.1, { collider: 'shrink' });
  builder.place('crate', 23.6, 17.5, -0.3, { collider: 'shrink', scale: 0.8 });

  builder.place('fire_hydrant', 6.1, 4.5, 0, { collider: 'shrink' });
  builder.place('vending_machine', 20.8, -9.1, -Math.PI / 2);
  builder.place('road_barrier', -1.4, 11.6, 0.3);
  builder.place('cardboard_boxes', -16.25, -22, -0.25, { collider: 'shrink' });

  // Fence to the east
  for (let i = 0; i < 6; i++) builder.place('fence_segment', 16 + i * 2, 29, Math.PI / 2, { collider: 'full' });

  // Hideout yard (to the west, between the barn and the shack)
  builder.place('generator', -31, -12.3, 0.2, { collider: 'shrink' });
  builder.place('water_collector', -28.8, -12.3, -0.1, { collider: 'shrink' });
  builder.place('gpu_rig', -22.1, -13.45, Math.PI / 2, { collider: 'shrink' });
  builder.place('workbench', -23.8, -12.3, Math.PI / 2, { collider: 'shrink' });
  builder.place('garden_plot', -20.5, -12.3, 0, { collider: 'shrink' });
  builder.place('radio', -18.5, -12.3, 0.4, { collider: false });
  builder.place('safe', -17.4, -12.3, 0, { collider: 'shrink' });
  builder.place('chest', -16.2, -12.3, 0, { collider: 'shrink' });

  builder.place('campfire', -29.8, -10.3, 0.1, { collider: 'shrink' });
  builder.place('bed', -30.2, -7.7, Math.PI / 2);
  builder.place('drug_lab', -27.1, -14.15, 0);

  // Dead trees
  const trees: Array<[number, number]> = [
    [-14, -29], [-10, -29], [27, -28], [-29, 27], [28, 28], [8, -28],
    [-8, 29], [30, 5.5], [-30, 5.5], [-5, -29], [30, -5.5], [10, 29],
  ];
  trees.forEach(([x, z], i) =>
    builder.place(i % 2 ? 'dead_tree_a' : 'dead_tree_b', x, z, (x * 1.7 + z * 0.9) % (Math.PI * 2), { collider: 'shrink' }),
  );
}

function canvasTexture(width: number, height: number, draw: (ctx: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  draw(ctx);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function poseIdle(group: THREE.Group, asset: ModelAsset) {
  const anim = createAnimSet(group, asset.animations);
  playAnim(anim, 'Idle');
  anim?.mixer.update(0.45);
}

function addBox(
  group: THREE.Group, size: [number, number, number], material: THREE.Material,
  position: [number, number, number], rotationX = 0,
) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), material);
  mesh.position.set(...position);
  mesh.rotation.x = rotationX;
  group.add(mesh);
  return mesh;
}

function placeTraderStall() {
  const wood = new THREE.MeshStandardMaterial({ color: 0x5b4630, roughness: 0.9 });
  const woodLight = new THREE.MeshStandardMaterial({ color: 0x7a6242, roughness: 0.88 });
  const woodDark = new THREE.MeshStandardMaterial({ color: 0x3d3226, roughness: 0.92 });
  const olive = new THREE.MeshStandardMaterial({ color: 0x6f7a4e, roughness: 0.9 });
  const rust = new THREE.MeshStandardMaterial({ color: 0x9a4a36, roughness: 0.9 });
  const metal = new THREE.MeshStandardMaterial({ color: 0x3f4a52, roughness: 0.7, metalness: 0.25 });

  const awningTexture = canvasTexture(128, 128, ctx => {
    ctx.fillStyle = '#b8b08f';
    ctx.fillRect(0, 0, 128, 128);
    ctx.fillStyle = '#9a4a36';
    for (let x = 0; x < 128; x += 32) ctx.fillRect(x, 0, 16, 128);
  });
  if (awningTexture) awningTexture.wrapS = awningTexture.wrapT = THREE.RepeatWrapping;
  const awning = new THREE.MeshStandardMaterial({
    map: awningTexture ?? undefined, color: awningTexture ? 0xffffff : 0x9a4a36, roughness: 0.95,
  });
  const signTexture = canvasTexture(512, 128, ctx => {
    ctx.fillStyle = '#1b1f17';
    ctx.fillRect(0, 0, 512, 128);
    ctx.strokeStyle = '#a9bb68';
    ctx.lineWidth = 8;
    ctx.strokeRect(10, 10, 492, 108);
    ctx.fillStyle = '#e3efb5';
    ctx.font = 'bold 72px "DejaVu Sans Mono", monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('TRADER', 256, 68);
  });
  const sign = new THREE.MeshBasicMaterial({ map: signTexture ?? undefined, color: signTexture ? 0xffffff : 0xe3efb5 });

  const stall = new THREE.Group();
  stall.position.set(-19.6, 0, -9.5);
  addBox(stall, [1.94, 0.08, 0.95], woodLight, [0, 0.81, 0]);
  addBox(stall, [0.08, 2.36, 0.08], wood, [-0.92, 1.18, -0.3]);
  addBox(stall, [0.08, 2.36, 0.08], wood, [0.92, 1.18, -0.3]);
  addBox(stall, [2.1, 0.04, 1.55], awning, [0, 2.32, 0.15], 0.16);
  addBox(stall, [1.26, 0.36, 0.05], woodDark, [0, 2.08, 0.905]);
  const signPlane = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 0.32), sign);
  signPlane.position.set(0, 2.08, 0.935);
  stall.add(signPlane);
  addBox(stall, [0.32, 0.16, 0.22], olive, [-0.55, 0.93, 0.05]);
  addBox(stall, [0.22, 0.2, 0.2], rust, [-0.15, 0.95, 0.12]);
  addBox(stall, [0.3, 0.12, 0.24], wood, [0.65, 0.91, -0.05]);
  const can = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.22, 12), metal);
  can.position.set(0.32, 0.96, 0.1);
  stall.add(can);
  scene.add(stall);
}

export function placeHubCharacters(builder: WorldBuilder) {
  // Trader stall by the radio in the hideout yard, facing the yard entrance.
  builder.place('crate', -20.05, -9.5, 0, { collider: 'shrink', scale: 0.85 });
  builder.place('crate', -19.15, -9.5, 0, { collider: 'shrink', scale: 0.85 });
  builder.place('barrel', -16.9, -10.6, 0.4, { collider: 'shrink' });
  builder.place('crate', -17.15, -11.45, 0.1, { collider: 'shrink', scale: 0.8 });
  placeTraderStall();
  const trader = builder.place('trader', -18.05, -9.6, faceTo(-18.05, -9.6, -16.6, -8.2), { collider: 'shrink' });
  poseIdle(trader, getModel(builder.models, 'trader'));
  builder.addStationPoint('radio', -19.6, -8.55);

  // Scavenger waiting by the train station.
  const scavenger = builder.place('scavenger', 22.6, 9, faceTo(22.6, 9, 19, 6), { collider: 'shrink' });
  poseIdle(scavenger, getModel(builder.models, 'scavenger'));
}

export function spawnMobs(models: Models): Mob[] {
  const mobs: Mob[] = [];
  const spawnMob = (kind: MobKind, x: number, z: number, facing: number, seed: number) => {
    const mob = createMob(kind, getModel(models, kind), x, z, facing, seed);
    scene.add(mob.group);
    mobs.push(mob);
  };
  spawnMob('zombie_a', -7, -6, faceTo(-7, -6, 0, 0), 1);
  spawnMob('zombie_b', 7.5, -7, faceTo(7.5, -7, 0, 0), 2);
  spawnMob('zombie_c', -18, -13, faceTo(-18, -13, 0, 0), 3);
  spawnMob('zombie_a', 17, 6, faceTo(17, 6, 0, 0), 4);
  spawnMob('raider', 25.5, 15, faceTo(25.5, 15, 0, 0), 5);
  spawnMob('trader', 20, -13, faceTo(20, -13, 0, 0), 6);
  return mobs;
}
