import * as THREE from 'three';
import { getModel, instantiate, type Models } from '../assets';
import { createMob, type Mob } from '../entities';
import { scene } from '../scene';
import type { WorldBuilder } from '../world/builder';
import { faceTo } from '../world/data';
import { placeLamps } from '../world/content';
import type { ContainerKind } from '../containers';
import {
  ROLE_ACCENTS, ROLE_SIGN_TEXT, generateRaidLayout, type RaidLayout,
} from './layout';
import { rollContainerLoot, rollPickupLoot, type BuildingRole } from './loot';

function mainContainers(role: BuildingRole): [ContainerKind, ContainerKind] {
  switch (role) {
    case 'grocery': return ['store_fridge', 'store_shelf'];
    case 'pharmacy': return ['medical_cabinet', 'store_shelf'];
    case 'hardware': return ['tool_cabinet', 'metal_shelf'];
    case 'gun_shop': return ['gun_rack', 'metal_shelf'];
    default: return ['fridge', 'dresser_poor'];
  }
}

function specialContainer(role: BuildingRole): ContainerKind {
  switch (role) {
    case 'grocery': return 'metal_shelf';
    case 'pharmacy': return 'medical_cabinet';
    case 'hardware': return 'tool_cabinet';
    case 'gun_shop': return 'gun_rack';
    default: return 'dresser_poor';
  }
}

/** Places the seeded town: buildings, interior rooms, locked doors, containers and extraction points. */
export function placeRaidTown(
  builder: WorldBuilder, layout: RaidLayout, seed: number, raidNumber: number, unlockedDoors: readonly string[] = [],
) {
  for (const placement of layout.buildings) {
    const placed = builder.placeBuilding(placement.model, placement.x, placement.z, placement.ry, { interior: false });
    const { width: W, depth: D, thickness: T } = placed;
    const xL = -W / 2 + T, xR = W / 2 - T, zF = -D / 2 + T, zB = D / 2 - T;

    // Special room in the back-left corner, with an inner vault inside it.
    const roomW = 3.8, roomD = 3.4, vaultW = 2.0, vaultD = 2.4;
    const sx0 = xL, sx1 = xL + roomW, sz0 = zB - roomD, sz1 = zB;
    const wallT = 0.07;
    const doorHalf = 0.5;
    const specialDoorX = sx1 - 0.9;
    // Front wall of the special room with a purple door.
    placed.addWall((sx0 + specialDoorX - doorHalf) / 2, sz0, (specialDoorX - doorHalf - sx0) / 2, wallT, 'special-wall-front-a');
    placed.addWall((specialDoorX + doorHalf + sx1) / 2, sz0, (sx1 - (specialDoorX + doorHalf)) / 2, wallT, 'special-wall-front-b');
    const purpleDoor = placed.addDoor(specialDoorX, sz0, doorHalf, wallT, 'purple', 'Special room door', `door-special-${placement.id}`);
    placed.addWall(sx1, (sz0 + sz1) / 2, wallT, roomD / 2, 'special-wall-side');

    // Inner vault in the back-left corner of the special room, with a legendary door.
    const vx0 = sx0, vx1 = sx0 + vaultW, vz0 = sz1 - vaultD, vz1 = sz1;
    const vaultDoorX = (vx0 + vx1) / 2;
    const vaultWalls = [
      placed.addWall((vx0 + vaultDoorX - doorHalf) / 2, vz0, (vaultDoorX - doorHalf - vx0) / 2, wallT, 'vault-wall-front-a'),
      placed.addWall((vaultDoorX + doorHalf + vx1) / 2, vz0, (vx1 - (vaultDoorX + doorHalf)) / 2, wallT, 'vault-wall-front-b'),
    ];
    const legendaryDoor = placed.addDoor(vaultDoorX, vz0, doorHalf, wallT, 'legendary', 'Inner vault door', `door-vault-${placement.id}`);
    vaultWalls.push(placed.addWall(vx1, (vz0 + vz1) / 2, wallT, vaultD / 2, 'vault-wall-side'));
    for (const wall of vaultWalls) placed.gate(wall, purpleDoor);
    placed.gate(legendaryDoor.mesh, purpleDoor);

    const role = placement.role;
    const accent = ROLE_ACCENTS[role];
    const signText = ROLE_SIGN_TEXT[role];
    if (placement.model === 'shop_small') {
      placed.addSign(signText, accent, 3.31, -D / 2 - 0.005, 2.4, 0.34);
      placed.paintBoard('roof_shop_small_sign_board', signText, accent);
      placed.tintPart('roof_shop_small_sign_band', accent);
      placed.tintPart('wall_ext_awning_body', accent);
      placed.tintPart('wall_ext_awning_valance', accent);
    } else {
      placed.addSign(signText, accent, 3.35, -D / 2 - 0.005, 2.8, 0.46);
      placed.tintPart('wall_ext_door_leaf', accent);
    }
    const [mainA, mainB] = mainContainers(role);
    placed.addContainer(mainA, xR - 0.35, -1.2, Math.PI / 2, {
      id: `${placement.id}:main-0`, loot: rollContainerLoot(role, 'main', seed, raidNumber, `${placement.id}:main-0`),
    });
    placed.addContainer(mainB, xR - 0.35, 0.9, Math.PI / 2, {
      id: `${placement.id}:main-1`, loot: rollContainerLoot(role, 'main', seed, raidNumber, `${placement.id}:main-1`),
    });
    placed.addContainer('safe', xL + 0.35, zF + 0.8, -Math.PI / 2, {
      id: `${placement.id}:safe`, lock: 'green',
      loot: rollContainerLoot(role, 'safe', seed, raidNumber, `${placement.id}:safe`),
    });
    placed.addContainer(specialContainer(role), sx1 - 0.4, sz1 - 0.8, Math.PI / 2, {
      id: `${placement.id}:special`, requires: [purpleDoor],
      loot: rollContainerLoot(role, 'special', seed, raidNumber, `${placement.id}:special`),
    });
    placed.addContainer('safe', (vx0 + vx1) / 2, vz1 - 0.45, 0, {
      id: `${placement.id}:vault`, requires: [purpleDoor, legendaryDoor],
      loot: rollContainerLoot(role, 'vault', seed, raidNumber, `${placement.id}:vault`),
    });
  }

  // Train station, wagon, extraction car, props and lamps.
  builder.placeBuilding('train_station', layout.station.x, layout.station.z, layout.station.ry, { interior: false });
  builder.place('train_wagon', layout.station.x, 39, Math.PI / 2, { collider: 'full', kind: 'vehicle' });
  builder.place('car_pickup', layout.car.x, layout.car.z, layout.car.ry, { collider: 'full', kind: 'vehicle' });
  builder.place('car_sedan', 4.8, 8, Math.PI / 2, { collider: 'full', kind: 'vehicle' });
  builder.place('dumpster', 14, -6, 0.2, { collider: 'full' });
  builder.place('dumpster', -14, 6, Math.PI, { collider: 'full' });
  builder.place('street_sign', 5.2, 5.2, Math.PI / 4, { collider: 'shrink' });
  builder.place('fire_hydrant', -5.2, 5.4, 0, { collider: 'shrink' });
  for (const [x, z] of [[-10, 4.6], [10, 4.6], [-10, -4.6], [10, -4.6], [4.6, 20], [-4.6, -18], [-18, 4.6], [18, -4.6]]) {
    const post = builder.place('lamp_post', x, z, faceTo(x, z, 0, 0), { collider: 'shrink' });
    const diffuser = post.getObjectByName('diffuser');
    if (diffuser instanceof THREE.Mesh && diffuser.material instanceof THREE.MeshStandardMaterial) {
      diffuser.material = diffuser.material.clone();
      diffuser.material.emissive.setHex(0xffbb72);
      builder.lampMaterials.push(diffuser.material);
    }
    builder.lamps.push({ x, z });
  }
  for (const prop of layout.props) {
    const scale = prop.scale;
    if (!builder.canPlace(prop.kind, prop.x, prop.z, prop.ry, { scale, bounds: 43, margin: 0.12 })) continue;
    if (prop.kind === 'car_wreck') {
      builder.place(prop.kind, prop.x, prop.z, prop.ry, { collider: 'full', kind: 'vehicle', scale });
    } else {
      builder.place(prop.kind, prop.x, prop.z, prop.ry, { collider: 'shrink', scale });
    }
  }
  builder.addStationPoint('train_extract', layout.trainExtract.x, layout.trainExtract.z);
  builder.addStationPoint('car_extract', layout.carExtract.x, layout.carExtract.z);

  for (const door of builder.doors) {
    if (!unlockedDoors.includes(door.id) || !door.locked) continue;
    door.locked = false;
    const index = builder.colliders.indexOf(door.collider);
    if (index >= 0) builder.colliders.splice(index, 1);
    if (door.open) {
      door.open(false);
    } else {
      door.mesh.removeFromParent();
      door.building.furniture = door.building.furniture.filter(piece => piece !== door.mesh);
    }
  }
}

export function raidPickupSpawns(layout: RaidLayout, seed: number, raidNumber: number) {
  return layout.pickups.map((spot, index) => ({
    x: spot.x, z: spot.z,
    stacks: rollPickupLoot(spot.role, seed, raidNumber, index),
  }));
}

export function spawnRaidMobs(models: Models, layout: RaidLayout): Mob[] {
  const mobs: Mob[] = [];
  layout.enemies.forEach((enemy, index) => {
    const mob = createMob(enemy.kind, getModel(models, enemy.kind), enemy.x, enemy.z, faceTo(enemy.x, enemy.z, 0, 0), index + 1);
    scene.add(mob.group);
    mobs.push(mob);
  });
  return mobs;
}

export { generateRaidLayout, placeLamps };
