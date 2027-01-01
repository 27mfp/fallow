import type { Container } from '../containers';
import { containerPrompt } from '../containers';
import type { Pickup } from '../pickups';
import { pickupLabel } from '../pickups';
import { KEY_ITEMS, KEY_TIER_NAMES } from '../raid/loot';
import { STATION_ACTIONS, type StationPoint } from '../stations';
import type { LockedDoor } from '../world';
import type { World } from '../world';
import type { Vec2 } from './types';

export type Interaction =
  | { kind: 'pickup'; at: Pickup } | { kind: 'container'; at: Container }
  | { kind: 'station'; at: StationPoint } | { kind: 'door'; at: LockedDoor };

/** Reach shared by furniture and doors, matching Containers.REACH. */
const INTERACT_REACH = 2.4;

interface PromptInventory {
  countItem(id: string): number;
}

let promptInventory: PromptInventory | null = null;

/** Lets the HUD prompt check whether the player carries the matching key. */
export function bindPromptInventory(inventory: PromptInventory) {
  promptInventory = inventory;
}

export function hasDoorKey(door: LockedDoor): boolean {
  return !!promptInventory && promptInventory.countItem(KEY_ITEMS[door.tier]) > 0;
}

function doorAvailable(door: LockedDoor): boolean {
  const gate = door.building.gates.find(entry => entry.node === door.mesh);
  return !gate || gate.requires.every(required => !required.locked && doorAvailable(required));
}

/** Furniture in reach that is not hidden behind a locked door, nearest first. */
export function availableContainers(world: World | null, pos: Vec2, maxDist = INTERACT_REACH): Container[] {
  return world ? world.containers.nearby(pos, maxDist).filter(entry => !entry.hiddenWhen?.()) : [];
}

/** The nearest target. An empty piece of furniture only counts when nothing else is in reach. */
export function interactionTarget(
  world: World | null, pos: Vec2, pickup: Pickup | null, station: StationPoint | undefined,
): Interaction | null {
  const nearbyContainers = availableContainers(world, pos);
  const container = nearbyContainers.find(entry => entry.items.length) ?? nearbyContainers[0] ?? null;
  const door = world?.doors
    .filter(entry => entry.locked && doorAvailable(entry) &&
      Math.hypot(entry.x - pos.x, entry.z - pos.z) <= INTERACT_REACH)
    .sort((a, b) => Math.hypot(a.x - pos.x, a.z - pos.z) - Math.hypot(b.x - pos.x, b.z - pos.z))[0];
  const targets: Interaction[] = [];
  if (pickup) targets.push({ kind: 'pickup', at: pickup });
  if (container?.items.length) targets.push({ kind: 'container', at: container });
  if (station) targets.push({ kind: 'station', at: station });
  if (door) targets.push({ kind: 'door', at: door });
  const distance = ({ at }: Interaction) => Math.hypot(at.x - pos.x, at.z - pos.z);
  if (targets.length) return targets.reduce((best, target) => distance(target) < distance(best) ? target : best);
  return container ? { kind: 'container', at: container } : null;
}

export function promptFor(target: Interaction, pendingLabel?: string | null) {
  switch (target.kind) {
    case 'pickup': return { label: `Pick up ${pickupLabel(target.at)}`, icon: target.at.bag ? 'loot_bag' : target.at.stacks[0].id };
    case 'container': return { label: containerPrompt(target.at), icon: target.at.kind };
    case 'station': {
      const label = pendingLabel ? `${STATION_ACTIONS[target.at.kind]} · ${pendingLabel}` : STATION_ACTIONS[target.at.kind];
      return { label, icon: target.at.kind };
    }
    case 'door': {
      const door = target.at;
      if (!hasDoorKey(door)) return { label: 'Locked door', icon: 'lock' };
      return { label: `Unlock ${door.label} · ${KEY_TIER_NAMES[door.tier]}`, icon: KEY_ITEMS[door.tier] };
    }
  }
}
