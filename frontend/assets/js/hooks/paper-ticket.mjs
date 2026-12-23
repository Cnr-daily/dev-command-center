import * as terminalApi from '../api/terminal.mjs?v=2';
import * as view from './desk-view.mjs?v=6';
import { mountAssetList } from './asset-list.mjs?v=1';
import { mountRecommendation } from './order-recommendation.mjs?v=2';

export function mountPaperTicket({ ui, getDesk, onChange, setToast }) {
  let assetList = null;
  let recommendation = null;
  let orderType = 'market';
  let side = 'buy';
  let orderResult = '';
  let orderResultOk = false;
  let submitting = false;

  const ORDER_TYPES = new Set(['market', 'limit', 'stop']);

  function setOrderStatus(message, tone = 'neutral') {
    if (!ui.ticketOrderStatus) return;
    ui.ticketOrderStatus.textContent = message;
    ui.ticketOrderStatus.classList.toggle('is-error', tone === 'error');
    ui.ticketOrderStatus.classList.toggle('is-ok', tone === 'ok');
  }

  function setAssetStatus(message, tone = 'neutral') {
    if (!ui.ticketAssetStatus) return;
    ui.ticketAssetStatus.textContent = message;
    ui.ticketAssetStatus.classList.toggle('is-error', tone === 'error');
    ui.ticketAssetStatus.classList.toggle('is-ok', tone === 'ok');
  }

  function setStockStatus(message, tone = 'neutral') {
    if (!ui.stockStatus) return;
    ui.stockStatus.textContent = message;
    ui.stockStatus.classList.toggle('is-error', tone === 'error');
    ui.stockStatus.classList.toggle('is-ok', tone === 'ok');
  }

  function updateOrderState() {
    if (!ui.ticketPlaceOrder) return;
    const symbol = ui.ticketAsset?.value?.trim().toUpperCase() || '';
    const quantity = Number(ui.ticketQty?.value);
    const price = Number(ui.ticketLimitPrice?.value);
    const assets = assetList?.getAssets() || [];
    const assetLoading = Boolean(assetList?.isAssetLoading?.());
    const desk = getDesk();
    let reason = '';
    if (submitting) reason = 'Submitting paper order…';
    else if (!desk?.y?.length) reason = 'Load a pair and run the quant lab first.';
    else if (assetLoading) reason = 'Loading Alpaca orderable stocks…';
    else if (!assets.length) reason = 'Alpaca orderable stocks are unavailable; check the paper credentials.';
    else if (!assets.some((asset) => asset.symbol === symbol)) reason = 'Choose an Alpaca orderable stock from the list.';
    else if (!Number.isFinite(quantity) || quantity <= 0) reason = 'Enter a quantity greater than zero.';
    else if (orderType !== 'market' && (!Number.isFinite(price) || price <= 0)) reason = 'Enter a limit or stop price.';

    if (ui.ticketLimitPrice) ui.ticketLimitPrice.disabled = orderType === 'market';
    if (orderResult) {
      setOrderStatus(orderResult, orderResultOk ? 'ok' : 'error');
      ui.ticketPlaceOrder.disabled = submitting || orderResultOk;
    } else {
      setOrderStatus(reason || 'Paper order ready.', reason ? 'error' : 'ok');
      ui.ticketPlaceOrder.disabled = submitting || Boolean(reason);
    }
    recommendation?.sync?.();
  }

  function clearResult() {
    orderResult = '';
    orderResultOk = false;
    updateOrderState();
  }

  function adjustQuantity(delta) {
    const current = Number(ui.ticketQty?.value);
    const next = Math.max(0, Math.min(1_000_000, (Number.isFinite(current) ? current : 0) + delta));
    ui.ticketQty.value = String(Number.isInteger(next) ? next : next.toFixed(2).replace(/0+$/, '').replace(/\.$/, ''));
    clearResult();
  }

  function applyRecommendation(order) {
    if (!order?.symbol) return { ok: false, message: 'The recommendation has no symbol.' };
    const symbol = String(order.symbol).toUpperCase();
    assetList?.addAsset({ symbol, name: 'Hermes recommended' });
    if (ui.ticketAsset) ui.ticketAsset.value = symbol;
    side = order.side === 'sell' ? 'sell' : 'buy';
    ui.ticketSideBuy?.classList.toggle('is-active', side === 'buy');
    ui.ticketSideSell?.classList.toggle('is-active', side === 'sell');
    orderType = ORDER_TYPES.has(order.order_type) ? order.order_type : 'market';
    ui.ticketOrderType?.forEach((button) => button.classList.toggle('is-active', button.dataset.orderType === orderType));
    ui.ticketQty.value = String(order.qty);
    if (orderType === 'limit') ui.ticketLimitPrice.value = order.limit_price ?? '';
    else if (orderType === 'stop') ui.ticketLimitPrice.value = order.stop_price ?? '';
    else ui.ticketLimitPrice.value = '';
    clearResult();
    updateOrderState();
    return { ok: true, message: 'Recommendation applied to the ticket.' };
  }

  assetList = mountAssetList({
    ui,
    setAssetStatus,
    setStockStatus,
    onOrderStateChange: updateOrderState,
    onAssetsReady: () => {
      if (ui.candlesState?.textContent === 'WAITING' && ui.stockY?.value === 'BTC/USDT' && ui.stockX?.value === 'ETH/USDT') {
        loadCandles();
      }
    },
  });

  recommendation = mountRecommendation({
    ui,
    getDesk,
    getTicket: () => ({
      symbol: ui.ticketAsset?.value?.trim().toUpperCase() || '',
      side,
      qty: Number(ui.ticketQty?.value),
      orderType,
      limitPrice: ui.ticketLimitPrice?.value,
    }),
    applyRecommendation,
  });

  async function loadCandles() {
    const ySymbol = ui.stockY?.value?.trim().toUpperCase() || '';
    const xSymbol = ui.stockX?.value?.trim().toUpperCase() || '';
    if (!ySymbol || !xSymbol) {
      setStockStatus('Choose two Alpaca assets first.', 'error');
      return;
    }
    if (ui.candlesState) ui.candlesState.textContent = 'LOADING';
    setStockStatus(`Loading ${ySymbol}/${xSymbol} 1D candles…`);
    try {
      const [yResponse, xResponse] = await Promise.all([
        terminalApi.candles({ symbol: ySymbol, timeframe: '1Day', limit: 120 }),
        terminalApi.candles({ symbol: xSymbol, timeframe: '1Day', limit: 120 }),
      ]);
      const yBody = yResponse.data;
      const xBody = xResponse.data;
      if (yBody.state !== 'ready' || xBody.state !== 'ready') {
        throw new Error(yBody.message || yBody.error || yBody.state || 'Candle data was unavailable.');
      }
      const yClose = yBody.candles.map((candle) => Number(candle.c)).filter(Number.isFinite);
      const xClose = xBody.candles.map((candle) => Number(candle.c)).filter(Number.isFinite);
      const length = Math.min(yClose.length, xClose.length);
      if (length < 25) throw new Error('Each stock needs at least 25 candles.');
      const y = yClose.slice(-length);
      const x = xClose.slice(-length);
      ui.yInput.value = y.join('\n');
      ui.xInput.value = x.join('\n');
      ui.pairInput.value = `${ySymbol}/${xSymbol}`;
      if (ui.ticketAsset && assetList?.isAssetKnown(ySymbol)) ui.ticketAsset.value = ySymbol;
      view.renderCandles(ui.candlesCanvas, yBody.candles);
      if (ui.candlesMeta) ui.candlesMeta.textContent = `${ySymbol} · 1D · ${yBody.count} candles`;
      if (ui.candlesState) ui.candlesState.textContent = 'READY';
      setStockStatus(`${ySymbol}/${xSymbol} · ${length} aligned candles · ready`, 'ok');
      onChange();
    } catch (error) {
      if (ui.candlesState) ui.candlesState.textContent = 'ERROR';
      setStockStatus(`Candle load failed: ${error.message}`, 'error');
    }
  }

  async function submitOrder() {
    updateOrderState();
    if (ui.ticketPlaceOrder?.disabled) return;
    const symbol = ui.ticketAsset?.value?.trim().toUpperCase() || '';
    const quantity = Number(ui.ticketQty?.value);
    const payload = { symbol, qty: quantity, side, type: orderType };
    if (orderType === 'limit') payload.limit_price = Number(ui.ticketLimitPrice.value);
    if (orderType === 'stop') payload.stop_price = Number(ui.ticketLimitPrice.value);
    submitting = true;
    orderResult = '';
    orderResultOk = false;
    updateOrderState();
    try {
      const response = await terminalApi.placeOrder(payload);
      const body = response.data;
      if (body.state === 'accepted' && body.order) {
        const order = body.order;
        orderResult = `Paper order ${order.id || 'submitted'} · ${order.status || 'accepted'} · ${order.symbol || symbol} ${order.side || side} ${order.qty ?? quantity}`;
        orderResultOk = true;
        setToast(`Paper order submitted · ${order.status || 'accepted'}`);
      } else {
        const message = body.error || body.message || body.state || 'The paper order was not accepted.';
        orderResult = `Paper order not placed: ${message}`;
        orderResultOk = false;
        setToast(`Paper order not placed: ${message}`, true);
      }
    } catch (error) {
      orderResult = `Paper order failed: ${error.message}`;
      orderResultOk = false;
      setToast(`Paper order failed: ${error.message}`, true);
    } finally {
      submitting = false;
      updateOrderState();
    }
  }

  // The asset list owns the debounced symbol filter.
  ui.ticketAsset?.addEventListener('change', clearResult);
  ui.ticketSideBuy?.addEventListener('click', () => {
    side = 'buy';
    ui.ticketSideBuy?.classList.add('is-active');
    ui.ticketSideSell?.classList.remove('is-active');
    clearResult();
  });
  ui.ticketSideSell?.addEventListener('click', () => {
    side = 'sell';
    ui.ticketSideSell?.classList.add('is-active');
    ui.ticketSideBuy?.classList.remove('is-active');
    clearResult();
  });
  ui.ticketOrderType?.forEach((button) => {
    button.addEventListener('click', () => {
      orderType = button.dataset.orderType || 'market';
      ui.ticketOrderType.forEach((item) => item.classList.toggle('is-active', item === button));
      if (orderType === 'market') ui.ticketLimitPrice.value = '';
      clearResult();
    });
  });
  ui.ticketQty?.addEventListener('input', clearResult);
  ui.ticketQtyMinus?.addEventListener('click', () => adjustQuantity(-1));
  ui.ticketQtyPlus?.addEventListener('click', () => adjustQuantity(1));
  ui.ticketLimitPrice?.addEventListener('input', clearResult);
  ui.ticketPlaceOrder?.addEventListener('click', submitOrder);
  ui.loadCandlesButton?.addEventListener('click', loadCandles);

  updateOrderState();

  return {
    init: () => {
      updateOrderState();
    },
    syncOrderState: updateOrderState,
    setWorking: (message) => setOrderStatus(message, 'neutral'),
    setError: (message) => setOrderStatus(message, 'error'),
    recommendation,
  };
}