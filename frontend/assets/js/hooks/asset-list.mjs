import * as terminalApi from '../api/terminal.mjs?v=2';

const CRYPTO_PAIRS = [
  { symbol: 'BTC/USDT', name: 'Bitcoin / USD Tether' },
  { symbol: 'ETH/USDT', name: 'Ethereum / USD Tether' },
];

export function mountAssetList({ ui, setAssetStatus, setStockStatus, onOrderStateChange, onAssetsReady }) {
  let assets = [];
  let assetLoading = false;
  let assetRequest = 0;
  let filterTimer = null;
  let initialized = false;

  function cryptoMatches(query) {
    return CRYPTO_PAIRS.filter((pair) => {
      if (!query) return true;
      return pair.symbol.toUpperCase().includes(query) || pair.name.toUpperCase().includes(query);
    });
  }

  function populateSelect(select, placeholder, preserve, cryptoPairs) {
    if (!select) return;
    const previous = select.value;
    const options = [new Option(placeholder, '')];
    for (const asset of assets) {
      options.push(new Option(`${asset.symbol} · ${asset.name || asset.exchange || 'Alpaca'}`, asset.symbol));
    }
    for (const pair of cryptoPairs || []) {
      if (!assets.some((asset) => asset.symbol === pair.symbol)) {
        options.push(new Option(`${pair.symbol} · ${pair.name}`, pair.symbol));
      }
    }
    const known = (symbol) =>
      assets.some((asset) => asset.symbol === symbol) ||
      (cryptoPairs || []).some((pair) => pair.symbol === symbol);
    if (preserve && !known(preserve)) options.unshift(new Option(`${preserve} (current)`, preserve));
    select.replaceChildren(...options);
    if (preserve && (known(preserve) || preserve === previous)) select.value = preserve;
  }

  function renderSelects({ query, preserveTicket, preserveY, preserveX }) {
    const crypto = cryptoMatches(query);
    populateSelect(ui.ticketAsset, 'Choose an Alpaca asset', preserveTicket, []);
    populateSelect(ui.stockY, 'Choose stock Y', preserveY, crypto);
    populateSelect(ui.stockX, 'Choose stock X', preserveX, crypto);
  }

  async function loadAssets(nextQuery = '') {
    const request = ++assetRequest;
    assetLoading = true;
    const ticketSelection = ui.ticketAsset?.value || '';
    const ySelection = ui.stockY?.value || '';
    const xSelection = ui.stockX?.value || '';
    if (ui.ticketAsset) ui.ticketAsset.replaceChildren(new Option('Loading assets…', ''));
    if (ui.stockY) ui.stockY.replaceChildren(new Option('Loading assets…', ''));
    if (ui.stockX) ui.stockX.replaceChildren(new Option('Loading assets…', ''));
    setAssetStatus('Loading Alpaca orderable assets…');
    onOrderStateChange?.();
    try {
      const response = await terminalApi.alpacaAssets({ limit: 250, query: nextQuery });
      if (request !== assetRequest) return;
      const body = response.data;
      if (body.state !== 'ready' || !Array.isArray(body.assets)) {
        throw new Error(body.message || body.error || body.note || body.state || 'The asset list was unavailable.');
      }
      assets = body.assets;
      const query = String(body.query || nextQuery || '').trim().toUpperCase();
      const crypto = cryptoMatches(query);
      const ticketKeep =
        ticketSelection && assets.some((asset) => asset.symbol === ticketSelection) ? ticketSelection : '';
      renderSelects({ query, preserveTicket: ticketKeep, preserveY: ySelection, preserveX: xSelection });
      if (!initialized && !query && !ui.stockY?.value && !ui.stockX?.value) {
        if (ui.stockY) ui.stockY.value = 'BTC/USDT';
        if (ui.stockX) ui.stockX.value = 'ETH/USDT';
      }
      if (!initialized && !query && !ui.ticketAsset?.value && assets.some((asset) => asset.symbol === 'AAPL')) {
        ui.ticketAsset.value = 'AAPL';
      }
      initialized = true;
      const total = Number(body.total || assets.length);
      if (query && assets.length === 0 && crypto.length === 0) {
        setAssetStatus(body.message || `No assets match ${query}`, 'error');
      } else if (query) {
        const cryptoNote = crypto.length ? ` + ${crypto.length} crypto desk pair${crypto.length === 1 ? '' : 's'}` : '';
        setAssetStatus(
          `${assets.length} matching equity/ETF${assets.length === 1 ? '' : 's'}${cryptoNote} for ${query}${body.truncated ? ' (first page)' : ''}`,
          'ok',
        );
      } else {
        setAssetStatus(
          `${assets.length} of ${total} orderable Alpaca assets loaded${body.truncated ? ' (first page)' : ''}`,
          'ok',
        );
      }
      onAssetsReady?.();
    } catch (error) {
      if (request !== assetRequest) return;
      assets = [];
      if (ui.ticketAsset) ui.ticketAsset.replaceChildren(new Option('No Alpaca assets available', ''));
      if (ui.stockY) ui.stockY.replaceChildren(new Option('No Alpaca assets available', ''));
      if (ui.stockX) ui.stockX.replaceChildren(new Option('No Alpaca assets available', ''));
      setAssetStatus(`Asset list unavailable: ${error.message}`, 'error');
      setStockStatus(`Asset list unavailable: ${error.message}`, 'error');
    } finally {
      if (request === assetRequest) {
        assetLoading = false;
        onOrderStateChange?.();
      }
    }
  }

  function addAsset(asset) {
    if (!asset?.symbol) return false;
    const symbol = String(asset.symbol).toUpperCase();
    if (assets.some((item) => item.symbol === symbol)) return false;
    assets.push({
      symbol,
      name: asset.name || 'Hermes recommended',
      exchange: asset.exchange || 'Alpaca',
      asset_class: asset.asset_class || 'us_equity',
    });
    assets.sort((left, right) => left.symbol.localeCompare(right.symbol));
    renderSelects({
      query: '',
      preserveTicket: ui.ticketAsset?.value || '',
      preserveY: ui.stockY?.value || '',
      preserveX: ui.stockX?.value || '',
    });
    setAssetStatus(`Added ${symbol} to the ticket list.`, 'ok');
    onOrderStateChange?.();
    return true;
  }

  ui.assetFilter?.addEventListener('input', () => {
    const query = (ui.assetFilter?.value || '').trim();
    clearTimeout(filterTimer);
    filterTimer = setTimeout(() => loadAssets(query), 300);
  });

  loadAssets('');

  return {
    getAssets: () => assets,
    isAssetKnown: (symbol) =>
      assets.some((asset) => asset.symbol === String(symbol || '').toUpperCase()),
    isAssetLoading: () => assetLoading,
    loadAssets,
    addAsset,
    refresh: () => loadAssets((ui.assetFilter?.value || '').trim()),
  };
}
