import * as terminalApi from '../api/terminal.mjs?v=2';
import { mountChat } from './hermes-chat.mjs?v=12';
import { mountResearch } from './research-console.mjs?v=8';
import { mountDesk } from './desk-console.mjs?v=8';

const $ = (id) => document.getElementById(id.replace(/^#/, ""));

function setToast(message, isError = false) {
  const toast = $("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.toggle("is-error", isError);
  toast.hidden = false;
  window.clearTimeout(setToast.timer);
  setToast.timer = window.setTimeout(() => {
    toast.hidden = true;
  }, 4200);
}

function updateClock() {
  const clock = $("utc-clock");
  if (!clock) return;
  clock.textContent = new Date().toISOString().slice(11, 23);
}

function updateSessions() {
  const now = new Date();
  const utcDay = now.getUTCDay();
  const utcHour = now.getUTCHours();
  const fxOpen = !(utcDay === 6 || utcDay === 0 || (utcDay === 5 && utcHour >= 22) || (utcDay === 4 && utcHour >= 22));
  const fx = $("fx-badge");
  if (fx) {
    fx.textContent = fxOpen ? "FX OPEN" : "FX CLOSED";
    fx.classList.toggle("is-closed", !fxOpen);
  }

  const parts = Object.fromEntries(
    [...new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York",
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    }).formatToParts(now)].map((part) => [part.type, part.value]),
  );
  const nyseDay = parts.weekday;
  const nyseHour = Number(parts.hour);
  const nyseMinute = Number(parts.minute);
  const nyseOpen = !["Sat", "Sun"].includes(nyseDay) && nyseHour >= 9 && (nyseHour < 16 || (nyseHour === 16 && nyseMinute === 0));
  const nyse = $("nyse-badge");
  if (nyse) {
    nyse.textContent = nyseOpen ? "NYSE RTH" : "NYSE CLOSED";
    nyse.classList.toggle("is-closed", !nyseOpen);
  }
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((tab) => {
    const active = tab.dataset.tab === name;
    tab.classList.toggle("is-active", active);
    tab.setAttribute("aria-selected", String(active));
  });
  ["ticket", "chat", "calendar"].forEach((panel) => {
    const element = $(`panel-${panel}`);
    if (element) element.hidden = panel !== name;
  });
}

function loadMarkets(data) {
  const select = $("market-select");
  if (!select) return;
  const brokers = Array.isArray(data?.brokers) ? data.brokers : [];
  if (!brokers.length) return;
  const seen = new Set();
  const options = [];
  for (const broker of brokers) {
    if (!broker?.id || seen.has(broker.id)) continue;
    seen.add(broker.id);
    const option = document.createElement("option");
    option.value = broker.id;
    const paper = broker.paper === true ? "paper" : broker.paper === false ? "live" : "";
    option.textContent = `${broker.name}${paper ? ` · ${paper}` : ""}`;
    options.push(option);
  }
  if (!options.length) return;
  select.replaceChildren(...options);
  const active = data?.config?.broker;
  const match = [...select.options].find((option) => option.value === active);
  if (match) select.value = active;
}

function mount() {
  let deskApi = null;

  const research = mountResearch({
    consoleNode: $("research-console"),
    closeButton: $("research-close"),
    modeButtons: document.querySelectorAll("[data-research-mode]"),
    discoverPane: $("research-discover"),
    stressPane: $("research-stress"),
    universeInput: $("universe-input"),
    runDiscovery: $("run-discovery"),
    runStress: $("run-stress"),
    stressPair: $("stress-pair"),
    output: $("research-output"),
    getDesk: () => deskApi?.getDesk(),
    onPairs: (pairs) => deskApi?.setDiscoveredPairs(pairs),
    onStress: (body) => deskApi?.markStress(body),
  });

  document.getElementById("run-discovery")?.addEventListener("click", research.runDiscovery);
  document.getElementById("run-stress")?.addEventListener("click", research.runStress);

  deskApi = mountDesk({
    matrixBody: $("matrix-body"),
    auditButton: $("audit-active"),
    pairInput: $("pair-name"),
    yInput: $("quant-y"),
    xInput: $("quant-x"),
    runButton: $("quant-run"),
    chartState: $("chart-state"),
    chartMeta: $("chart-meta"),
    chartAction: $("chart-action"),
    overlayState: $("overlay-state"),
    overlayMeta: $("overlay-meta"),
    algoState: $("algo-state"),
    algoHedge: $("algo-hedge"),
    algoAdf: $("algo-adf"),
    algoHurst: $("algo-hurst"),
    spreadCanvas: $("spread-canvas"),
    overlayCanvas: $("overlay-canvas"),
    spreadEmpty: $("spread-empty"),
    overlayEmpty: $("overlay-empty"),
    ticketAsset: $("#ticket-asset"),
    ticketAssetStatus: $("#ticket-asset-status"),
    ticketSideBuy: $("#ticket-side-buy"),
    ticketSideSell: $("#ticket-side-sell"),
    ticketOrderType: document.querySelectorAll("#ticket-order-type button"),
    ticketLimitPrice: $("#ticket-limit-price"),
    ticketQty: $("#ticket-qty"),
    ticketQtyMinus: $("#ticket-qty-minus"),
    ticketQtyPlus: $("#ticket-qty-plus"),
    ticketPlaceOrder: $("#place-order"),
    ticketOrderStatus: $("#ticket-order-status"),
    ticketLast: $("#ticket-last"),
    ticketBid: $("#ticket-bid"),
    ticketAsk: $("#ticket-ask"),
    recommendButton: $("#recommend-order"),
    recommendStatus: $("#recommend-status"),
    recommendationBody: $("#recommendation-body"),
    recommendAction: $("#recommend-action"),
    recommendConfidence: $("#recommend-confidence"),
    recommendSource: $("#recommend-source"),
    recommendSymbol: $("#recommend-symbol"),
    recommendSide: $("#recommend-side"),
    recommendQty: $("#recommend-qty"),
    recommendType: $("#recommend-type"),
    recommendPrice: $("#recommend-price"),
    recommendTif: $("#recommend-tif"),
    recommendRationale: $("#recommend-rationale"),
    recommendRisks: $("#recommend-risks"),
    recommendApply: $("#recommend-apply"),
    recommendDismiss: $("#recommend-dismiss"),
    stockY: $("#stock-y"),
    stockX: $("#stock-x"),
    assetFilter: $("#asset-filter"),
    loadCandlesButton: $("#load-candles"),
    stockStatus: $("#stock-status"),
    candlesCanvas: $("#candles-canvas"),
    candlesMeta: $("#candles-meta"),
    candlesState: $("#candles-state"),
    depthBars: $("#depth-bars"),
    obiValue: $("#obi-value"),
    bidValue: $("#bid-value"),
    askValue: $("#ask-value"),
    researchOutput: $("#research-output"),
    openResearch: (mode) => research.open(mode),
    marketSelect: $("#market-select"),
    decisionButton: $("#hermes-decision"),
  });

  mountChat({
    log: $("#chat-log"),
    form: $("#chat-form"),
    input: $("#chat-input"),
    send: $("#chat-send"),
    status: $("#chat-state"),
    getContext: () => deskApi?.getContext?.() ?? '',
  });

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => switchTab(tab.dataset.tab));
  });

  const account = $("account-select");
  account?.addEventListener("change", () => {
    if (account.value === "live") setToast("Live Multi-Broker is not connected. This remains a read-only preview.");
    if (account.value === "paper") setToast("Paper Sandbox selected. Execution remains disabled.");
    if (account.value === "backtest") setToast("Backtest Replay selected. Research and stress remain non-executing.");
  });

  const search = $("global-search");
  search?.addEventListener("input", () => {
    const value = search.value.trim();
    if (value.startsWith("/hermes")) {
      switchTab("chat");
      const chat = $("chat-input");
      if (chat) chat.value = value.slice(7).trim();
      return;
    }
    const query = value.toLowerCase();
    document.querySelectorAll("#matrix-body tr[data-index]").forEach((row) => {
      row.hidden = Boolean(query) && !row.innerText.toLowerCase().includes(query);
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
    const tag = document.activeElement?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    event.preventDefault();
    search?.focus();
  });

  window.setInterval(updateClock, 1000);
  window.setInterval(updateSessions, 30000);
  updateClock();
  updateSessions();

  terminalApi.status()
    .then((response) => {
      const data = response.data;
      loadMarkets(data);
      const online = data?.market_data === "live" || data?.market_data === "ready";
      const feed = $("feed-state");
      if (feed) feed.textContent = online ? "LIVE FEED" : "NO FEED · OFFLINE";
      $("feed-head")?.classList.toggle("is-online", online);
    })
    .catch(() => {
      const feed = $("feed-state");
      if (feed) feed.textContent = "NO FEED · OFFLINE";
    });
}

mount();