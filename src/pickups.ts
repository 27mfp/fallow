import * as THREE from 'three';
import { getModel, instantiate, type Models } from './assets';
import { collides, hasClearPath, type RectCollider } from './collision';
import { readStacks, type Stack } from './inventory';
import { ITEMS, type ItemId } from './items';
import { scene } from './scene';

type Point = { x: number; z: number };

interface PickupData extends Point {
  stacks: Stack[];
  bag?: boolean;
  ammo?: number;
}

interface Pickup extends PickupData {
  group: THREE.Group;
  model: THREE.Group;
  ring: THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial>;
}

const RURAL_LOOT: [ItemId, number, number, number][] = [
  // Quintal e celeiro.
  ['wood_planks', 3, -29, -14.6], ['nails_box', 2, -27.1, -14.7],
  ['hammer', 1, -24.8, -14.7], ['wrench', 1, -23.1, -15.4],
  ['rope', 1, -21.2, -15.1], ['duct_tape', 1, -20.1, -16.8],
  ['seeds_pack', 2, -19.2, -14.4], ['scrap_parts', 2, -25, -17.5],
  // Casas, loja e posto.
  ['cloth_rags', 2, -12, -6.5], ['alcohol_bottle', 1, -9.8, -6.5],
  ['bandage', 1, 13, -7.3], ['cooked_meal', 1, 15, -7.3],
  ['wire_spool', 1, 24.7, -7.2], ['circuit_board', 1, 26.4, -7.2],
  ['gunpowder', 1, 27.8, -7.2], ['ammo_box', 1, 25.6, -8.7],
  ['pistol', 1, 23.2, -8.7], ['battery', 1, -15.4, 6.1],
  ['fuel_can', 1, -13.6, 6.1], ['steel_pipe', 1, -16.9, 6.1],
  ['melee_axe', 1, -12, 3.65],
  // Provisões deixadas à saída da praça.
  ['food_can', 1, 1, 7.3], ['water_bottle', 1, 2.9, 7.5],
  ['ammo_box', 1, -0.5, 7.6], ['bandage', 1, -1.6, 8.5],
  ['backpack', 1, 16.8, -7.3], ['key', 1, 14.2, -6.1],
];

const RING = new THREE.RingGeometry(0.39, 0.44, 32);
const DIM_RING = new THREE.MeshBasicMaterial({ color: 0xb7c46a, transparent: true, opacity: 0.62, depthWrite: false });
const BRIGHT_RING = new THREE.MeshBasicMaterial({ color: 0xe7f396, transparent: true, opacity: 0.96, depthWrite: false });

export class Pickups {
  private entries: Pickup[] = [];
  private highlighted: Pickup | null = null;

  constructor(
    private models: Models,
    private colliders: RectCollider[],
    private limit: number,
    private heightAt: (x: number, z: number) => number,
    saved: unknown,
  ) {
    if (Array.isArray(saved)) {
      for (const data of saved) {
        if (!data || !Number.isFinite(data.x) || !Number.isFinite(data.z) ||
            Math.abs(data.x) > limit || Math.abs(data.z) > limit) continue;
        const stacks = readStacks(data.stacks);
        const ammo = Number.isSafeInteger(data.ammo) && data.ammo > 0 ? data.ammo : 0;
        if (stacks.length || ammo) this.spawn({ x: data.x, z: data.z, stacks, bag: data.bag === true || !stacks.length, ammo }, { restore: true });
      }
    } else {
      for (const [id, quantity, x, z] of RURAL_LOOT) this.spawn({ x, z, stacks: [{ id, quantity }] });
    }
  }

  private findGround(origin: Point, radius: number) {
    for (const distance of [0, 0.5, 0.9, 1.4, 2, 2.7]) {
      for (let i = 0; i < (distance ? 12 : 1); i++) {
        const angle = i * Math.PI / 6;
        const x = origin.x + Math.cos(angle) * distance;
        const z = origin.z + Math.sin(angle) * distance;
        if (Math.abs(x) > this.limit || Math.abs(z) > this.limit || collides(x, z, radius, this.colliders)) continue;
        if (this.entries.some(p => Math.hypot(p.x - x, p.z - z) < 0.85)) continue;
        if (!hasClearPath(origin, { x, z }, this.colliders)) continue;
        return { x, z };
      }
    }
    return null;
  }

  spawn(data: PickupData, options: { fallback?: Point; restore?: boolean } = {}) {
    const asset = data.bag ? 'loot_bag' : ITEMS[data.stacks[0].id].model;
    const model = instantiate(getModel(this.models, asset));
    const box = new THREE.Box3().setFromObject(model);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const width = Math.hypot(size.x, size.z);
    const scale = width < 0.32 ? 1.8 : width < 0.5 ? 1.45 : 1.15;
    const radius = Math.max(0.44, width * scale / 2);
    const ground = options.restore ? { x: data.x, z: data.z } : this.findGround(data, radius) ?? options.fallback;
    if (!ground) return false;

    const group = new THREE.Group();
    group.position.set(ground.x, this.heightAt(ground.x, ground.z) + 0.009, ground.z);
    const pivot = new THREE.Group();
    model.position.set(-center.x * scale, -box.min.y * scale + 0.019, -center.z * scale);
    model.scale.setScalar(scale);
    pivot.add(model);
    const ring = new THREE.Mesh(RING, DIM_RING);
    ring.rotation.x = -Math.PI / 2;
    ring.scale.setScalar(Math.max(1, radius / 0.44));
    group.add(pivot, ring);
    scene.add(group);
    this.entries.push({ ...data, ...ground, group, model: pivot, ring });
    return true;
  }

  nearest(pos: Point) {
    let best: Pickup | null = null;
    let distance = 2.2;
    for (const entry of this.entries) {
      const current = Math.hypot(entry.x - pos.x, entry.z - pos.z);
      if (current >= distance || !hasClearPath(pos, entry, this.colliders)) continue;
      best = entry;
      distance = current;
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
  if (entry.bag) return 'Saco de saque';
  const { id, quantity } = entry.stacks[0];
  return `${ITEMS[id].name} (×${quantity})`;
}
