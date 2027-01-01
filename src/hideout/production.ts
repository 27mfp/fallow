import type { Inventory } from '../inventory';
import type { ItemId } from '../items';
import type { Stations } from '../stations';

/** Longest time that can build up while the game is closed. */
export const MAX_OFFLINE_MS = 8 * 60 * 60 * 1000;

export type ProductionStation = 'water_collector' | 'garden_plot' | 'gpu_rig';

export const PRODUCTION_STATIONS: readonly ProductionStation[] = [
  'water_collector', 'garden_plot', 'gpu_rig',
];

export function isProductionStation(kind: string): kind is ProductionStation {
  return (PRODUCTION_STATIONS as readonly string[]).includes(kind);
}

interface ItemText {
  item: ItemId;
  one: string;
  many: string;
  short: string;
}

const STATION_ITEMS: Record<ProductionStation, ItemText> = {
  water_collector: { item: 'water_bottle', one: 'Water bottle', many: 'Water bottles', short: 'Water' },
  garden_plot: { item: 'drug_plant', one: 'Herb', many: 'Herbs', short: 'Herbs' },
  gpu_rig: { item: 'crypto_coin', one: 'Crypto coin', many: 'Crypto coins', short: 'Crypto' },
};

/**
 * Base time for one unit at each level (index 0 is unused).
 * Water: 30 min / 24 min / 20 min per bottle. Filter speeds it up by 25%.
 * Garden: 60 min / 48 min / 40 min per herb.
 * GPU rig: one coin per GPU per hour. Cooling speeds it up by 25%.
 * Pending output per station is capped at 8 hours of its current rate.
 */
const WATER_INTERVAL_MS = [0, 30 * 60_000, 24 * 60_000, 20 * 60_000];
const GARDEN_INTERVAL_MS = [0, 60 * 60_000, 48 * 60_000, 40 * 60_000];
const GPU_INTERVAL_MS = 60 * 60_000;
const FILTER_SPEED = 1.25;
const COOLING_SPEED = 1.25;

export interface StationRate {
  item: ItemId;
  intervalMs: number;
  cap: number;
  perHour: number;
}

export function stationRate(
  kind: ProductionStation, config: ReturnType<Stations['snapshot']>,
): StationRate | null {
  let intervalMs: number | null = null;
  if (kind === 'water_collector') {
    const base = WATER_INTERVAL_MS[config.levels.water_collector];
    if (base) intervalMs = config.extras.filter ? base / FILTER_SPEED : base;
  } else if (kind === 'garden_plot') {
    const base = GARDEN_INTERVAL_MS[config.levels.garden_plot];
    if (base) intervalMs = base;
  } else {
    const gpus = config.levels.gpu_rig;
    if (gpus > 0) {
      intervalMs = GPU_INTERVAL_MS / gpus / (config.extras.cooling ? COOLING_SPEED : 1);
    }
  }
  if (!intervalMs || intervalMs <= 0) return null;
  return {
    item: STATION_ITEMS[kind].item,
    intervalMs,
    cap: Math.max(1, Math.floor(MAX_OFFLINE_MS / intervalMs)),
    perHour: 3_600_000 / intervalMs,
  };
}

export interface ProductionSaved {
  version: 1;
  at: number;
  stations: Partial<Record<ProductionStation, { pending: number; progress: number }>>;
}

export interface OfflineReport {
  elapsedMs: number;
  capped: boolean;
  gained: Record<ProductionStation, number>;
}

export interface ClaimResult {
  station: ProductionStation;
  item: ItemId;
  requested: number;
  claimed: number;
  remaining: number;
  message: string;
}

export interface ProductionStationView {
  item: ItemId;
  pending: number;
  progressMs: number;
  cap: number;
  intervalMs: number | null;
  perHour: number;
}

export interface ProductionDebugState {
  at: number;
  stations: Record<ProductionStation, ProductionStationView>;
}

interface SavedStationProduction {
  pending?: unknown;
  progress?: unknown;
}

function emptyCounts(): Record<ProductionStation, number> {
  return { water_collector: 0, garden_plot: 0, gpu_rig: 0 };
}

function formatDuration(ms: number) {
  const totalSeconds = Math.max(1, Math.round(ms / 1000));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours > 0) return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  if (minutes > 0) return `${minutes}m`;
  return `${seconds}s`;
}

export function offlineSummary(report: OfflineReport, leftover: number) {
  const parts = PRODUCTION_STATIONS
    .filter(kind => report.gained[kind] > 0)
    .map(kind => `${STATION_ITEMS[kind].short} +${report.gained[kind]}`);
  const time = formatDuration(report.elapsedMs) + (report.capped ? ' (max)' : '');
  let message = `Away ${time} · ${parts.length ? parts.join(', ') : 'Nothing new'}`;
  if (leftover > 0) message += ' · Bag full, items waiting at stations';
  return message;
}

/** Collects as many units as the inventory can hold without losing the rest. */
function claimIntoInventory(inventory: Inventory, item: ItemId, quantity: number) {
  let left = quantity;
  let claimed = 0;
  while (left > 0) {
    let take = left;
    while (take > 0) {
      if (inventory.collect([{ id: item, quantity: take }])) {
        claimed += take;
        left -= take;
        break;
      }
      if (take === 1) return claimed;
      take = Math.floor(take / 2);
    }
  }
  return claimed;
}

export class HideoutProduction {
  private pending = emptyCounts();
  /** Milliseconds toward the next unit. */
  private progress = emptyCounts();
  private offline: OfflineReport | null = null;

  constructor(private stations: Stations, saved?: unknown) {
    if (!saved || typeof saved !== 'object') return;
    const data = saved as Partial<ProductionSaved>;
    if (data.version !== 1 || typeof data.at !== 'number' || !Number.isFinite(data.at)) return;
    const config = stations.snapshot();
    const savedStations = data.stations && typeof data.stations === 'object' ? data.stations : {};
    for (const kind of PRODUCTION_STATIONS) {
      const entry = savedStations[kind] as SavedStationProduction | undefined;
      if (!entry || typeof entry !== 'object') continue;
      const rate = stationRate(kind, config);
      const cap = rate?.cap ?? 0;
      if (typeof entry.pending === 'number' && Number.isSafeInteger(entry.pending) && entry.pending >= 0) {
        this.pending[kind] = Math.min(entry.pending, cap);
      }
      if (typeof entry.progress === 'number' && Number.isFinite(entry.progress) && entry.progress >= 0) {
        this.progress[kind] = entry.progress;
      }
      if (rate && this.progress[kind] >= rate.intervalMs) {
        const extra = Math.floor(this.progress[kind] / rate.intervalMs);
        this.progress[kind] -= extra * rate.intervalMs;
        this.pending[kind] = Math.min(cap, this.pending[kind] + extra);
      }
    }
    const raw = Date.now() - data.at;
    const elapsed = Math.max(0, Math.min(raw, MAX_OFFLINE_MS));
    if (elapsed > 0) {
      const gained = this.advanceAll(elapsed);
      this.offline = { elapsedMs: elapsed, capped: raw > MAX_OFFLINE_MS, gained };
    }
  }

  /** Advances production from the game loop. */
  update(dtSeconds: number) {
    if (!Number.isFinite(dtSeconds) || dtSeconds <= 0) return;
    this.advanceAll(dtSeconds * 1000);
  }

  /** Simulates elapsed time without waiting (used by tests and offline catch-up). */
  advance(ms: number) {
    if (!Number.isFinite(ms) || ms <= 0) return;
    this.advanceAll(ms);
  }

  pendingOf(kind: ProductionStation) {
    return this.pending[kind];
  }

  pendingLabel(kind: ProductionStation): string | null {
    const pending = this.pending[kind];
    if (pending <= 0) return null;
    return `Collect ${pending} ${STATION_ITEMS[kind].short.toLowerCase()}`;
  }

  takeOfflineReport() {
    const report = this.offline;
    this.offline = null;
    return report;
  }

  claim(kind: ProductionStation, inventory: Inventory): ClaimResult {
    const { item, one, many } = STATION_ITEMS[kind];
    const requested = this.pending[kind];
    if (requested <= 0) {
      return { station: kind, item, requested: 0, claimed: 0, remaining: 0, message: '' };
    }
    const claimed = claimIntoInventory(inventory, item, requested);
    const remaining = requested - claimed;
    this.pending[kind] = remaining;
    const label = (amount: number) => amount === 1 ? one : many;
    let message: string;
    if (claimed === 0) {
      message = `Not enough room or weight. ${remaining}× ${label(remaining)} left at the station.`;
    } else if (remaining > 0) {
      message = `Collected ${claimed}× ${label(claimed)}. ${remaining} left at the station.`;
    } else {
      message = `Collected ${claimed}× ${label(claimed)}.`;
    }
    return { station: kind, item, requested, claimed, remaining, message };
  }

  snapshot(): ProductionSaved {
    const stations = {} as Record<ProductionStation, { pending: number; progress: number }>;
    for (const kind of PRODUCTION_STATIONS) {
      stations[kind] = { pending: this.pending[kind], progress: Math.round(this.progress[kind]) };
    }
    return { version: 1, at: Date.now(), stations };
  }

  debugState(): ProductionDebugState {
    const config = this.stations.snapshot();
    const stations = {} as Record<ProductionStation, ProductionStationView>;
    for (const kind of PRODUCTION_STATIONS) {
      const rate = stationRate(kind, config);
      stations[kind] = {
        item: STATION_ITEMS[kind].item,
        pending: this.pending[kind],
        progressMs: Math.round(this.progress[kind]),
        cap: rate?.cap ?? 0,
        intervalMs: rate?.intervalMs ?? null,
        perHour: rate?.perHour ?? 0,
      };
    }
    return { at: Date.now(), stations };
  }

  private advanceAll(ms: number) {
    const gained = emptyCounts();
    const config = this.stations.snapshot();
    for (const kind of PRODUCTION_STATIONS) {
      const rate = stationRate(kind, config);
      if (!rate) {
        this.progress[kind] = 0;
        continue;
      }
      const { intervalMs, cap } = rate;
      let pending = Math.min(this.pending[kind], cap);
      let progress = this.progress[kind];
      if (progress >= intervalMs) {
        const extra = Math.floor(progress / intervalMs);
        progress -= extra * intervalMs;
        const add = Math.min(extra, cap - pending);
        pending += add;
        gained[kind] += add;
      }
      if (pending >= cap) {
        this.pending[kind] = cap;
        this.progress[kind] = 0;
        continue;
      }
      const remainingMs = (cap - pending) * intervalMs - progress;
      const usable = Math.min(ms, Math.max(0, remainingMs));
      const total = progress + usable;
      const units = Math.floor(total / intervalMs);
      if (units > 0) {
        const add = Math.min(units, cap - pending);
        pending += add;
        gained[kind] += add;
        progress = total - units * intervalMs;
      } else {
        progress = total;
      }
      if (pending >= cap) {
        this.pending[kind] = cap;
        this.progress[kind] = 0;
      } else {
        this.pending[kind] = pending;
        this.progress[kind] = progress;
      }
    }
    return gained;
  }
}
