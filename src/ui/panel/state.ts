import type { Container } from '../../containers';
import type { ContainerId } from '../../inventory';
import type { ItemCategory } from '../../items';
import type { StationKind } from '../../recipes';
import type { StationPoint } from '../../stations';
import type { GroundEntry, PanelTab } from './types';

/** Estado de apresentação do painel, separado do inventário persistido. */
export class PanelState {
  tab: PanelTab = 'inventory';
  collapsed = new Set<ContainerId>();
  station: StationKind = 'hand';
  nearby: readonly StationPoint[] = [];
  ground: GroundEntry[] = [];
  storage: Container[] = [];
  /** Móvel aberto com [E]. Fica no topo da coluna central. */
  pinned: string | null = null;
  /** Móvel com o conteúdo à vista. */
  opened: string | null = null;
  hovered: HTMLElement | null = null;
  query = '';
  category: ItemCategory | 'all' = 'all';
}
