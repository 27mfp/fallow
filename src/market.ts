import { ITEMS, type ItemId } from './items';
import type { Inventory } from './inventory';

// O mercado negro usa a moeda cripto (`crypto_coin`) como dinheiro: já existe no
// catálogo, no loot, nos ícones e no save, e o saldo vive no inventário.
export const CURRENCY: ItemId = 'crypto_coin';

/** Duração do dia de jogo em segundos, igual ao `dayLengthSeconds` da atmosfera. */
export const MARKET_DAY_SECONDS = 480;

export interface MarketListing {
  id: ItemId;
  /** Preço base em moedas, antes do desconto de reputação. */
  price: number;
  /** Stock máximo por dia. */
  stock: number;
}

/** Catálogo de compra: stock limitado por artigo e reposto ao virar o dia. */
const BUY_STOCK: readonly MarketListing[] = [
  { id: 'ammo_box', price: 15, stock: 5 },
  { id: 'bandage', price: 6, stock: 6 },
  { id: 'medkit', price: 22, stock: 3 },
  { id: 'food_can', price: 5, stock: 6 },
  { id: 'water_bottle', price: 5, stock: 6 },
  { id: 'circuit_board', price: 8, stock: 6 },
  { id: 'gunpowder', price: 7, stock: 5 },
  { id: 'lockpick_set', price: 25, stock: 2 },
  { id: 'pistol', price: 80, stock: 1 },
  { id: 'shotgun', price: 110, stock: 1 },
  { id: 'armor_vest', price: 95, stock: 1 },
  { id: 'battery', price: 18, stock: 2 },
  { id: 'fuel_can', price: 20, stock: 2 },
];

/** Preço de venda por unidade. O que não está aqui não tem comprador. */
const SELL_PRICES: Partial<Record<ItemId, number>> = {
  // Loot de valor.
  gpu: 55, laptop: 40, drug_pack: 30, drug_plant: 8, blueprint: 35, book: 6, key: 3,
  weapon_scope: 20, weapon_silencer: 18, molotov: 10, flashlight: 7, lockpick_set: 12,
  // Armas.
  knife: 10, melee_axe: 14, wooden_bat: 8, barbed_bat: 12, pistol: 35, shotgun: 50, rifle: 60,
  // Consumíveis.
  food_can: 2, water_bottle: 2, cooked_meal: 3, medkit: 10, bandage: 4,
  // Materiais.
  wood_planks: 2, nails_box: 2, duct_tape: 2, cloth_rags: 1, rope: 3, wire_spool: 4,
  circuit_board: 4, steel_pipe: 5, gunpowder: 3, alcohol_bottle: 4, seeds_pack: 2,
  hammer: 5, wrench: 6, scrap_parts: 3, ammo_box: 7, battery: 8, fuel_can: 10, tire: 12,
  barbed_wire: 3, barrel: 6, water_collector: 30, generator: 45,
  // Vestuário.
  tshirt: 3, tactical_jacket: 15, jeans: 5, police_pants: 10, tactical_pouch: 8, chest_rig: 18,
  armor_vest: 40, small_bag: 8, backpack: 12, large_backpack: 20, boots: 8, sneakers: 5,
  belt: 4, beanie: 2, cap: 2, boonie_hat: 3, sunglasses: 3, balaclava: 3,
};

const MAX_REPUTATION = 5;
/** Moedas negociadas necessárias para subir um ponto de reputação. */
const REPUTATION_STEP = 250;
/** Desconto na compra e bónus na venda por ponto de reputação. */
const REPUTATION_PRICE_BONUS = 0.02;
/** XP de Comércio por unidade comprada ou vendida. */
const TRADING_XP_PER_UNIT = 3;

export interface TradeResult {
  ok: boolean;
  count: number;
  message: string;
  xp: number;
}

export interface MarketSaved {
  elapsed?: number;
  stock?: Record<string, number>;
  traded?: number;
}

export class BlackMarket {
  private elapsed = 0;
  private stock = new Map<ItemId, number>(BUY_STOCK.map(listing => [listing.id, listing.stock]));
  private traded = 0;
  revision = 0;

  constructor(saved?: unknown) {
    if (!saved || typeof saved !== 'object') return;
    const data = saved as MarketSaved;
    if (typeof data.elapsed === 'number' && Number.isFinite(data.elapsed) && data.elapsed >= 0) this.elapsed = data.elapsed;
    if (typeof data.traded === 'number' && Number.isFinite(data.traded) && data.traded >= 0) this.traded = data.traded;
    if (data.stock && typeof data.stock === 'object') {
      for (const listing of BUY_STOCK) {
        const left = data.stock[listing.id];
        if (Number.isSafeInteger(left) && left >= 0 && left <= listing.stock) this.stock.set(listing.id, left);
      }
    }
  }

  get day() { return Math.floor(this.elapsed / MARKET_DAY_SECONDS); }
  get reputation() { return Math.min(MAX_REPUTATION, Math.floor(this.traded / REPUTATION_STEP)); }

  /** Avança o relógio do mercado e repõe o stock ao virar o dia. */
  update(dt: number) {
    if (dt <= 0) return;
    const day = this.day;
    this.elapsed += dt;
    if (this.day !== day) this.restock();
  }

  /** Salta para o início de um dia (ferramenta de diagnóstico). */
  advanceToDay(day: number) {
    if (!Number.isSafeInteger(day) || day <= this.day) return;
    this.elapsed = day * MARKET_DAY_SECONDS;
    this.restock();
  }

  private restock() {
    for (const listing of BUY_STOCK) this.stock.set(listing.id, listing.stock);
    this.revision++;
  }

  listings() { return BUY_STOCK; }
  stockOf(id: ItemId) { return this.stock.get(id) ?? 0; }

  buyPriceOf(listing: MarketListing) {
    return Math.max(1, Math.ceil(listing.price * (1 - REPUTATION_PRICE_BONUS * this.reputation)));
  }

  /** Preço de venda por unidade, ou null quando o artigo não tem comprador. */
  sellPriceOf(id: ItemId): number | null {
    const base = SELL_PRICES[id];
    return base ? Math.max(1, Math.floor(base * (1 + REPUTATION_PRICE_BONUS * this.reputation))) : null;
  }

  buy(id: ItemId, qty: number, inventory: Inventory): TradeResult {
    const listing = BUY_STOCK.find(candidate => candidate.id === id);
    if (!listing) return this.reject('O mercado não vende isto.');
    const price = this.buyPriceOf(listing);
    let bought = 0;
    let reason = '';
    for (let i = 0; i < qty; i++) {
      if (this.stockOf(id) < 1) {
        reason = 'Stock esgotado.';
        break;
      }
      if (!inventory.exchange([{ itemId: CURRENCY, qty: price }], { itemId: id, qty: 1 })) {
        reason = inventory.countItem(CURRENCY) < price
          ? 'Sem moedas suficientes.'
          : 'Sem slots livres ou acima do limite de peso.';
        break;
      }
      this.stock.set(id, this.stockOf(id) - 1);
      bought++;
    }
    if (!bought) return this.reject(reason || 'Nada comprado.');
    return this.register(`Comprado · ${bought}× ${ITEMS[id].name}`, price * bought, bought);
  }

  sell(id: ItemId, qty: number, inventory: Inventory): TradeResult {
    const price = this.sellPriceOf(id);
    if (price === null) return this.reject('Sem comprador para este item.');
    const owned = inventory.storedCount(id);
    let sold = 0;
    let reason = '';
    for (let i = 0; i < qty && sold < owned; i++) {
      if (!inventory.exchange([{ itemId: id, qty: 1 }], { itemId: CURRENCY, qty: price })) {
        reason = 'Sem slots livres para as moedas.';
        break;
      }
      sold++;
    }
    if (!sold) return this.reject(reason || 'Nada vendido.');
    return this.register(`Vendido · ${sold}× ${ITEMS[id].name}`, price * sold, sold);
  }

  private reject(message: string): TradeResult {
    return { ok: false, count: 0, message, xp: 0 };
  }

  private register(message: string, value: number, units: number): TradeResult {
    const before = this.reputation;
    this.traded += value;
    this.revision++;
    const after = this.reputation;
    return {
      ok: true,
      count: units,
      message: after > before ? `${message} · Reputação ${after}/${MAX_REPUTATION}` : message,
      xp: units * TRADING_XP_PER_UNIT,
    };
  }

  snapshot(): MarketSaved {
    return { elapsed: this.elapsed, stock: Object.fromEntries(this.stock), traded: this.traded };
  }
}
