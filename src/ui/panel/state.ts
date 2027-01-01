import type { Container } from '../../containers';
import type { ContainerId } from '../../inventory';
import type { ItemCategory } from '../../items';
import type { StationKind } from '../../recipes';
import type { StationPoint } from '../../stations';
import type { GroundEntry, PanelTab } from './types';

/** Panel presentation state, separate from the saved inventory. */
export class PanelState {
  tab: PanelTab = 'inventory';
  collapsed = new Set<ContainerId>();
  station: StationKind = 'hand';
  nearby: readonly StationPoint[] = [];
  ground: GroundEntry[] = [];
  storage: Container[] = [];
  /** Furniture opened with [E]. Stays at the top of the middle column. */
  pinned: string | null = null;
  /** Furniture with its contents visible. */
  opened: string | null = null;
  hovered: HTMLElement | null = null;
  query = '';
  category: ItemCategory | 'all' = 'all';
}
