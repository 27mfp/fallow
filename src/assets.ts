import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone as skeletonClone } from 'three/examples/jsm/utils/SkeletonUtils.js';

// Vite inlines the .glb files (high assetsInlineLimit in vite.config) so the build
// stays a single HTML file. A path with no file is ignored by the glob.
const modelUrls = import.meta.glob([
  '../assets/models/alcohol_bottle.glb',
  '../assets/models/ammo_box.glb',
  '../assets/models/armor_vest.glb',
  '../assets/models/backpack.glb',
  '../assets/models/balaclava.glb',
  '../assets/models/bandage.glb',
  '../assets/models/barbed_bat.glb',
  '../assets/models/barbed_wire.glb',
  '../assets/models/barrel.glb',
  '../assets/models/battery.glb',
  '../assets/models/beanie.glb',
  '../assets/models/bed.glb',
  '../assets/models/belt.glb',
  '../assets/models/bench.glb',
  '../assets/models/blueprint.glb',
  '../assets/models/book.glb',
  '../assets/models/boonie_hat.glb',
  '../assets/models/boots.glb',
  '../assets/models/campfire.glb',
  '../assets/models/cap.glb',
  '../assets/models/car_pickup.glb',
  '../assets/models/car_sedan.glb',
  '../assets/models/car_van.glb',
  '../assets/models/car_wreck.glb',
  '../assets/models/cardboard_boxes.glb',
  '../assets/models/cash_register_counter.glb',
  '../assets/models/chest.glb',
  '../assets/models/chest_rig.glb',
  '../assets/models/circuit_board.glb',
  '../assets/models/cloth_rags.glb',
  '../assets/models/cooked_meal.glb',
  '../assets/models/crate.glb',
  '../assets/models/crypto_coin.glb',
  '../assets/models/dead_tree_a.glb',
  '../assets/models/dead_tree_b.glb',
  '../assets/models/dresser_poor.glb',
  '../assets/models/drug_lab.glb',
  '../assets/models/drug_pack.glb',
  '../assets/models/drug_plant.glb',
  '../assets/models/duct_tape.glb',
  '../assets/models/dumpster.glb',
  '../assets/models/farm_barn.glb',
  '../assets/models/fence_segment.glb',
  '../assets/models/filing_cabinet.glb',
  '../assets/models/fire_hydrant.glb',
  '../assets/models/flashlight.glb',
  '../assets/models/food_can.glb',
  '../assets/models/fridge.glb',
  '../assets/models/fuel_can.glb',
  '../assets/models/garden_plot.glb',
  '../assets/models/gas_station.glb',
  '../assets/models/generator.glb',
  '../assets/models/gpu.glb',
  '../assets/models/gpu_rig.glb',
  '../assets/models/gun_rack.glb',
  '../assets/models/gunpowder.glb',
  '../assets/models/hammer.glb',
  '../assets/models/hideout_shack.glb',
  '../assets/models/house_a.glb',
  '../assets/models/house_b.glb',
  '../assets/models/jeans.glb',
  '../assets/models/key.glb',
  '../assets/models/kitchen_counter.glb',
  '../assets/models/knife.glb',
  '../assets/models/lamp_post.glb',
  '../assets/models/laptop.glb',
  '../assets/models/large_backpack.glb',
  '../assets/models/lockpick_set.glb',
  '../assets/models/loot_bag.glb',
  '../assets/models/medical_cabinet.glb',
  '../assets/models/medkit.glb',
  '../assets/models/melee_axe.glb',
  '../assets/models/metal_shelf.glb',
  '../assets/models/molotov.glb',
  '../assets/models/nails_box.glb',
  '../assets/models/pistol.glb',
  '../assets/models/police_pants.glb',
  '../assets/models/radio.glb',
  '../assets/models/raider.glb',
  '../assets/models/rifle.glb',
  '../assets/models/road_barrier.glb',
  '../assets/models/rope.glb',
  '../assets/models/safe.glb',
  '../assets/models/scrap_parts.glb',
  '../assets/models/seeds_pack.glb',
  '../assets/models/shop_small.glb',
  '../assets/models/shotgun.glb',
  '../assets/models/small_bag.glb',
  '../assets/models/sneakers.glb',
  '../assets/models/steel_pipe.glb',
  '../assets/models/store_fridge.glb',
  '../assets/models/store_shelf.glb',
  '../assets/models/stove.glb',
  '../assets/models/street_sign.glb',
  '../assets/models/sunglasses.glb',
  '../assets/models/survivor_female.glb',
  '../assets/models/survivor_male.glb',
  '../assets/models/tactical_jacket.glb',
  '../assets/models/tactical_pouch.glb',
  '../assets/models/tire.glb',
  '../assets/models/tool_cabinet.glb',
  '../assets/models/trader.glb',
  '../assets/models/scavenger.glb',
  '../assets/models/train_station.glb',
  '../assets/models/train_wagon.glb',
  '../assets/models/tshirt.glb',
  '../assets/models/vending_machine.glb',
  '../assets/models/washing_machine.glb',
  '../assets/models/water_bottle.glb',
  '../assets/models/water_collector.glb',
  '../assets/models/weapon_scope.glb',
  '../assets/models/weapon_silencer.glb',
  '../assets/models/wire_spool.glb',
  '../assets/models/wood_planks.glb',
  '../assets/models/wooden_bat.glb',
  '../assets/models/workbench.glb',
  '../assets/models/wrench.glb',
  '../assets/models/zombie_a.glb',
  '../assets/models/zombie_b.glb',
  '../assets/models/zombie_c.glb',
], {
  eager: true,
  query: '?url',
  import: 'default',
}) as Record<string, string>;

const urls = new Map<string, string>();
for (const [path, url] of Object.entries(modelUrls)) {
  const name = path.split('/').pop()!.replace(/\.glb$/, '');
  urls.set(name, url);
}

const loader = new GLTFLoader();

export interface ModelAsset {
  scene: THREE.Group;
  animations: THREE.AnimationClip[];
}

export type Models = Map<string, ModelAsset>;

export async function loadModels(names: string[]): Promise<Models> {
  const models: Models = new Map();
  await Promise.all(
    names.map(async name => {
      const url = urls.get(name);
      if (!url) throw new Error(`Unknown model: ${name}`);
      const gltf = await loader.loadAsync(url);
      models.set(name, { scene: gltf.scene, animations: gltf.animations });
    }),
  );
  return models;
}

// Independent copy (SkeletonUtils for rigged characters).
export function instantiate(asset: ModelAsset): THREE.Group {
  return skeletonClone(asset.scene) as THREE.Group;
}

export function getModel(models: Models, name: string): ModelAsset {
  const model = models.get(name);
  if (!model) throw new Error(`Model not loaded: ${name}`);
  return model;
}
