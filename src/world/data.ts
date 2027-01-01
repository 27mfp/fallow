import { CONTAINER_KINDS, type ContainerKind } from '../containers';
import type { BuildingSpec, RoofGroupDef } from './types';

export const EXTERNAL_ROOF_GROUPS: Partial<Record<keyof typeof BUILDING_SPECS, readonly RoofGroupDef[]>> = {
  house_a: [{ prefix: 'roof_house_a_porch' }],
  house_b: [{ prefix: 'roof_house_b_portico' }],
  farm_barn: [{ prefix: 'roof_silo_connector_roof' }],
  gas_station: [{ prefix: 'roof_gas_canopy' }],
  train_station: [{ prefix: 'roof_station_canopy', opensBuilding: true }],
};

export const BUILDING_SPECS = {
  house_a: { width: 5.8, depth: 7.4, thickness: 0.24, gap: 0.85,
    furniture: ['interior_bed', 'interior_bench_seat', 'interior_pantry_frame', 'interior_partition', 'interior_table'] },
  house_b: { width: 7.8, depth: 8, thickness: 0.28, gap: 0.85,
    furniture: ['interior_bed', 'interior_bench_seat', 'interior_pantry_frame', 'interior_partition', 'interior_table'] },
  shop_small: { width: 10, depth: 8, thickness: 0.30, gap: 0.85,
    furniture: ['interior_counter_top', 'interior_shelf_a_frame', 'interior_shelf_b_frame', 'interior_goods_frame'] },
  hideout_shack: { width: 4, depth: 5, thickness: 0.20, gap: 0.85,
    furniture: ['interior_bench_seat', 'interior_supplies_frame'] },
  farm_barn: { width: 9.8, depth: 13.8, thickness: 0.28, gap: 3.3,
    furniture: ['interior_hay_bale_0', 'interior_hay_bale_1', 'interior_stall_rail_1'] },
  gas_station: { width: 6, depth: 5, thickness: 0.28, gap: 1.44, centerZ: 3,
    furniture: ['interior_kiosk_counter_top', 'interior_kiosk_shelf', 'interior_snacks_frame'] },
  train_station: { width: 12, depth: 4.8, thickness: 0.28, gap: 2.04, centerZ: 2,
    furniture: ['interior_station_counter_top', 'interior_station_in_bench', 'interior_bench_seat'] },
} satisfies Record<string, BuildingSpec>;

/** Wall the furniture leans against, seen by someone entering through the door (front faces -Z). */
export type Wall = 'fundo' | 'esquerda' | 'direita';
export const WALL_ROTATION: Record<Wall, number> = { fundo: 0, esquerda: -Math.PI / 2, direita: Math.PI / 2 };
/** Gap between the back of the furniture and the wall. */
export const WALL_GAP = 0.03;
/** Clear area behind the door, in metres. */
export const DOOR_CLEARANCE = 1;

/**
 * Loot furniture in each building: model, wall and position along it,
 * in local coordinates. Built-in furniture in the GLB already occupies the centre.
 * Tall furniture sits, where there is space, on the walls opposite the camera.
 */
export const INTERIORS: Record<keyof typeof BUILDING_SPECS, readonly (readonly [ContainerKind, Wall, number])[]> = {
  house_a: [
    ['fridge', 'direita', -3], ['stove', 'direita', -2.15],
    ['kitchen_counter', 'esquerda', -2.6], ['washing_machine', 'esquerda', -1.4], ['dresser_poor', 'direita', 1.1],
  ],
  house_b: [
    ['fridge', 'direita', -3.28], ['stove', 'direita', -2.45],
    ['kitchen_counter', 'esquerda', -2.9], ['tool_cabinet', 'esquerda', -1.55],
    ['washing_machine', 'fundo', -3.25], ['dresser_poor', 'fundo', 3.12],
  ],
  shop_small: [
    ['cash_register_counter', 'esquerda', -2.82], ['safe', 'esquerda', 0.5],
    ['store_fridge', 'direita', 0.5], ['store_fridge', 'direita', -2.85],
    ['store_shelf', 'fundo', 1.2], ['store_shelf', 'fundo', 3],
  ],
  gas_station: [['vending_machine', 'esquerda', 1.36], ['store_fridge', 'esquerda', 2.6], ['tool_cabinet', 'direita', 1.4]],
  hideout_shack: [['tool_cabinet', 'esquerda', -1.1], ['dresser_poor', 'direita', -1.5]],
  farm_barn: [['metal_shelf', 'direita', -1], ['tool_cabinet', 'direita', 0.6], ['gun_rack', 'fundo', 1.2]],
  train_station: [
    ['medical_cabinet', 'esquerda', 0.4], ['vending_machine', 'esquerda', 1.6],
    ['filing_cabinet', 'fundo', 0.3], ['metal_shelf', 'direita', 0.9],
  ],
};

// Models face -Z in glTF.
export function faceTo(x: number, z: number, tx: number, tz: number) {
  return Math.atan2(-(tx - x), -(tz - z));
}

export const MODELS_USED = [
  // Buildings
  'house_a', 'house_b', 'shop_small', 'gas_station', 'train_station', 'hideout_shack', 'farm_barn',
  // Vehicles
  'car_sedan', 'car_pickup', 'car_van', 'car_wreck', 'train_wagon',
  // Props
  'dead_tree_a', 'dead_tree_b', 'lamp_post', 'fence_segment', 'barrel', 'crate', 'dumpster',
  'bench', 'generator', 'water_collector', 'gpu_rig', 'workbench', 'garden_plot', 'radio',
  'safe', 'chest', 'loot_bag', 'street_sign', 'campfire', 'bed', 'drug_lab',
  'vending_machine', 'fire_hydrant', 'road_barrier', 'cardboard_boxes',
  // Characters
  'survivor_male', 'survivor_female', 'zombie_a', 'zombie_b', 'zombie_c', 'raider', 'trader', 'scavenger',
  // Loot furniture
  ...CONTAINER_KINDS,
];
