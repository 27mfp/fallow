import type { Models } from '../assets';
import { button, el, formatNumber, get, image, replaceContents, setPressed } from '../dom';
import type { Inventory } from '../inventory';
import { ITEM_IDS, ITEMS, type ItemId } from '../items';
import { CURRENCY, type BlackMarket } from '../market';
import { getItemIcon } from './icons/item-thumbnails';
import { icon, type UiIcon } from './icons/ui-glyphs';

export interface MarketCallbacks {
  buy: (id: ItemId, qty: number) => void;
  sell: (id: ItemId, qty: number) => void;
}

function statChip(name: UiIcon, value: string, className: string, label: string) {
  const chip = el('span', '', `market-chip ${className}`);
  chip.append(icon(name), el('span', value));
  chip.setAttribute('aria-label', label);
  chip.title = label;
  return chip;
}

/** Black Market by radio: buy list with stock and sell list from the inventory. */
export class MarketPanel {
  models: Models | null = null;
  private root = get('market');
  private list = get('market-list');
  private status = get('market-status');
  private tab: 'buy' | 'sell' = 'buy';
  private revision = -1;

  constructor(private inventory: Inventory, private market: BlackMarket, private callbacks: MarketCallbacks) {
    get('market-close').append(icon('close'));
    get('market-close').addEventListener('click', () => this.close());
    get('market-tab-buy').prepend(icon('cart'));
    get('market-tab-sell').prepend(icon('sell'));
    for (const tab of ['buy', 'sell'] as const) {
      get(`market-tab-${tab}`).addEventListener('click', () => {
        this.tab = tab;
        this.revision = -1;
        this.render();
      });
    }
  }

  get isOpen() { return !this.root.hidden; }

  open() {
    this.root.hidden = false;
    this.revision = -1;
    this.render();
  }

  close() {
    this.root.hidden = true;
  }

  /** Redraws only when the market changes (buy, sell or daily restock). */
  refresh() {
    if (!this.isOpen || this.revision === this.market.revision) return;
    this.render();
  }

  private render() {
    this.revision = this.market.revision;
    setPressed(get('market-tab-buy'), this.tab === 'buy');
    setPressed(get('market-tab-sell'), this.tab === 'sell');
    const balance = formatNumber(this.inventory.countItem(CURRENCY));
    const reputation = this.market.reputation;
    this.status.replaceChildren(
      statChip('coin', balance, 'market-balance', `Balance: ${balance} coins`),
      statChip('star', `${reputation}/5`, 'market-reputation', `Reputation: ${reputation}/5`),
    );
    replaceContents(this.list, this.tab === 'buy' ? this.buyRows() : this.sellRows());
  }

  private icon(id: string) { return getItemIcon(id, this.models); }

  private buyRows() {
    return this.market.listings().map(listing => {
      const price = this.market.buyPriceOf(listing);
      const stock = this.market.stockOf(listing.id);
      const name = ITEMS[listing.id].name;
      const row = el('article', '', stock ? 'market-row' : 'market-row sold-out');
      row.dataset.item = listing.id;
      const info = el('div', '', 'market-info');
      const meta = el('div', '', 'market-meta');
      meta.append(
        statChip('coin', String(price), 'market-price', `${price} coins`),
        statChip('box', stock ? String(stock) : 'Out', stock ? 'market-stock' : 'market-stock empty',
          stock ? `${stock} in stock` : 'Sold out'),
      );
      info.append(el('strong', name), meta);
      const actions = el('div', '', 'market-actions');
      const buyOne = button('', () => this.callbacks.buy(listing.id, 1), `market-buy-${listing.id}`, !stock);
      buyOne.append(icon('cart'), el('span', '1'));
      buyOne.setAttribute('aria-label', `Buy 1 ${name}`);
      buyOne.title = `Buy 1 · ${price} coins`;
      const buyAll = button('', () => this.callbacks.buy(listing.id, Math.max(1, stock)), `market-buy-all-${listing.id}`, !stock);
      buyAll.append(icon('cart'), el('span', 'All'));
      buyAll.setAttribute('aria-label', `Buy all ${name}`);
      buyAll.title = `Buy all · ${price} coins each`;
      actions.append(buyOne, buyAll);
      row.append(image(this.icon(listing.id)), info, actions);
      return row;
    });
  }

  private sellRows() {
    const rows: HTMLElement[] = [];
    for (const id of ITEM_IDS) {
      const count = this.inventory.storedCount(id);
      if (!count) continue;
      const price = this.market.sellPriceOf(id);
      const name = ITEMS[id].name;
      const row = el('article', '', price === null ? 'market-row unsellable' : 'market-row');
      row.dataset.item = id;
      const info = el('div', '', 'market-info');
      const meta = el('div', '', 'market-meta');
      meta.append(
        statChip('backpack', String(count), 'market-count', `${count} in inventory`),
        price === null
          ? statChip('lock', 'No buyer', 'market-price none', 'No buyer')
          : statChip('coin', String(price), 'market-price', `${price} coins each`),
      );
      info.append(el('strong', name), meta);
      const actions = el('div', '', 'market-actions');
      const sellOne = button('', () => this.callbacks.sell(id, 1), `market-sell-${id}`, price === null);
      sellOne.append(icon('sell'), el('span', '1'));
      sellOne.setAttribute('aria-label', `Sell 1 ${name}`);
      sellOne.title = price === null ? 'No buyer' : `Sell 1 · ${price} coins`;
      const sellAll = button('', () => this.callbacks.sell(id, count), `market-sell-all-${id}`, price === null);
      sellAll.append(icon('sell'), el('span', 'All'));
      sellAll.setAttribute('aria-label', `Sell all ${name}`);
      sellAll.title = price === null ? 'No buyer' : `Sell all · ${price} coins each`;
      actions.append(sellOne, sellAll);
      row.append(image(this.icon(id)), info, actions);
      rows.push(row);
    }
    if (!rows.length) rows.push(el('p', 'You have no items to sell.', 'empty-copy'));
    return rows;
  }
}
