import { audio } from '../audio';
import type { Container } from '../containers';
import type { Crafting } from '../crafting';
import { isProductionStation, type HideoutProduction } from '../hideout';
import type { Inventory, SlotRef, Stack } from '../inventory';
import { ITEMS, type BodySlot, type ItemId } from '../items';
import type { BlackMarket } from '../market';
import { pickupLabel, type Pickup } from '../pickups';
import { KEY_ITEMS, KEY_TIER_NAMES, type KeyTier } from '../raid/loot';
import type { RaidClock } from './raidTimer';
import { RECIPES } from '../recipes';
import type { QuestEvent } from '../quests';
import { STATION_TAB, type StationProp } from '../stations';
import { SKILL_NAMES, gainSkillXp, type SkillXpEvent, type SkillsState } from '../skills';
import { canTransfer, type ItemSource, type ItemTarget } from '../transfer';
import type { Hud } from '../ui/hud';
import type { World } from '../world';
import { pulseContainer } from '../world/builder';
import { availableContainers, bindPromptInventory, hasDoorKey, interactionTarget } from './interaction';
import type { Vec2 } from './types';

export interface ActionDeps {
  getWorld(): World | null;
  pos: Vec2;
  inventory: Inventory;
  crafting: Crafting;
  skills: SkillsState;
  market: BlackMarket;
  production: HideoutProduction;
  hud: Hud;
  refresh(): void;
  persist(): void;
  updateHud(dt: number): void;
  questEvent?(event: QuestEvent): void;
  departToRaid?: () => void;
  extractToHub?: (method: 'train' | 'car') => void;
  raidClock?: RaidClock;
}

/** Inventory, container, crafting and world interaction actions. */
export function createActions(deps: ActionDeps) {
  const { pos, inventory, crafting, skills } = deps;
  bindPromptInventory(inventory);

  function reject(message: string) {
    deps.hud.toast(message);
    audio.playError();
    return false;
  }

  function playPickup(id?: ItemId) {
    const item = id && ITEMS[id];
    audio.playPickup(item && (item.equipSlot || id === 'cloth_rags') ? 'cloth'
      : id === 'blueprint' || id === 'book' ? 'paper' : item && (item.weapon || id === 'gpu') ? 'metal' : 'default');
  }

  function dropStacks(stacks: Stack[]) {
    return deps.getWorld()?.pickups.spawn({ ...pos, stacks, bag: stacks.length > 1 }, { fallback: pos }) ?? false;
  }

  function changeClothing(slot: BodySlot, options: Omit<NonNullable<Parameters<Inventory['changeClothing']>[1]>, 'drop'>) {
    let dropped = false;
    const changed = inventory.changeClothing(slot, {
      ...options,
      drop: stacks => {
        dropped = dropStacks(stacks);
        return dropped;
      },
    });
    if (changed && dropped && !options.discard) deps.hud.toast('The extra items were left on the ground.');
    return changed;
  }

  function pickup(entry: Pickup) {
    const world = deps.getWorld();
    if (!world?.pickups.nearby(pos).includes(entry) || !world.pickups.reachable(pos, entry)) return false;
    if (!inventory.collect(entry.stacks)) return reject('No free slots or over the weight limit.');
    inventory.ammo += entry.ammo ?? 0;
    world.pickups.remove(entry);
    playPickup(entry.stacks[0]?.id);
    deps.hud.toast(`Picked up · ${pickupLabel(entry)}`);
    deps.questEvent?.({ type: 'pickup' });
    deps.refresh();
    return true;
  }

  function pickupNearest() {
    const entry = deps.getWorld()?.pickups.nearest(pos);
    return entry ? pickup(entry) : false;
  }

  function containerInReach(id: string) {
    return availableContainers(deps.getWorld(), pos, 3).find(entry => entry.id === id);
  }

  /** Searches a piece of furniture. The contents appear in the middle column of the inventory. */
  function search(id: string) {
    const world = deps.getWorld();
    if (!world || !containerInReach(id)) return;
    world.containers.markSearched(id);
    audio.playPickup();
    deps.updateHud(0);
    deps.persist();
  }

  function unlockWithKey(tier: KeyTier, label: string): boolean {
    const keyItem = KEY_ITEMS[tier];
    if (inventory.countItem(keyItem) < 1) {
      return reject(`Locked. Needs ${KEY_TIER_NAMES[tier]}.`);
    }
    if (!inventory.exchange([{ itemId: keyItem, qty: 1 }], null)) return reject('Could not use the key.');
    audio.playUiClick();
    deps.hud.toast(`${label} unlocked with ${KEY_TIER_NAMES[tier]}.`);
    return true;
  }

  function openContainer(entry: Container) {
    if (entry.hiddenWhen?.()) return;
    if (entry.locked) {
      if (!entry.lock || !unlockWithKey(entry.lock, entry.label)) return;
      const world = deps.getWorld();
      if (world?.containers.unlock(entry.id)) pulseContainer(world.containers, entry.id);
      deps.refresh();
    }
    deps.hud.openContainer(entry.id);
    search(entry.id);
  }

  function openDoor(door: import('../world').LockedDoor): boolean {
    const world = deps.getWorld();
    if (!world || !door.locked) return false;
    if (!hasDoorKey(door)) return reject('Locked door.');
    if (!unlockWithKey(door.tier, door.label)) return false;
    door.locked = false;
    const index = world.colliders.indexOf(door.collider);
    if (index >= 0) world.colliders.splice(index, 1);
    if (door.open) {
      door.open(true);
    } else {
      door.mesh.removeFromParent();
      door.building.furniture = door.building.furniture.filter(piece => piece !== door.mesh);
    }
    world.updateCutaway(pos.x, pos.z);
    deps.refresh();
    return true;
  }

  function openNearestContainer() {
    const nearby = availableContainers(deps.getWorld(), pos);
    const entry = nearby.find(candidate => candidate.items.length) ?? nearby[0];
    if (!entry) return false;
    openContainer(entry);
    return true;
  }

  function takeAll(id: string) {
    const world = deps.getWorld();
    const entry = containerInReach(id);
    if (!world || !entry || entry.locked) return;
    const taken = world.containers.takeAll(id, inventory);
    if (!taken.length) {
      reject('No free slots or over the weight limit.');
      return;
    }
    playPickup(taken[0].id);
    deps.hud.toast(entry.items.length ? 'No room for the rest.' : `Picked up · ${entry.label}`);
    deps.refresh();
  }

  function storeIn(id: string, ...stacks: Stack[]) {
    const world = deps.getWorld();
    const entry = containerInReach(id);
    if (!world || !entry || entry.locked || !world.containers.deposit(id, ...stacks)) return false;
    world.containers.markSearched(id);
    return true;
  }

  /** Applies the target to a stack that is already in the inventory. */
  function transferCell(ref: SlotRef, stack: Stack, target: ItemTarget) {
    switch (target.kind) {
      case 'cell': return inventory.move(ref, target.ref);
      case 'container': return inventory.moveTo(ref, target.container);
      case 'pockets': return inventory.moveTo(ref);
      case 'body': return changeClothing(target.slot, { from: ref });
      case 'hands': return inventory.equipWeapon(stack.id);
      case 'hotbar': return inventory.assignSlot(target.index, stack.id);
      case 'ground': return dropStacks([{ ...stack }]) && inventory.takeStack(ref);
      case 'storage': return storeIn(target.container, { ...stack }) && inventory.takeStack(ref);
    }
  }

  /** Delivers a stack from the ground or a piece of furniture to the target. */
  function receive(stack: Stack, target: ItemTarget) {
    if (target.kind === 'storage') return storeIn(target.container, stack);
    const taken = target.kind === 'cell' ? inventory.addTo(stack, target.ref.container, target.ref.index)
      : target.kind === 'container' ? inventory.addTo(stack, target.container)
        : target.kind === 'body' ? changeClothing(target.slot, { item: stack.id })
          : inventory.collect([stack]);
    if (!taken) return false;
    if (target.kind === 'hands') inventory.equipWeapon(stack.id);
    if (target.kind === 'hotbar') inventory.assignSlot(target.index, stack.id);
    return true;
  }

  function takeFromGround(entry: Pickup, index: number, target: ItemTarget) {
    const stack = { ...entry.stacks[index] };
    const world = deps.getWorld();
    if (!world || !receive(stack, target)) return false;
    inventory.ammo += entry.ammo ?? 0;
    entry.ammo = 0;
    world.pickups.take(entry, index);
    playPickup(stack.id);
    deps.questEvent?.({ type: 'pickup' });
    return true;
  }

  function takeFromContainer(entry: Container, index: number, target: ItemTarget) {
    const stack = { ...entry.items[index] };
    const world = deps.getWorld();
    if (!world || !receive(stack, target)) return false;
    world.containers.take(entry.id, index);
    playPickup(stack.id);
    return true;
  }

  function transferClothing(slot: BodySlot, target: ItemTarget) {
    // The piece and whatever is in its pockets go into the furniture together.
    if (target.kind === 'storage') {
      return inventory.changeClothing(slot, { discard: true, drop: stacks => storeIn(target.container, ...stacks) });
    }
    if (target.kind === 'ground') return changeClothing(slot, { discard: true });
    if (target.kind === 'pockets') return changeClothing(slot, {});
    const into = target.kind === 'cell' ? target.ref.container : target.kind === 'container' ? target.container : undefined;
    return !!into && changeClothing(slot, { into });
  }

  function transferShortcut(index: number, id: ItemId, target: ItemTarget) {
    if (target.kind === 'hotbar') return inventory.assignSlot(target.index, id);
    if (target.kind === 'hands') return inventory.equipWeapon(id);
    return false;
  }

  /** Single entry point for dragging, double-click and the options menu. */
  function transfer(source: ItemSource, target: ItemTarget): boolean {
    const world = deps.getWorld();
    if (!world || !canTransfer(source, target, inventory)) return false;
    let moved: boolean;
    if (source.kind === 'ground') {
      const entry = world.pickups.nearby(pos).find(({ id }) => id === source.entry);
      if (!entry || entry.stacks[source.index]?.id !== source.id) return false;
      if (!world.pickups.reachable(pos, entry)) return reject('You cannot reach this item.');
      moved = takeFromGround(entry, source.index, target);
    } else if (source.kind === 'storage') {
      const entry = containerInReach(source.container);
      if (entry?.items[source.index]?.id !== source.id) return false;
      moved = takeFromContainer(entry, source.index, target);
    } else if (source.kind === 'cell') {
      const stack = inventory.stackAt(source.ref);
      if (stack?.id !== source.id) return false;
      moved = transferCell(source.ref, stack, target);
    } else if (source.kind === 'body') {
      if (inventory.equippedClothing(source.slot) !== source.id) return false;
      moved = transferClothing(source.slot, target);
    } else {
      moved = transferShortcut(source.index, source.id, target);
    }
    if (!moved) return reject('No room at the target or over the weight limit.');
    if (source.kind !== 'ground' && source.kind !== 'storage') audio.playUiClick();
    deps.refresh();
    return true;
  }

  function dropOne(ref: SlotRef) {
    const stack = inventory.stackAt(ref);
    if (!stack || !dropStacks([{ id: stack.id, quantity: 1 }])) return;
    inventory.takeOne(ref);
    audio.playUiClick();
    deps.refresh();
  }

  function assign(index: number, id: ItemId | null) {
    if (inventory.assignSlot(index, id)) deps.refresh();
  }

  function stow() {
    if (inventory.stowWeapon()) deps.refresh();
  }

  function sort() {
    if (!inventory.sortPockets()) {
      reject('There are no items in the pockets to sort.');
      return;
    }
    audio.playUiClick();
    deps.hud.toast('Pockets sorted.');
    deps.refresh();
  }

  function split(ref: SlotRef) {
    if (!inventory.splitHalf(ref)) {
      reject('No free space to split the stack.');
      return;
    }
    audio.playUiClick();
    deps.refresh();
  }

  function reload() { useItem('ammo_box'); }

  function useItem(id: ItemId, ref?: SlotRef) {
    const priorAmmo = inventory.ammo;
    deps.hud.toast(inventory.useItem(id, ref));
    if (inventory.ammo > priorAmmo) audio.playReload();
    deps.refresh();
  }

  function reward(events: SkillXpEvent[]) {
    for (const event of events) {
      if (event.type !== 'level-up') continue;
      audio.playSkillLevelUp();
      deps.hud.toast(`${SKILL_NAMES[event.skillId]} · Level ${event.level}`);
    }
  }

  function craft(recipeId: string) {
    const recipe = RECIPES.find(candidate => candidate.id === recipeId);
    const result = crafting.craft(recipeId, deps.getWorld()?.nearbyStations(pos) ?? []);
    deps.hud.toast(result.message);
    if (result.ok) {
      audio.playCraftSuccess();
      reward(result.events);
      if (recipe) deps.questEvent?.({ type: 'craft', outputId: recipe.output.itemId });
      deps.refresh();
    } else audio.playError();
    return result;
  }

  function useStation(kind: StationProp) {
    if (kind === 'bed') {
      inventory.changeVital('energy', 100);
      inventory.changeVital('stamina', 100);
      deps.hud.toast('You rested. Energy and stamina restored.');
      deps.refresh();
    } else if (kind === 'radio') {
      deps.hud.openMarket();
      deps.updateHud(0);
    } else if (kind === 'train_depart') {
      deps.departToRaid?.();
    } else if (kind === 'train_extract') {
      if (deps.raidClock?.windowOpen) deps.extractToHub?.('train');
      else reject(`No train yet. ${deps.raidClock?.label() ?? 'Wait for the next train.'}`);
    } else if (kind === 'car_extract') {
      const missing = (['battery', 'tire', 'fuel_can'] as const).filter(id => inventory.countItem(id) < 1);
      if (missing.length) reject(`Car needs ${missing.map(id => ITEMS[id].name).join(', ')}.`);
      else if (inventory.exchange([{ itemId: 'battery', qty: 1 }, { itemId: 'tire', qty: 1 }, { itemId: 'fuel_can', qty: 1 }], null)) {
        deps.extractToHub?.('car');
      } else reject('Could not start the car.');
    } else {
      if (isProductionStation(kind)) {
        const result = deps.production.claim(kind, inventory);
        if (result.message) {
          deps.hud.toast(result.message);
          if (result.claimed > 0) {
            playPickup(result.item);
            deps.refresh();
          } else {
            audio.playError();
          }
        }
      }
      deps.hud.open('crafting', STATION_TAB[kind]);
      deps.updateHud(0);
    }
  }

  /** Buys or sells on the Black Market by radio, with Trading XP. */
  function marketTrade(kind: 'buy' | 'sell', id: ItemId, qty: number) {
    const result = kind === 'buy' ? deps.market.buy(id, qty, inventory) : deps.market.sell(id, qty, inventory);
    deps.hud.toast(result.message);
    if (!result.ok) {
      audio.playError();
      return result;
    }
    audio.playUiClick();
    reward(gainSkillXp(skills, 'trading', result.xp));
    deps.questEvent?.({ type: 'market' });
    deps.refresh();
    return result;
  }

  function interact() {
    const world = deps.getWorld();
    if (!world) return;
    const target = interactionTarget(world, pos, world.pickups.nearest(pos), world.nearbyStations(pos)[0]);
    if (!target) return;
    if (target.kind === 'pickup') pickup(target.at);
    else if (target.kind === 'container') openContainer(target.at);
    else if (target.kind === 'door') openDoor(target.at);
    else useStation(target.at.kind);
  }

  function selectSlot(index: number) {
    const id = inventory.slot(index);
    if (!id) return;
    if (ITEMS[id].weapon) {
      inventory.equipWeapon(id);
      deps.refresh();
    } else {
      useItem(id);
    }
  }

  return {
    reject, pickup, pickupNearest, search, openContainer, openNearestContainer, takeAll, dropStacks,
    transfer, dropOne, assign, stow, reload, useItem, reward, craft, interact, useStation, selectSlot, sort, split,
    openDoor,
    marketBuy: (id: ItemId, qty: number) => marketTrade('buy', id, qty),
    marketSell: (id: ItemId, qty: number) => marketTrade('sell', id, qty),
  };
}
