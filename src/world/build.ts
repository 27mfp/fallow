import { scene } from '../scene';
import { loadModels, getModel } from '../assets';
import { ACCESSORY_IDS, ITEM_IDS, ITEMS, type ItemId } from '../items';
import { Pickups } from '../pickups';
import { hasClearPath } from '../collision';
import type { Stations } from '../stations';
import { createPlayer, attachWeapon, replacePlayerModel } from '../entities';
import { createWorldBuilder } from './builder';
import { buildGround } from './ground';
import { placeBuildingsAndVehicles, placeLamps, placeProps, spawnMobs } from './content';
import { contains } from './geometry';
import { validateLayout } from './layout';
import { cutawayState, updateCutaway } from './cutaway';
import { MODELS_USED } from './data';
import { RAIL_Z, WORLD_LIMIT, type World } from './types';

export async function buildWorld(
  stations: Stations, savedPickups?: unknown, seedStations = true, seededAccessories?: unknown, savedContainers?: unknown,
): Promise<World> {
  const accessories: readonly ItemId[] = ACCESSORY_IDS;
  const required = ITEM_IDS.filter(id => !accessories.includes(id)).map(id => ITEMS[id].model);
  const models = await loadModels([...new Set([...MODELS_USED, ...required])]);
  await Promise.all(accessories.map(id => loadModels([ITEMS[id].model]).then(
    loaded => loaded.forEach((asset, name) => models.set(name, asset)),
    () => undefined, // O acessório ainda não tem modelo.
  )));

  buildGround();
  const builder = createWorldBuilder(models, stations, savedContainers);
  placeBuildingsAndVehicles(builder);
  placeLamps(builder);
  placeProps(builder);
  const {
    colliders, footprints, containers, buildings, platforms, stationPoints, lamps, lampMaterials, interiorIssues,
  } = builder;

  // Personagens: jogador + mobs
  const player = createPlayer(getModel(models, 'survivor_male'));
  scene.add(player.group);
  const mobs = spawnMobs(models);

  const layoutIssues = [...validateLayout(footprints), ...interiorIssues];
  const floors = [...buildings, ...platforms];
  function heightAt(x: number, z: number) {
    const floor = floors.find(bounds => contains(bounds, x, z))?.floor;
    if (floor) return floor;
    if (Math.abs(z - RAIL_Z) < 1.3) return 0.15;
    if (Math.abs(x) < 3.5 || Math.abs(z) < 3.5) return 0.131;
    if (Math.abs(x) < 7 && Math.abs(z) < 7) return 0.11;
    return 0;
  }
  // O centro de cada estação fica no seu próprio colisor.
  const approach = stationPoints.map(point => ({
    point, obstacles: colliders.filter(collider => collider.label !== point.kind),
  }));
  const pickups = new Pickups(models, colliders, WORLD_LIMIT, heightAt, savedPickups, seedStations, seededAccessories);

  return {
    models, player, mobs, pickups, containers, lamps, heightAt, stationPoints,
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
