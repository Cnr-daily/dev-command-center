const STATUS_URL = '/api/status';
const CHAT_URL = '/api/chat';
const RECOMMEND_URL = '/api/recommend';

const SESSION_KEY = 'terminal-cloud-session';

function sessionId() {
  try {
    const existing = sessionStorage.getItem(SESSION_KEY);
    if (existing) return existing;
    const created = crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    sessionStorage.setItem(SESSION_KEY, created);
    return created;
  } catch {
    return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  }
}

function setText(node, value) {
  if (node) node.textContent = value;
}

function append(log, role, text) {
  if (!log) return;
  const article = document.createElement('p');
  article.className = `cloud-message ${role === 'user' ? 'is-user' : ''}`.trim();
  article.textContent = text;
  log.append(article);
  log.scrollTop = log.scrollHeight;
}

export async function refreshCloudStatus() {
  const state = document.querySelector('#cloud-state');
  const copy = document.querySelector('#cloud-copy');
  if (!state) return;
  try {
    const response = await fetch(STATUS_URL, { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error(`Status ${response.status}`);
    const data = await response.json();
    setText(state, 'LIVE');
    state.className = 'count-label pill pill--ok';
    if (copy) copy.textContent = `${data.model} · ${data.provider} · Durable Object session · rate limited per client.`;
  } catch (error) {
    setText(state, 'OFFLINE');
    state.className = 'count-label pill pill--warn';
    if (copy) copy.textContent = `The edge Worker is not reachable from this origin (${error.message}). Local research and paper order flows still use the local runtime.`;
  }
}

export async function askCloud(message, log) {
  append(log, 'user', message);
  try {
    const response = await fetch(`${CHAT_URL}?session=${encodeURIComponent(sessionId())}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || data.status !== 'ok') throw new Error(data.error?.message || `Request failed (${response.status}).`);
    append(log, 'assistant', data.reply || 'The edge model returned no reply.');
  } catch (error) {
    append(log, 'status', `Cloud request failed: ${error.message}`);
  }
}

export async function recommendCloud(symbol, context, log, status, result) {
  if (status) status.textContent = 'Asking the edge model…';
  if (result) result.hidden = true;
  try {
    const response = await fetch(RECOMMEND_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol, context }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || data.status !== 'ok') throw new Error(data.error?.message || `Request failed (${response.status}).`);
    const rec = data.recommendation;
    if (result) {
      result.hidden = false;
      result.innerHTML = '';
      const verdict = document.createElement('div');
      verdict.className = 'cloud-verdict';
      const tag = document.createElement('span');
      tag.className = 'paper-tag';
      tag.textContent = 'PAPER ONLY';
      const action = document.createElement('strong');
      action.textContent = rec.action;
      const confidence = document.createElement('span');
      confidence.textContent = `${Math.round(rec.confidence * 100)}% confidence`;
      verdict.append(tag, action, confidence);
      const grid = document.createElement('dl');
      grid.className = 'cloud-grid';
      const rows = [
        ['Symbol', rec.symbol || symbol],
        ['Side', rec.side],
        ['Quantity', String(rec.quantity)],
        ['Order type', rec.order_type],
        ['Limit / stop', rec.limit_price ? String(rec.limit_price) : '—'],
        ['Time in force', rec.time_in_force],
      ];
      for (const [key, value] of rows) {
        const row = document.createElement('div');
        const dt = document.createElement('dt');
        dt.textContent = key;
        const dd = document.createElement('dd');
        dd.textContent = value;
        row.append(dt, dd);
        grid.append(row);
      }
      const rationale = document.createElement('p');
      rationale.className = 'cloud-rationale';
      rationale.textContent = rec.rationale;
      const risks = document.createElement('ul');
      risks.className = 'cloud-risks';
      rec.risks.forEach((risk) => {
        const li = document.createElement('li');
        li.textContent = risk;
        risks.append(li);
      });
      result.append(verdict, grid, rationale, risks);
    }
    if (status) status.textContent = 'Recommendation ready.';
  } catch (error) {
    if (status) status.textContent = `Recommendation failed: ${error.message}`;
  }
}

export function mountCloudAI() {
  const form = document.querySelector('#cloud-form');
  const input = document.querySelector('#cloud-input');
  const log = document.querySelector('#cloud-log');
  const recommendButton = document.querySelector('#cloud-recommend');
  const status = document.querySelector('#cloud-recommend-status');
  const result = document.querySelector('#cloud-result');
  if (!form || !input || !log) return;

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message) return;
    input.value = '';
    askCloud(message, log);
  });

  recommendButton?.addEventListener('click', async () => {
    const asset = document.querySelector('#ticket-asset');
    const symbol = asset?.value || 'AAPL';
    const context = `Paper trading console. Symbol ${symbol}. Use conservative paper quantities.`;
    await recommendCloud(symbol, context, log, status, result);
  });

  void refreshCloudStatus();
}
