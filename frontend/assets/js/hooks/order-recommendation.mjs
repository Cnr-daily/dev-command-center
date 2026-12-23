import * as terminalApi from '../api/terminal.mjs?v=2';

const POLL_MS = 1500;
const MAX_WAIT_MS = 130000;

export function mountRecommendation({ ui, getDesk, getTicket, applyRecommendation }) {
  let recommendation = null;
  let loading = false;
  let jobId = null;
  let requestId = 0;

  function setStatus(message, tone = 'neutral') {
    if (!ui.recommendStatus) return;
    ui.recommendStatus.textContent = message;
    ui.recommendStatus.classList.toggle('is-error', tone === 'error');
    ui.recommendStatus.classList.toggle('is-ok', tone === 'ok');
  }

  function ticketReady() {
    const desk = getDesk?.();
    const ticket = getTicket?.();
    return Boolean(desk?.y?.length && desk?.x?.length && ticket?.symbol);
  }

  function sync() {
    if (ui.recommendButton) ui.recommendButton.disabled = loading || !ticketReady();
    if (!loading && !recommendation && ui.recommendStatus && !ui.recommendStatus.classList.contains('is-error')) {
      setStatus('Ask Hermes for a paper order recommendation for the current ticket.');
    }
  }

  function renderOrder(order) {
    if (ui.recommendSymbol) ui.recommendSymbol.textContent = order.symbol;
    if (ui.recommendSide) ui.recommendSide.textContent = order.side === 'sell' ? 'Sell' : 'Buy';
    if (ui.recommendQty) ui.recommendQty.textContent = String(order.qty);
    if (ui.recommendType) ui.recommendType.textContent = String(order.order_type || '').toUpperCase();
    const price = order.order_type === 'limit' ? order.limit_price : order.order_type === 'stop' ? order.stop_price : null;
    if (ui.recommendPrice) {
      ui.recommendPrice.textContent =
        price === null || price === undefined ? '—' : `$${Number(price).toFixed(2)}`;
    }
    if (ui.recommendTif) ui.recommendTif.textContent = String(order.time_in_force || 'day').toUpperCase();
    if (ui.recommendRationale) ui.recommendRationale.textContent = order.rationale || 'No rationale provided.';
    if (ui.recommendRisks) {
      ui.recommendRisks.replaceChildren();
      for (const risk of order.risks || []) {
        const item = document.createElement('li');
        item.textContent = risk;
        ui.recommendRisks.append(item);
      }
    }
    if (ui.recommendApply) ui.recommendApply.disabled = false;
  }

  function render(body, note = '') {
    recommendation = body;
    const hasOrder = Boolean(body.recommended_order);
    if (ui.recommendAction) ui.recommendAction.textContent = body.action || '—';
    if (ui.recommendConfidence) {
      const confidence = Number(body.confidence);
      ui.recommendConfidence.textContent = Number.isFinite(confidence)
        ? `Confidence ${Math.round(confidence * 100)}%`
        : 'Confidence —';
    }
    if (ui.recommendSource) {
      const source = hasOrder
        ? (body.source === 'hermes' ? 'Hermes · solar-mini-4-5 · ultra' : 'Deterministic fallback · Hermes unavailable')
        : 'Deterministic research · no trade';
      ui.recommendSource.textContent = `${source}${note ? ` · ${note}` : ''}`;
    }
    if (ui.recommendationBody) ui.recommendationBody.hidden = false;
    if (hasOrder) {
      renderOrder(body.recommended_order);
      return true;
    }
    if (ui.recommendSymbol) ui.recommendSymbol.textContent = '—';
    if (ui.recommendSide) ui.recommendSide.textContent = '—';
    if (ui.recommendQty) ui.recommendQty.textContent = '—';
    if (ui.recommendType) ui.recommendType.textContent = '—';
    if (ui.recommendPrice) ui.recommendPrice.textContent = '—';
    if (ui.recommendTif) ui.recommendTif.textContent = '—';
    if (ui.recommendRationale) ui.recommendRationale.textContent = body.rationale || 'No order recommended.';
    if (ui.recommendRisks) {
      ui.recommendRisks.replaceChildren();
      const item = document.createElement('li');
      item.textContent = (body.risks || ['No order was recommended.'])[0];
      ui.recommendRisks.append(item);
    }
    if (ui.recommendApply) ui.recommendApply.disabled = true;
    return false;
  }

  async function request() {
    if (loading) return;
    if (!ticketReady()) {
      setStatus('Load a pair and run the quant lab first, then choose an Alpaca stock for the ticket.', 'error');
      return;
    }
    const desk = getDesk();
    const ticket = getTicket();
    const request = ++requestId;
    loading = true;
    if (ui.recommendButton) ui.recommendButton.disabled = true;
    setStatus('Researching a paper recommendation with Hermes…');
    const startedAt = Date.now();
    const payload = {
      prices_y: desk.y,
      prices_x: desk.x,
      window: 30,
      pair: desk.pair || ui.pairInput?.value?.trim() || 'Y/X',
      symbol: ticket.symbol,
      side: ticket.side,
      qty: ticket.qty,
      order_type: ticket.orderType,
      limit_price: ticket.orderType === 'limit' ? ticket.limitPrice : undefined,
      stop_price: ticket.orderType === 'stop' ? ticket.limitPrice : undefined,
      time_in_force: 'day',
      initial_investment: 1000,
    };
    try {
      const response = await terminalApi.hermesRecommend(payload);
      const body = response.data;
      if (request !== requestId) return;
      if (body.state === 'ready' && body.recommendation) {
        const hasOrder = render(body.recommendation);
        setStatus(
          hasOrder
            ? 'Recommendation ready. Apply it to the ticket, review it, then place the paper order.'
            : 'Research recommends no trade; no paper order to apply.',
          'ok',
        );
        return;
      }
      if (body.state === 'blocked' || body.state === 'invalid_request' || body.state === 'error') {
        setStatus(`Recommendation unavailable: ${body.message || body.state}`, 'error');
        return;
      }
      if (!body.job_id) throw new Error(body.message || body.state || 'No recommendation job was returned.');
      jobId = body.job_id;
      const deadline = Date.now() + MAX_WAIT_MS;
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
        if (request !== requestId) return;
        let statusBody;
        try {
          const statusResponse = await terminalApi.hermesRecommendStatus(jobId);
          statusBody = statusResponse.data;
        } catch (error) {
          setStatus(`Recommendation status unavailable: ${error.message}`, 'error');
          return;
        }
        if (!statusBody) {
          setStatus('Recommendation status became unavailable.', 'error');
          return;
        }
        if (statusBody.state === 'ready') {
          if (statusBody.recommendation) {
            const hasOrder = render(statusBody.recommendation);
            setStatus(
              hasOrder
                ? 'Recommendation ready. Apply it to the ticket, review it, then place the paper order.'
                : 'Research recommends no trade; no paper order to apply.',
              'ok',
            );
          } else if (statusBody.fallback) {
            render(statusBody.fallback, 'Hermes fallback');
            setStatus('Hermes did not return a structured proposal; the deterministic fallback is shown. Review before applying.', 'error');
          } else {
            setStatus(statusBody.recommendation_error || 'No recommendation was returned.', 'error');
          }
          return;
        }
        if (statusBody.state === 'error') {
          if (statusBody.fallback) {
            render(statusBody.fallback, 'Hermes unavailable');
            setStatus(`Hermes failed (${statusBody.error || 'unknown error'}); the deterministic fallback is shown.`, 'error');
          } else {
            setStatus(`Recommendation failed: ${statusBody.error || 'unknown error'}`, 'error');
          }
          return;
        }
        setStatus(`Researching recommendation… ${Math.round((Date.now() - startedAt) / 1000)}s`);
      }
      setStatus('The recommendation is still running; try again shortly.', 'error');
    } catch (error) {
      if (request === requestId) setStatus(`Recommendation failed: ${error.message}`, 'error');
    } finally {
      if (request === requestId) {
        loading = false;
        if (ui.recommendButton) ui.recommendButton.disabled = !ticketReady();
      }
    }
  }

  function apply() {
    const order = recommendation?.recommended_order;
    if (!order) {
      setStatus('Apply a recommended order first.', 'error');
      return;
    }
    const result = applyRecommendation(order);
    if (result?.ok) {
      setStatus('Recommendation applied to the ticket. Review the details, then place the paper order.', 'ok');
    } else {
      setStatus(result?.message || 'The recommendation could not be applied.', 'error');
    }
  }

  function dismiss() {
    recommendation = null;
    if (ui.recommendationBody) ui.recommendationBody.hidden = true;
    if (ui.recommendApply) ui.recommendApply.disabled = true;
    setStatus('Ask Hermes for a paper order recommendation for the current ticket.');
  }

  ui.recommendButton?.addEventListener('click', request);
  ui.recommendApply?.addEventListener('click', apply);
  ui.recommendDismiss?.addEventListener('click', dismiss);

  return { request, apply, dismiss, sync };
}
