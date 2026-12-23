import * as terminalApi from '../api/terminal.mjs?v=2';
import * as view from './desk-view.mjs?v=6';
import { mountPaperTicket } from './paper-ticket.mjs?v=4';

export function mountDesk(options) {
  const ui = options;
  let rows = [];
  let desk = null;
  let activeIndex = -1;
  let resizeTimer = null;
  let ticket;

  const state = () => ({ rows, activeIndex });
  const renderMatrix = () => view.renderMatrix(ui, state());
  const updateCharts = () => view.updateCharts(ui, desk);
  const updateDeskUI = () => view.updateDeskUI(ui, desk);
  const refreshTicket = () => {
    view.updateTicket(ui, desk);
    view.updateDepth(ui, desk);
    ticket?.syncOrderState();
  };
  const setToast = (message, isError = false) => view.setToast(message, isError);
  const formatStress = (body) => view.formatStress(desk, body);
  const formatDecision = (body) => view.formatDecision(body);

  ticket = mountPaperTicket({
    ui,
    getDesk: () => desk,
    onChange: () => refreshTicket(),
    setToast,
  });

  async function auditDesk() {
    if (!desk?.y?.length) {
      setToast('Load a pair first.', true);
      return;
    }
    ticket.setWorking('Stress testing…');
    try {
      const response = await terminalApi.stress({
        prices_y: desk.y,
        prices_x: desk.x,
        window: 30,
      });
      const result = response.data;
      if (result.state !== 'ready') throw new Error(result.message || result.state);
      desk.stress = result;
      if (rows[activeIndex]) rows[activeIndex].stress = result;
      updateDeskUI();
      refreshTicket();
      renderMatrix();
      if (ui.researchOutput) ui.researchOutput.textContent = formatStress(result);
      ui.openResearch?.('stress');
      setToast(`Stress complete · ${result.scenarios.length} scenarios`);
    } catch (error) {
      ticket.setError(`Stress failed: ${error.message}`);
      setToast(`Stress failed: ${error.message}`, true);
    }
  }

  async function decideDesk() {
    if (!desk?.y?.length) {
      setToast('Load a pair first.', true);
      return;
    }
    ticket.setWorking('Deciding…');
    try {
      const market = ui.marketSelect?.value || 'alpaca';
      const marketLabel = ui.marketSelect?.selectedOptions?.[0]?.textContent || 'Alpaca · paper';
      const response = await terminalApi.analyze({
        prices_y: desk.y,
        prices_x: desk.x,
        window: 30,
        pair: desk.pair || ui.pairInput?.value.trim() || 'Y/X',
        decision: true,
        autonomous: true,
        broker: market,
        market: marketLabel,
        initial_investment: 1000,
      });
      const body = response.data;
      if (body.state !== 'ready' || !body.decision) {
        throw new Error(body.message || body.state || 'The decision service did not return a decision.');
      }
      desk = { ...desk, result: body.analysis, decision: body.decision };
      if (rows[activeIndex]) {
        rows[activeIndex].result = body.analysis;
        rows[activeIndex].decision = body.decision;
      }
      updateCharts();
      updateDeskUI();
      refreshTicket();
      renderMatrix();
      if (ui.researchOutput) ui.researchOutput.textContent = formatDecision(body);
      ui.openResearch?.('stress');
      setToast(`Hermes paper decision · ${body.decision.action} · ${body.decision.autonomy}`);
    } catch (error) {
      ticket.setError(`Decision failed: ${error.message}`);
      setToast(`Decision failed: ${error.message}`, true);
    }
  }

  function setTextChartState(value) {
    if (ui.chartState) ui.chartState.textContent = value;
  }

  function auditRow(index) {
    const row = rows[index];
    if (!row) return;
    desk = { pair: row.pair, y: row.y, x: row.x, result: row.result, stress: row.stress };
    activeIndex = index;
    renderMatrix();
    updateCharts();
    updateDeskUI();
    refreshTicket();
    auditDesk();
  }

  function loadRow(index) {
    const row = rows[index];
    if (!row) return;
    desk = { pair: row.pair, y: row.y, x: row.x, result: row.result, stress: row.stress };
    activeIndex = index;
    renderMatrix();
    updateCharts();
    updateDeskUI();
    refreshTicket();
  }

  function setDiscoveredPairs(pairs) {
    rows = (pairs || []).map((pair) => view.makeRow(pair.pair, pair, pair.prices_y, pair.prices_x, 'discovery'));
    if (rows.length) {
      const first = rows[0];
      desk = { pair: first.pair, y: first.y, x: first.x, result: first.result, stress: null };
      activeIndex = 0;
      updateCharts();
      updateDeskUI();
      refreshTicket();
    } else {
      activeIndex = -1;
    }
    renderMatrix();
    setToast(`${rows.length} pairs discovered`);
  }

  function markStress(body) {
    if (desk) desk.stress = body;
    if (rows[activeIndex]) rows[activeIndex].stress = body;
    renderMatrix();
    refreshTicket();
  }

  function getContext() {
    const lines = [];
    if (desk) {
      lines.push(`Pair: ${desk.pair}`);
      if (desk.result) {
        lines.push(`Quant action: ${desk.result.action || '—'}`);
        lines.push(`Hedge ratio: ${desk.result.hedge_ratio?.toFixed(3) ?? '—'}`);
        lines.push(`ADF p-value: ${desk.result.adf_pvalue?.toFixed(4) ?? '—'}`);
        lines.push(`Hurst: ${desk.result.hurst?.toFixed(3) ?? '—'}`);
        lines.push(`z-score: ${desk.result.z_score?.toFixed(2) ?? '—'}`);
      }
      if (desk.decision) {
        lines.push(`Paper decision: ${desk.decision.action || '—'} (${desk.decision.autonomy || '—'})`);
      }
    }
    if (rows.length) {
      lines.push('Analyzed/discovered pairs:');
      rows.slice(0, 10).forEach((row, index) => {
        const result = row.result || {};
        lines.push(
          `${index + 1}. ${row.pair} · ${result.action || '—'} · β ${result.hedge_ratio?.toFixed(3) ?? '—'} · ADF ${result.adf_pvalue?.toFixed(4) ?? '—'} · H ${result.hurst?.toFixed(3) ?? '—'} · z ${result.z_score?.toFixed(2) ?? '—'}`,
        );
      });
    }
    return lines.join('\n');
  }

  ui.runButton?.addEventListener('click', async () => {
    let y;
    let x;
    try {
      y = view.parseSeries(ui.yInput.value);
      x = view.parseSeries(ui.xInput.value);
    } catch (error) {
      setToast(error.message, true);
      return;
    }
    setTextChartState('RUNNING…');
    try {
      const response = await terminalApi.analyze({ prices_y: y, prices_x: x, window: 30 });
      const result = response.data;
      if (result.state !== 'ready') throw new Error(result.message || result.state);
      desk = { pair: ui.pairInput.value.trim() || 'Y/X', y, x, result, stress: null };
      activeIndex = 0;
      rows = [view.makeRow(desk.pair, result, y, x, 'desk')];
      renderMatrix();
      updateCharts();
      updateDeskUI();
      refreshTicket();
      setToast(`Analysis complete · ${result.action}`);
    } catch (error) {
      setTextChartState('ERROR');
      setToast(`Analysis failed: ${error.message}`, true);
    }
  });

  ui.auditButton?.addEventListener('click', auditDesk);
  ui.decisionButton?.addEventListener('click', decideDesk);

  ui.matrixBody?.addEventListener('click', (event) => {
    const audit = event.target.closest('[data-audit-index]');
    if (audit) {
      event.stopPropagation();
      auditRow(Number(audit.dataset.auditIndex));
      return;
    }
    const row = event.target.closest('tr[data-index]');
    if (row) loadRow(Number(row.dataset.index));
  });

  window.addEventListener('resize', () => {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(updateCharts, 150);
  });

  renderMatrix();
  updateCharts();
  updateDeskUI();
  refreshTicket();
  ticket.init();

  return { getDesk: () => desk, setDiscoveredPairs, markStress, refresh: updateCharts, getContext };
}