import { drawOverlay, drawSpread } from '../charts/quant-charts.mjs?v=4';

export function setToast(message, isError = false) {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.toggle("is-error", isError);
  toast.hidden = false;
  window.clearTimeout(setToast.timer);
  setToast.timer = window.setTimeout(() => {
    toast.hidden = true;
  }, 4200);
}

export function parseSeries(text) {
  const values = String(text || "")
    .split(/[\s,]+/)
    .map(Number)
    .filter((value) => Number.isFinite(value));
  if (values.length < 25) throw new Error("Paste at least 25 prices to each series.");
  return values;
}

export function makeRow(pair, result, y, x, source) {
  return { pair, result, y, x, source, stress: null };
}

function quoteFor(desk) {
  if (!desk?.y?.length) return null;
  const last = desk.y[desk.y.length - 1];
  const tick = Math.abs(last) * 0.0001 || 1e-8;
  return { last, bid: last - tick / 2, ask: last + tick / 2 };
}

export function statusFor(row) {
  const result = row.result || {};
  const bits = [result.action || "NO_DATA"];
  if (row.stress) bits.push("stress");
  if (row.decision) bits.push("decision");
  if (result.eligible === false) bits.push("blocked");
  return bits.join(" · ");
}

export function renderMatrix(ui, state) {
  const { matrixBody } = ui;
  if (!matrixBody) return;
  const { rows, activeIndex } = state;
  if (!rows.length) {
    matrixBody.innerHTML = '<tr><td colspan="7" class="table-empty">No pair analyzed. Paste a pair and run, or discover a universe.</td></tr>';
    return;
  }
  const fragment = document.createDocumentFragment();
  rows.forEach((row, index) => {
    const result = row.result || {};
    const tr = document.createElement("tr");
    tr.dataset.index = String(index);
    tr.classList.toggle("is-active", index === activeIndex);
    tr.classList.toggle("is-eligible", result.eligible !== false);
    tr.classList.toggle("is-blocked", result.eligible === false);
    const cells = [
      row.pair,
      result.hedge_ratio?.toFixed(3) ?? "—",
      result.adf_pvalue?.toFixed(4) ?? "—",
      result.hurst?.toFixed(3) ?? "—",
      result.z_score?.toFixed(2) ?? "—",
      statusFor(row),
    ];
    cells.forEach((value) => {
      const td = document.createElement("td");
      td.textContent = value;
      tr.append(td);
    });
    const td = document.createElement("td");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "audit-button";
    button.dataset.auditIndex = String(index);
    button.textContent = "Audit";
    td.append(button);
    tr.append(td);
    fragment.append(tr);
  });
  matrixBody.replaceChildren(fragment);
}

export function updateCharts(ui, desk) {
  const { spreadCanvas, overlayCanvas, spreadEmpty, overlayEmpty } = ui;
  const hasSpread = Boolean(desk?.result?.state === "ready" && Array.isArray(desk.result.spread) && desk.result.spread.length >= 2);
  if (hasSpread) {
    if (spreadEmpty) spreadEmpty.hidden = true;
    drawSpread(spreadCanvas, desk.result);
  } else if (spreadEmpty) {
    spreadEmpty.hidden = false;
  }

  const hasOverlay = Boolean(desk?.y?.length >= 2 && desk?.x?.length >= 2);
  if (hasOverlay) {
    if (overlayEmpty) overlayEmpty.hidden = true;
    drawOverlay(overlayCanvas, desk.y, desk.x);
  } else if (overlayEmpty) {
    overlayEmpty.hidden = false;
  }
}

export function updateDeskUI(ui, desk) {
  const result = desk?.result;
  const setText = (node, value, fallback = "—") => {
    if (!node) return;
    node.textContent = value === null || value === undefined || value === "" ? fallback : String(value);
  };
  setText(ui.algoState, result ? "ACTIVE" : "STANDBY");
  ui.algoState?.classList.toggle("is-active", Boolean(result));
  setText(ui.algoHedge, result?.hedge_ratio?.toFixed(3));
  setText(ui.algoAdf, result?.adf_pvalue?.toFixed(4));
  setText(ui.algoHurst, result?.hurst?.toFixed(3));
  setText(ui.chartState, result ? "READY" : "NO DATA");
  const marketOption = ui.marketSelect?.selectedOptions?.[0];
  const marketLabel = marketOption?.textContent?.split("·")[0].trim() || desk?.market || "local";
  setText(ui.chartMeta, result ? `${marketLabel} · ${desk.y.length} points · window ${result.window ?? 30} · spread` : "No run yet");
  setText(ui.chartAction, result ? `${result.action} · ${result.reason ?? ""}` : "—");
  setText(ui.overlayState, result ? "READY" : "WAITING");
  setText(ui.overlayMeta, result ? `${desk.y.length} points · normalized overlay · Y candle strip` : "No run yet");
}

export function updateTicket(ui, desk) {
  const { ticketLast, ticketBid, ticketAsk } = ui;
  const quote = quoteFor(desk);
  const setText = (node, value, fallback = "—") => {
    if (!node) return;
    node.textContent = value === null || value === undefined || value === "" ? fallback : String(value);
  };
  setText(ticketLast, quote?.last);
  setText(ticketBid, quote?.bid);
  setText(ticketAsk, quote?.ask);
}

export function updateDepth(ui, desk) {
  const { depthBars, obiValue, bidValue, askValue, ticketBid, ticketAsk } = ui;
  if (!depthBars) return;
  const setText = (node, value, fallback = "—") => {
    if (!node) return;
    node.textContent = value === null || value === undefined || value === "" ? fallback : String(value);
  };
  const quote = quoteFor(desk);
  if (!quote) {
    depthBars.innerHTML = '<div class="depth-empty">No order book feed. Bars appear from a derived quote after a run.</div>';
    setText(obiValue, "—");
    setText(bidValue, "—");
    setText(askValue, "—");
    setText(ticketBid, "—");
    setText(ticketAsk, "—");
    return;
  }
  const { bid, ask } = quote;
  const bidVolume = 55;
  const askVolume = 45;
  const obi = (bidVolume - askVolume) / (bidVolume + askVolume);
  depthBars.innerHTML = `
    <div class="depth-row">
      <div class="depth-side"><span>ASK / SELL</span><strong>${ask.toFixed(5)} · ${askVolume}</strong></div>
      <div class="depth-track"><div class="depth-fill ask" style="width:100%"></div></div>
    </div>
    <div class="depth-row">
      <div class="depth-side"><span>BID / BUY</span><strong>${bid.toFixed(5)} · ${bidVolume}</strong></div>
      <div class="depth-track"><div class="depth-fill bid" style="width:100%"></div></div>
    </div>`;
  setText(obiValue, `${obi >= 0 ? "+" : ""}${obi.toFixed(2)}`);
  setText(bidValue, bid.toFixed(5));
  setText(askValue, ask.toFixed(5));
  setText(ticketBid, bid.toFixed(5));
  setText(ticketAsk, ask.toFixed(5));
}

export function renderCandles(canvas, candles) {
  if (!canvas) return;
  const context = canvas.getContext('2d');
  if (!context) return;
  const width = canvas.clientWidth || canvas.width || 600;
  const height = canvas.clientHeight || canvas.height || 220;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  context.clearRect(0, 0, width, height);
  if (!Array.isArray(candles) || candles.length < 2) {
    context.fillStyle = '#8b929c';
    context.font = '11px ui-monospace, monospace';
    context.fillText('No stock candles loaded', 14, 24);
    return;
  }
  const rows = candles.map((candle) => ({
    high: Number(candle.h),
    low: Number(candle.l),
    open: Number(candle.o),
    close: Number(candle.c),
  })).filter((row) => [row.high, row.low, row.open, row.close].every(Number.isFinite));
  if (rows.length < 2) {
    context.fillStyle = '#8b929c';
    context.font = '11px ui-monospace, monospace';
    context.fillText('Candle data is incomplete', 14, 24);
    return;
  }
  const lows = rows.map((row) => row.low);
  const highs = rows.map((row) => row.high);
  const min = Math.min(...lows);
  const max = Math.max(...highs);
  const span = max - min || 1;
  const padding = 14;
  const plotWidth = width - padding * 2;
  const plotHeight = height - padding * 2;
  const xAt = (index) => padding + (plotWidth * index) / Math.max(1, rows.length - 1);
  const yAt = (price) => padding + plotHeight * (1 - (price - min) / span);
  context.strokeStyle = 'rgba(255,255,255,0.08)';
  context.lineWidth = 1;
  for (let index = 0; index <= 4; index += 1) {
    const y = padding + (plotHeight * index) / 4;
    context.beginPath();
    context.moveTo(padding, y);
    context.lineTo(width - padding, y);
    context.stroke();
  }
  const step = Math.max(1, plotWidth / Math.max(1, rows.length - 1));
  const bodyWidth = Math.max(1, Math.min(10, step * 0.62));
  rows.forEach((row, index) => {
    const x = xAt(index) - bodyWidth / 2;
    const up = row.close >= row.open;
    context.strokeStyle = up ? '#34d399' : '#f87171';
    context.fillStyle = up ? '#34d399' : '#f87171';
    context.beginPath();
    context.moveTo(x + bodyWidth / 2, yAt(row.high));
    context.lineTo(x + bodyWidth / 2, yAt(row.low));
    context.stroke();
    const top = yAt(Math.max(row.open, row.close));
    const bottom = yAt(Math.min(row.open, row.close));
    context.fillRect(x, top, bodyWidth, Math.max(1, bottom - top));
  });
  context.fillStyle = '#8b929c';
  context.font = '10px ui-monospace, monospace';
  context.fillText(min.toFixed(2), 4, height - 6);
  context.fillText(max.toFixed(2), 4, 14);
}

export function formatStress(desk, body) {
  const pair = desk?.pair || "pair";
  const lines = [`Stress test · ${pair}`, `Base: ${body.base.action} · β ${body.base.hedge_ratio.toFixed(3)} · ADF ${body.base.adf_pvalue.toFixed(4)} · H ${body.base.hurst.toFixed(3)} · z ${body.base.z_score.toFixed(2)}`, ""];
  body.scenarios.forEach((scenario) => {
    if (scenario.state === "invalid_request") {
      lines.push(`${scenario.scenario}: invalid — ${scenario.message || "unknown scenario"}`);
      return;
    }
    lines.push(`${scenario.scenario}: ${scenario.action} · β ${scenario.hedge_ratio.toFixed(3)} · ADF ${scenario.adf_pvalue.toFixed(4)} · H ${scenario.hurst.toFixed(3)} · z ${scenario.z_score.toFixed(2)}`);
  });
  lines.push("");
  lines.push("Deterministic research shocks only. This is not a cost-aware backtest and cannot predict live outcomes.");
  return lines.join("\n");
}

export function formatDecision(body) {
  const decision = body.decision || {};
  const analysis = body.analysis || {};
  const pair = body.pair || decision.pair || analysis.pair || "Y/X";
  const initial = body.initial_investment ?? decision.initial_investment;
  const lines = [
    `Hermes paper decision · ${pair} · ${body.market || body.broker || "local research"}`,
    `Action: ${decision.action || "NO_TRADE"} · autonomy: ${decision.autonomy || "review"} · authority: ${decision.authority || "second_to_last"}`,
    `Quant: ${analysis.action || "—"} · β ${analysis.hedge_ratio?.toFixed(3) ?? "—"} · ADF ${analysis.adf_pvalue?.toFixed(4) ?? "—"} · H ${analysis.hurst?.toFixed(3) ?? "—"} · z ${analysis.z_score?.toFixed(2) ?? "—"}`,
    `Estimated win/loss: ${decision.estimated_win_percent ?? "—"}% / ${decision.estimated_loss_percent ?? "—"}% · reward/risk ${decision.reward_risk_ratio ?? "—"}`,
    `Timespan: ${decision.timespan || "—"} · initial investment: ${initial ?? "not configured"} · reference skill: ${decision.reference_skill || "—"}`,
    `News: ${decision.news_bias || "neutral"} (${decision.news_confidence || "none"}) · ${body.news?.state || "unavailable"}`,
    `Guards: ${body.guards?.state || "unknown"} · execution: ${decision.execution || "disabled_paper_research"}`,
    `History: ${body.history?.state === "written" ? "logged to local decision journal" : body.history?.state || "not logged"}`,
    "",
    "Second-to-last research only; a human or approved execution layer remains final. No order was placed.",
  ];
  return lines.join("\n");
}