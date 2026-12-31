import type { Crafting } from '../../crafting';
import type { Inventory } from '../../inventory';
import type { ContainerId } from '../../inventory';
import type { StationKind } from '../../recipes';
import type { SlotBuilder } from './slots';
import type { PanelState } from './state';
import type { MenuEntry, PanelActions } from './types';

/** Dependências partilhadas pelos renderers do painel. */
export interface PanelRenderContext {
  inventory: Inventory;
  crafting: Crafting;
  actions: PanelActions;
  state: PanelState;
  slots: SlotBuilder;
  icon(id: string): string;
  toggleCollapse(slot: ContainerId): void;
  openMenu(entries: MenuEntry[], anchor: HTMLElement, x: number, y: number, focus?: boolean): void;
  hideTip(): void;
  search(id: string): void;
  renderBody(): void;
  renderGround(): void;
  renderCrafting(): void;
  selectStation(station: StationKind): void;
}
