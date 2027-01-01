import type { Models } from '../assets';
import { button, el, formatNumber, get, image, replaceContents, setPressed } from '../dom';
import type { Inventory } from '../inventory';
import { ITEM_IDS, ITEMS, type ItemId } from '../items';
import { CURRENCY, type BlackMarket } from '../market';
import { getItemIcon } from './icons/item-thumbnails';
import { icon } from './icons/ui-glyphs';

export interface MarketCallbacks {
  buy: (id: ItemId, qty: number) => void;
  sell: (id: ItemId, qty: number) => void;
}

/** Mercado negro por rádio: lista de compra com stock e lista de venda do inventário. */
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

  /** Redesenha só quando o mercado muda (compra, venda ou reposição do dia). */
  refresh() {
    if (!this.isOpen || this.revision === this.market.revision) return;
    this.render();
  }

  private render() {
    this.revision = this.market.revision;
    setPressed(get('market-tab-buy'), this.tab === 'buy');
    setPressed(get('market-tab-sell'), this.tab === 'sell');
    this.status.replaceChildren(
      el('span', `Saldo: ${formatNumber(this.inventory.countItem(CURRENCY))} moedas`),
      el('span', `Reputação: ${this.market.reputation}/5`),
    );
    replaceContents(this.list, this.tab === 'buy' ? this.buyRows() : this.sellRows());
  }

  private icon(id: string) { return getItemIcon(id, this.models); }

  private buyRows() {
    return this.market.listings().map(listing => {
      const price = this.market.buyPriceOf(listing);
      const stock = this.market.stockOf(listing.id);
      const row = el('article', '', stock ? 'market-row' : 'market-row sold-out');
      row.dataset.item = listing.id;
      const info = el('div', '', 'market-info');
      info.append(
        el('strong', ITEMS[listing.id].name),
        el('small', stock ? `${price} moedas · stock ${stock}` : `${price} moedas · esgotado`, 'market-price'),
      );
      const actions = el('div', '', 'market-actions');
      actions.append(
        button('Comprar 1', () => this.callbacks.buy(listing.id, 1), `market-buy-${listing.id}`, !stock),
        button('Comprar tudo', () => this.callbacks.buy(listing.id, Math.max(1, stock)), `market-buy-all-${listing.id}`, !stock),
      );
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
      const row = el('article', '', price === null ? 'market-row unsellable' : 'market-row');
      row.dataset.item = id;
      const info = el('div', '', 'market-info');
      info.append(
        el('strong', ITEMS[id].name),
        el('small', `${count} no inventário`),
        el('small', price === null ? 'Sem comprador' : `${price} moedas cada`, 'market-price'),
      );
      const actions = el('div', '', 'market-actions');
      actions.append(
        button('Vender 1', () => this.callbacks.sell(id, 1), `market-sell-${id}`),
        button('Vender tudo', () => this.callbacks.sell(id, count), `market-sell-all-${id}`),
      );
      row.append(image(this.icon(id)), info, actions);
      rows.push(row);
    }
    if (!rows.length) rows.push(el('p', 'Não tens itens para vender.', 'empty-copy'));
    return rows;
  }
}
