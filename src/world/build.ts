import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import scavengerUrl from '../../assets/models/scavenger.glb?url';
import { scene } from '../scene';
import { loadModels, getModel } from '../assets';
import { ACCESSORY_IDS, ITEM_IDS, ITEMS, type ItemId } from '../items';
import { Pickups } from '../pickups';
import { hasClearPath } from '../collision';
import type { Stations } from '../stations';
import { createPlayer, attachWeapon, replacePlayerModel } from '../entities';
import { createWorldBuilder } from './builder';
import { buildGround, buildRaidGround } from './ground';
import { placeBuildingsAndVehicles, placeHubCharacters, placeLamps, placeProps, spawnMobs } from './content';
import { generateRaidLayout, placeRaidTown, raidPickupSpawns, spawnRaidMobs } from '../raid';

import { contains } from './geometry';
import { validateLayout } from './layout';
import { cutawayState, updateCutaway } from './cutaway';
import { MODELS_USED } from './data';
import { RAIL_Z, WORLD_LIMIT, type World, type Zone } from './types';

export interface BuildWorldOptions {
  zone?: Zone;
  seed?: number;
  raidNumber?: number;
  /** Saved raid state for the current raid, if it was already running. */
  raidContainers?: unknown;
  raidPickups?: unknown;
  unlockedDoors?: readonly string[];
}

export async function buildWorld(
  stations: Stations, savedPickups?: unknown, seedStations = true, seededAccessories?: unknown, savedContainers?: unknown,
  options: BuildWorldOptions = {},
): Promise<World> {
  const zone: Zone = options.zone ?? 'legacy';
  const seed = Number.isFinite(options.seed) ? Number(options.seed) : 1;
  const raidNumber = Number.isFinite(options.raidNumber) ? Number(options.raidNumber) : 0;
  const accessories: readonly ItemId[] = ACCESSORY_IDS;
  const required = ITEM_IDS.filter(id => !accessories.includes(id)).map(id => ITEMS[id].model);
  const models = await loadModels([...new Set([...MODELS_USED, ...required])]);
  await Promise.all(accessories.map(id => loadModels([ITEMS[id].model]).then(
    loaded => loaded.forEach((asset, name) => models.set(name, asset)),
    () => undefined, // The accessory has no model yet.
  )));
  if (zone === 'hub' && !models.has('scavenger')) {
    const gltf = await new GLTFLoader().loadAsync(scavengerUrl);
    models.set('scavenger', { scene: gltf.scene, animations: gltf.animations });
  }

  const raidLayout = zone === 'raid' ? generateRaidLayout(seed) : null;
  if (zone === 'raid') buildRaidGround(); else buildGround();
  const builder = createWorldBuilder(
    models, stations,
    zone === 'raid' ? (options.raidContainers ?? savedContainers) : savedContainers,
    { zone },
  );
  if (zone === 'raid' && raidLayout) {
    placeRaidTown(builder, raidLayout, seed, raidNumber, options.unlockedDoors ?? []);
  } else {
    placeBuildingsAndVehicles(builder);
    placeLamps(builder);
    placeProps(builder);
    if (zone === 'hub') {
      placeHubCharacters(builder);
      builder.addStationPoint('train_depart', 10, 14);
    }
  }
  const {
    colliders, footprints, containers, buildings, platforms, stationPoints, lamps, lampMaterials, interiorIssues, doors,
  } = builder;

  // Characters: player + mobs
  const player = createPlayer(getModel(models, 'survivor_male'));
  scene.add(player.group);
  const mobs = zone === 'hub' ? [] : zone === 'raid' && raidLayout ? spawnRaidMobs(models, raidLayout) : spawnMobs(models);

  const layoutIssues = [
    ...validateLayout(footprints, zone === 'raid' ? { half: 44, railZ: 39 } : {}),
    ...interiorIssues,
  ];
  const floors = [...buildings, ...platforms];
  const limit = zone === 'raid' ? 43 : WORLD_LIMIT;
  const railZ = zone === 'raid' ? 39 : RAIL_Z;
  function heightAt(x: number, z: number) {
    const floor = floors.find(bounds => contains(bounds, x, z))?.floor;
    if (floor) return floor;
    if (Math.abs(z - railZ) < 1.3) return 0.15;
    if (Math.abs(x) < 3.5 || Math.abs(z) < 3.5) return 0.131;
    if (Math.abs(x) < 7 && Math.abs(z) < 7) return 0.11;
    return 0;
  }
  // The centre of each station is inside its own collider.
  const approach = stationPoints.map(point => ({
    point, obstacles: colliders.filter(collider => collider.label !== point.kind),
  }));
  const pickupSaved = zone === 'raid' ? options.raidPickups : zone === 'legacy' ? savedPickups : undefined;
  const pickupOptions = zone === 'raid' && raidLayout
    ? { spawns: raidPickupSpawns(raidLayout, seed, raidNumber), includeDefaults: false }
    : zone === 'hub' ? { includeDefaults: false, spawns: [] } : {};
  const pickups = new Pickups(
    models, colliders, limit, heightAt, pickupSaved, zone === 'legacy' ? seedStations : false,
    zone === 'legacy' ? seededAccessories : undefined, pickupOptions,
  );

  return {
    models, player, mobs, pickups, containers, lamps, heightAt, stationPoints,
    zone, limit, doors,
    ...(raidLayout ? { raid: { layout: raidLayout, raidNumber, seed } } : {}),
    setLamps: intensity => {
      for (const material of lampMaterials) material.emissiveIntensity = intensity;
    },
    nearbyStations: pos => approach
      .filter(({ point, obstacles }) => Math.hypot(pos.x - point.x, pos.z - point.z) < 2.8 && hasClearPath(pos, point, obstacles))
      .map(({ point }) => point)
      .sort((a, b) => Math.hypot(pos.x - a.x, pos.z - a.z) - Math.hypot(pos.x - b.x, pos.z - b.z)),
    surfaceAt(x, z) {
      if (buildings.some(b => contains(b, x, z))) return 'wood';
      if (Math.abs(x) < 3.5 || Math.abs(z) < 3.5) return 'asphalt';
      if (Math.abs(x) < 7 && Math.abs(z) < 7) return 'dirt';
      return 'grass';
    },
    equip: model => attachWeapon(player, model, model ? getModel(models, model) : null),
    setPlayerGender: gender => replacePlayerModel(player, getModel(models, `survivor_${gender}`)),
    colliders,
    footprints,
    layoutIssues,
    updateCutaway: (px: number, pz: number) => updateCutaway(buildings, px, pz),
    cutawayState: () => cutawayState(buildings),
  };
}
