import * as terminalApi from '../api/terminal.mjs?v=2';

function output(node, text) {
  if (node) node.textContent = text;
}

function formatDiscovery(body) {
  const lines = [`Pair discovery · ${body.series_count} series · window ${body.window}`, ""];
  if (!body.pairs.length) {
    lines.push("No pairs were returned. Check the series lengths and try a larger window.");
    return lines.join("\n");
  }
  body.pairs.forEach((pair, index) => {
    lines.push(
      `${index + 1}. ${pair.pair} · β ${pair.hedge_ratio.toFixed(3)} · ADF ${pair.adf_pvalue.toFixed(4)} · H ${pair.hurst.toFixed(3)} · z ${pair.z_score.toFixed(2)} · ${pair.action}${pair.eligible ? " · eligible" : ""}`,
    );
  });
  lines.push("");
  lines.push(`${body.eligible_count} eligible of ${body.pairs.length} shown. Multiple comparisons increase false-positive risk; this is not an execution approval.`);
  return lines.join("\n");
}

function formatStress(body) {
  const lines = ["Stress test", `Base: ${body.base.action} · β ${body.base.hedge_ratio.toFixed(3)} · ADF ${body.base.adf_pvalue.toFixed(4)} · H ${body.base.hurst.toFixed(3)} · z ${body.base.z_score.toFixed(2)}`, ""];
  body.scenarios.forEach((scenario) => {
    if (scenario.state === "invalid_request") {
      lines.push(`${scenario.scenario}: invalid — ${scenario.message || "unknown scenario"}`);
      return;
    }
    lines.push(
      `${scenario.scenario}: ${scenario.action} · β ${scenario.hedge_ratio.toFixed(3)} · ADF ${scenario.adf_pvalue.toFixed(4)} · H ${scenario.hurst.toFixed(3)} · z ${scenario.z_score.toFixed(2)}`,
    );
  });
  lines.push("");
  lines.push("Deterministic research shocks only. This is not a cost-aware backtest and cannot predict live outcomes.");
  return lines.join("\n");
}

export function mountResearch({
  consoleNode,
  closeButton,
  modeButtons,
  discoverPane,
  stressPane,
  universeInput,
  runDiscovery,
  runStress,
  stressPair,
  output,
  getDesk,
  onPairs,
  onStress,
}) {
  let mode = "discover";

  function setMode(next) {
    mode = next;
    modeButtons.forEach((button) => button.classList.toggle("is-active", button.dataset.researchMode === next));
    if (discoverPane) discoverPane.hidden = next !== "discover";
    if (stressPane) stressPane.hidden = next !== "stress";
  }

  function open(next = mode) {
    if (consoleNode) consoleNode.hidden = false;
    setMode(next);
    if (stressPair) stressPair.textContent = getDesk()?.pair || "—";
    if (consoleNode) consoleNode.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function close() {
    if (consoleNode) consoleNode.hidden = true;
  }

  modeButtons.forEach((button) => {
    button.addEventListener("click", () => setMode(button.dataset.researchMode));
  });
  closeButton?.addEventListener("click", close);
  document.querySelectorAll("[data-research-open]").forEach((button) => {
    button.addEventListener("click", () => open(button.dataset.researchOpen || "discover"));
  });

  async function runDiscoveryAction() {
    const input = document.getElementById("universe-input") || universeInput;
    const out = document.getElementById("research-output") || output;
    let parsed;
    try {
      parsed = JSON.parse(input.value);
    } catch {
      out.textContent = "Invalid JSON. Use an object of name -> price array, or a list of {name, values} objects.";
      return;
    }
    out.textContent = "Running pair discovery…";
    try {
      const response = await terminalApi.discover({ series: parsed, window: 30, limit: 10 });
      const body = response.data;
      if (body.state !== "ready") throw new Error(body.message || body.state);
      onPairs?.(body.pairs || []);
      out.textContent = formatDiscovery(body);
    } catch (error) {
      out.textContent = `Pair discovery failed: ${error.message}`;
    }
  }

  async function runStressAction() {
    const desk = getDesk();
    const out = document.getElementById("research-output") || output;
    if (!desk?.y?.length || !desk?.x?.length) {
      out.textContent = "Load a pair first. Paste Y/X prices and run analysis, or click a matrix row to load a candidate.";
      return;
    }
    if (stressPair) stressPair.textContent = desk.pair;
    out.textContent = "Running backtest stress test…";
    try {
      const response = await terminalApi.stress({
        prices_y: desk.y,
        prices_x: desk.x,
        window: 30,
      });
      const body = response.data;
      if (body.state !== "ready") throw new Error(body.message || body.state);
      onStress?.(body);
      out.textContent = formatStress(body);
    } catch (error) {
      out.textContent = `Stress test failed: ${error.message}`;
    }
  }

  modeButtons.forEach((button) => {
    button.addEventListener("click", () => setMode(button.dataset.researchMode));
  });
  closeButton?.addEventListener("click", close);
  document.querySelectorAll("[data-research-open]").forEach((button) => {
    button.addEventListener("click", () => open(button.dataset.researchOpen || "discover"));
  });

  return { open, close, setMode, runDiscovery: runDiscoveryAction, runStress: runStressAction };
}