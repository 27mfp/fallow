import * as THREE from 'three';
import { getModel, instantiate, type Models } from './assets';
import { collides, hasClearPath, type RectCollider } from './collision';
import { readStacks, type Stack } from './inventory';
import { ACCESSORY_IDS, ITEMS, type ItemId } from './items';
import { scene } from './scene';

type Point = { x: number; z: number };

interface PickupData extends Point {
  stacks: Stack[];
  bag?: boolean;
  ammo?: number;
}

export interface Pickup extends PickupData {
  id: number;
  group: THREE.Group;
  model: THREE.Group;
  ring: THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial>;
}

const RURAL_LOOT: [ItemId, number, number, number][] = [
  // Yard and barn.
  ['wood_planks', 5, -29.5, -14.6], ['nails_box', 2, -27.1, -14.7],
  ['hammer', 1, -23.9, -14.9], ['wrench', 1, -23.1, -15.4],
  ['rope', 1, -21.2, -15.1], ['duct_tape', 1, -20.1, -16.8],
  ['seeds_pack', 2, -19.2, -14.4], ['scrap_parts', 6, -24, -16.9],
  // Houses, shop and station.
  ['cloth_rags', 2, -12, -6.5], ['alcohol_bottle', 1, -9.8, -6.5],
  ['bandage', 1, 13, -7.3], ['cooked_meal', 1, 15, -7.3],
  ['wire_spool', 1, 24.7, -7.2], ['circuit_board', 1, 26.4, -7.2],
  ['gunpowder', 1, 27.8, -7.2], ['ammo_box', 1, 25.6, -8.7],
  ['pistol', 1, 23.2, -8.7], ['battery', 1, -15.4, 6.1],
  ['fuel_can', 1, -13.6, 6.1], ['steel_pipe', 1, -16.9, 6.1],
  ['melee_axe', 1, -12, 3.65],
  // Supplies left at the exit from the square.
  ['food_can', 1, 1, 7.3], ['water_bottle', 1, 2.9, 7.5],
  ['ammo_box', 1, -0.5, 7.6], ['bandage', 1, -1.6, 8.5],
  ['backpack', 1, 16.8, -7.3], ['key', 1, 14.2, -6.1],
  // Basic clothing near the start and the hideout door.
  ['tshirt', 1, 0.6, 5.5], ['jeans', 1, 3.3, 5.4],
  ['tshirt', 1, -27.4, -4.3], ['jeans', 1, -24.6, -4.3],
];

const STATION_LOOT: typeof RURAL_LOOT = [
  ['tactical_pouch', 1, 3.7, 7], ['small_bag', 1, 4.2, 8.6],
  ['wooden_bat', 1, 5.3, 6.7], ['barbed_wire', 1, -1.5, 10.1],
  ['police_pants', 1, -22.2, -4.4], ['tactical_jacket', 1, -23, -5.9],
  ['chest_rig', 1, -21.2, -6.2], ['armor_vest', 1, -22.6, -7.6],
  ['large_backpack', 1, -20.8, -8], ['gpu', 2, 22.2, -11],
  ['blueprint', 1, 26.4, -5.8], ['circuit_board', 3, 27, -6.1],
  ['wire_spool', 4, 25.3, -6.2], ['alcohol_bottle', 3, -28.9, -17],
  ['duct_tape', 4, -19.1, -17.2], ['wood_planks', 6, -17.3, -21.2],
  ['seeds_pack', 3, -21.2, -17.1], ['water_bottle', 3, -20.2, -9.8],
  ['barrel', 1, -19.8, 8.3], ['flashlight', 1, -5.8, 8.9],
  ['laptop', 1, 20.5, -14.4], ['steel_pipe', 3, -17.8, 6.8],
];

const ACCESSORY_LOOT: typeof RURAL_LOOT = [
  // Dirt yard near the start.
  ['sneakers', 1, 2, 4.4], ['belt', 1, 0.5, 4.2],
  ['cap', 1, 3.4, 4.1], ['beanie', 1, -0.8, 5],
  ['sunglasses', 1, -0.7, 6.3], ['boonie_hat', 1, -2, 6.1],
  // Hideout yard.
  ['boots', 1, -23.2, -4.4], ['balaclava', 1, -19.8, -6.6],
];

/** Range of the nearby items shown in the inventory, in metres. */
const NEARBY_RADIUS = 3;

const RING = new THREE.RingGeometry(0.38, 0.44, 40);
const DIM_RING = new THREE.MeshBasicMaterial({ color: 0xb7c46a, transparent: true, opacity: 0.5, depthWrite: false });
const BRIGHT_RING = new THREE.MeshBasicMaterial({ color: 0xe7f396, transparent: true, opacity: 0.94, depthWrite: false });
const SHADOW = new THREE.CircleGeometry(1, 24);
const SHADOW_MATERIAL = new THREE.MeshBasicMaterial({ color: 0x10140f, transparent: true, opacity: 0.2, depthWrite: false });

export class Pickups {
  private entries: Pickup[] = [];
  private highlighted: Pickup | null = null;
  private nextId = 0;
  /** Accessories already placed in this world, so they are not repeated when loading the save. */
  readonly seededAccessories: ItemId[];

  constructor(
    private models: Models,
    private colliders: RectCollider[],
    private limit: number,
    private heightAt: (x: number, z: number) => number,
    saved: unknown,
    seedStations = true,
    seededAccessories?: unknown,
    options: { spawns?: PickupData[]; includeDefaults?: boolean } = {},
  ) {
    const includeDefaults = options.includeDefaults !== false;
    if (Array.isArray(saved)) {
      for (const data of saved) {
        if (!data || !Number.isFinite(data.x) || !Number.isFinite(data.z) ||
            Math.abs(data.x) > limit || Math.abs(data.z) > limit) continue;
        const stacks = readStacks(data.stacks);
        const ammo = Number.isSafeInteger(data.ammo) && data.ammo > 0 ? data.ammo : 0;
        if (stacks.length || ammo) this.spawn({ x: data.x, z: data.z, stacks, bag: data.bag === true || !stacks.length, ammo }, { restore: true });
      }
    } else if (options.spawns) {
      for (const spawn of options.spawns) {
        if (spawn.stacks.length) this.spawn(spawn, { seed: true });
      }
    } else if (includeDefaults) {
      this.seed(RURAL_LOOT);
    }
    if (includeDefaults && (!Array.isArray(saved) || seedStations)) this.seed(STATION_LOOT);
    this.seededAccessories = ACCESSORY_IDS.filter(id => Array.isArray(seededAccessories) && seededAccessories.includes(id));
    if (includeDefaults) {
      const added = ACCESSORY_LOOT.filter(([id]) => models.has(ITEMS[id].model) && !this.seededAccessories.includes(id));
      this.seed(added);
      this.seededAccessories.push(...added.map(([id]) => id));
    }
  }

  private seed(entries: typeof RURAL_LOOT) {
    for (const [id, quantity, x, z] of entries) {
      this.spawn({ x, z, stacks: [{ id, quantity }] }, { seed: true });
    }
  }

  private findGround(origin: Point, radius: number, embedded = false) {
    for (const distance of [0, 0.5, 0.9, 1.4, 2, 2.7]) {
      for (let i = 0; i < (distance ? 12 : 1); i++) {
        const angle = i * Math.PI / 6;
        const x = origin.x + Math.cos(angle) * distance;
        const z = origin.z + Math.sin(angle) * distance;
        if (Math.abs(x) > this.limit || Math.abs(z) > this.limit || collides(x, z, radius, this.colliders)) continue;
        if (this.entries.some(p => Math.hypot(p.x - x, p.z - z) < 0.85)) continue;
        if (!embedded && !hasClearPath(origin, { x, z }, this.colliders)) continue;
        return { x, z };
      }
    }
    return null;
  }

  spawn(data: PickupData, options: { fallback?: Point; restore?: boolean; seed?: boolean } = {}) {
    const asset = data.bag ? 'loot_bag' : ITEMS[data.stacks[0].id].model;
    const model = instantiate(this.models.get(asset) ?? getModel(this.models, 'loot_bag'));
    const box = new THREE.Box3().setFromObject(model);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const width = Math.hypot(size.x, size.z);
    const baseScale = width < 0.32 ? 1.8 : width < 0.5 ? 1.45 : 1.15;
    // The pickup radius and placement keep the original calculation so
    // positions, collisions and saves do not change. Only visual readability is boosted.
    const radius = Math.max(0.44, width * baseScale / 2);
    const span = Math.max(width, size.y * 0.85);
    const visualScale = Math.min(3,
      Math.max(baseScale, 0.5 / Math.max(span, 0.001), 0.11 / Math.max(size.y, 0.001)));
    const origin = { x: data.x, z: data.z };
    const embedded = !!(options.restore || options.seed) && collides(data.x, data.z, 0.1, this.colliders);
    const ground = options.restore && !embedded ? origin
      : this.findGround(data, radius, embedded) ?? (options.restore ? origin : options.fallback);
    if (!ground) return false;

    const group = new THREE.Group();
    group.position.set(ground.x, this.heightAt(ground.x, ground.z) + 0.009, ground.z);
    const pivot = new THREE.Group();
    model.position.set(-center.x * visualScale, -box.min.y * visualScale + 0.019, -center.z * visualScale);
    model.scale.setScalar(visualScale);
    pivot.add(model);
    const shadow = new THREE.Mesh(SHADOW, SHADOW_MATERIAL);
    shadow.rotation.x = -Math.PI / 2;
    shadow.position.y = 0.0005;
    shadow.scale.set(
      Math.max(0.18, Math.min(0.42, size.x * visualScale * 0.34)),
      Math.max(0.18, Math.min(0.42, size.z * visualScale * 0.34)),
      1,
    );
    shadow.renderOrder = 0;
    const ring = new THREE.Mesh(RING, DIM_RING);
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.001;
    ring.scale.setScalar(Math.max(1, radius / 0.44));
    ring.renderOrder = 1;
    group.add(shadow, pivot, ring);
    scene.add(group);
    this.entries.push({ ...data, ...ground, id: this.nextId++, group, model: pivot, ring });
    return true;
  }

  nearby(pos: Point, radius = NEARBY_RADIUS) {
    return this.entries
      .map(entry => ({ entry, distance: Math.hypot(entry.x - pos.x, entry.z - pos.z) }))
      .filter(({ distance }) => distance < radius)
      .sort((a, b) => a.distance - b.distance)
      .map(({ entry }) => entry);
  }

  reachable(pos: Point, entry: Pickup) {
    return hasClearPath(pos, entry, this.colliders);
  }

  /** Item under the cursor (ground coordinates), for the mouse tooltip. */
  pickAt(x: number, z: number, radius = 0.65) {
    let best: Pickup | null = null;
    let bestDistance = radius;
    for (const entry of this.entries) {
      const distance = Math.hypot(entry.x - x, entry.z - z);
      if (distance >= bestDistance) continue;
      bestDistance = distance;
      best = entry;
    }
    return best;
  }

  nearest(pos: Point) {
    let best: Pickup | null = null;
    let distance = 2.2;
    for (const entry of this.entries) {
      const current = Math.hypot(entry.x - pos.x, entry.z - pos.z);
      if (current >= distance || !this.reachable(pos, entry)) continue;
      distance = current;
      best = entry;
    }
    return best;
  }

  update(dt: number, pos: Point) {
    for (const entry of this.entries) entry.model.rotation.y += dt * 0.7;
    const next = this.nearest(pos);
    if (next !== this.highlighted) {
      if (this.highlighted) this.highlighted.ring.material = DIM_RING;
      if (next) next.ring.material = BRIGHT_RING;
      this.highlighted = next;
    }
    return next;
  }

  /** Removes a stack and keeps the bag while it still has contents. */
  take(entry: Pickup, index: number) {
    entry.stacks.splice(index, 1);
    if (!entry.stacks.length && !entry.ammo) this.remove(entry);
  }

  remove(entry: Pickup) {
    this.entries = this.entries.filter(p => p !== entry);
    entry.group.removeFromParent();
    if (this.highlighted === entry) this.highlighted = null;
  }

  snapshot(): PickupData[] {
    return this.entries.map(({ x, z, stacks, bag, ammo }) => ({
      x, z, stacks: stacks.map(stack => ({ ...stack })), bag, ammo,
    }));
  }
}

export function pickupLabel(entry: PickupData) {
  if (entry.bag) return 'Loot bag';
  const { id, quantity } = entry.stacks[0];
  return `${ITEMS[id].name} (×${quantity})`;
}
