import { accepts, isQuickItem, type ContainerId, type Inventory, type SlotRef } from './inventory';
import { ITEMS, type BodySlot, type ItemId } from './items';

/** Origem de um item arrastado, clicado ou escolhido no menu. */
export type ItemSource = { id: ItemId; quantity: number } & (
  | { kind: 'cell'; ref: SlotRef }
  | { kind: 'ground'; entry: number; index: number }
  | { kind: 'storage'; container: string; index: number }
  | { kind: 'body'; slot: BodySlot }
  | { kind: 'hotbar'; index: number }
);

export type ItemTarget =
  | { kind: 'cell'; ref: SlotRef }
  | { kind: 'container'; container: ContainerId }
  | { kind: 'pockets' }
  | { kind: 'body'; slot: BodySlot }
  | { kind: 'hands' }
  | { kind: 'hotbar'; index: number }
  | { kind: 'ground' }
  /** Móvel do mapa, identificado pelo seu `id`. */
  | { kind: 'storage'; container: string };

/** Regras dos destinos. O espaço livre e o peso são confirmados ao mover. */
export function canTransfer(source: ItemSource, target: ItemTarget, inventory: Inventory): boolean {
  const { id } = source;
  switch (target.kind) {
    case 'ground': return source.kind !== 'ground' && source.kind !== 'storage' && source.kind !== 'hotbar';
    case 'storage':
      return source.kind !== 'hotbar' && !(source.kind === 'storage' && source.container === target.container);
    case 'hands': return source.kind !== 'body' && !!ITEMS[id].weapon;
    case 'hotbar':
      return source.kind !== 'body' && isQuickItem(id) && !(source.kind === 'hotbar' && source.index === target.index);
    case 'body': return ITEMS[id].equipSlot === target.slot && source.kind !== 'body' && source.kind !== 'hotbar';
    case 'pockets': return source.kind !== 'hotbar';
    case 'container':
    case 'cell': {
      const container = target.kind === 'cell' ? target.ref.container : target.container;
      if (source.kind === 'hotbar' || !accepts(container, id)) return false;
      if (source.kind === 'body') return container !== source.slot;
      if (source.kind !== 'cell') return true;
      if (target.kind === 'container') return container !== source.ref.container;
      if (container === source.ref.container && target.ref.index === source.ref.index) return false;
      // Uma troca só é válida se o item de destino também couber na origem.
      const occupant = inventory.stackAt(target.ref);
      return !occupant || occupant.id === id || accepts(source.ref.container, occupant.id);
    }
  }
}

/** Contentor que recebe o item quando o jogador o quer proteger ou devolver aos bolsos. */
export function safeToggle(source: ItemSource): ItemTarget {
  return source.kind === 'cell' && source.ref.container === 'safe'
    ? { kind: 'pockets' } : { kind: 'container', container: 'safe' };
}

export function wearTarget(id: ItemId): ItemTarget | null {
  const slot = ITEMS[id].equipSlot;
  return slot ? { kind: 'body', slot } : null;
}
