import * as THREE from 'three';
import { scene } from '../scene';
import { createMob, type Mob, type MobKind } from '../entities';
import { getModel, type Models } from '../assets';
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
