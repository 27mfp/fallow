import type { Container } from '../containers';
import { containerPrompt } from '../containers';
import type { Pickup } from '../pickups';
import { pickupLabel } from '../pickups';
import { STATION_ACTIONS, type StationPoint } from '../stations';
import type { World } from '../world';
import type { Vec2 } from './types';

export type Interaction =
  | { kind: 'pickup'; at: Pickup } | { kind: 'container'; at: Container } | { kind: 'station'; at: StationPoint };

/** O alvo mais próximo. Um móvel vazio só conta quando não há mais nada ao alcance. */
export function interactionTarget(
  world: World | null, pos: Vec2, pickup: Pickup | null, station: StationPoint | undefined,
): Interaction | null {
  const container = world?.containers.nearest(pos);
  const targets: Interaction[] = [];
  if (pickup) targets.push({ kind: 'pickup', at: pickup });
  if (container?.items.length) targets.push({ kind: 'container', at: container });
  if (station) targets.push({ kind: 'station', at: station });
  const distance = ({ at }: Interaction) => Math.hypot(at.x - pos.x, at.z - pos.z);
  if (targets.length) return targets.reduce((best, target) => distance(target) < distance(best) ? target : best);
  return container ? { kind: 'container', at: container } : null;
}

export function promptFor(target: Interaction, pendingLabel?: string | null) {
  switch (target.kind) {
    case 'pickup': return { label: `Apanhar ${pickupLabel(target.at)}`, icon: target.at.bag ? 'loot_bag' : target.at.stacks[0].id };
    case 'container': return { label: containerPrompt(target.at), icon: target.at.kind };
    case 'station': {
      const label = STATION_ACTIONS[target.at.kind];
      return { label: pendingLabel ? `${label} · ${pendingLabel}` : label, icon: target.at.kind };
    }
  }
}
