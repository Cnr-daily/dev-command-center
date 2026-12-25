const SESSION_KEY = 'edge-chat-session';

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

function append(node, role, text) {
  if (!node) return;
  const article = document.createElement('p');
  article.className = `edge-message ${role === 'user' ? 'is-user' : ''}`.trim();
  article.textContent = text;
  node.append(article);
  node.scrollTop = node.scrollHeight;
}

export async function refreshEdgeStatus() {
  const state = document.querySelector('#edge-state');
  const model = document.querySelector('#edge-model');
  const provider = document.querySelector('#edge-provider');
  const doNode = document.querySelector('#edge-do');
  const limit = document.querySelector('#edge-limit');
  const copy = document.querySelector('#edge-copy');
  const skillsNode = document.querySelector('#edge-skills');
  if (!state) return;
  try {
    const response = await fetch('/api/status', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error(`Status ${response.status}`);
    const data = await response.json();
    state.textContent = 'Live';
    state.className = 'panel-top__tag pill pill--ok';
    if (model) model.textContent = data.model || '—';
    if (provider) provider.textContent = data.provider || '—';
    if (doNode) doNode.textContent = data.durable_objects ? 'Connected' : 'Not configured';
    if (limit) limit.textContent = data.limits?.max_output_tokens ? `${data.limits.max_output_tokens} max tokens` : '—';
    if (skillsNode) {
      skillsNode.textContent = Array.isArray(data.skills) ? `${data.skills.length} skills loaded` : '—';
      skillsNode.title = Array.isArray(data.skills) ? data.skills.map((skill) => skill.name).join(', ') : '';
    }
    if (copy) copy.textContent = 'The edge Worker answers with Workers AI and is rate limited per client.';
  } catch (error) {
    state.textContent = 'Offline';
    state.className = 'panel-top__tag pill pill--warn';
    if (copy) copy.textContent = `${error.message}. The edge Worker is not reachable from this origin.`;
  }
}

export async function sendEdgeMessage() {
  const form = document.querySelector('#edge-form');
  const input = document.querySelector('#edge-input');
  const status = document.querySelector('#edge-status');
  const log = document.querySelector('#edge-log');
  const send = document.querySelector('#edge-send');
  if (!form || !input) return;
  const message = input.value.trim();
  if (!message) return;
  input.value = '';
  if (send) send.disabled = true;
  if (status) status.textContent = 'Sending…';
  append(log, 'user', message);
  try {
    const response = await fetch(`/api/chat?session=${encodeURIComponent(sessionId())}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || data.status !== 'ok') throw new Error(data.error?.message || `Request failed (${response.status}).`);
    append(log, 'assistant', data.reply || 'The edge model returned no reply.');
    if (status) status.textContent = 'Replied';
  } catch (error) {
    append(log, 'status', `Edge request failed: ${error.message}`);
    if (status) status.textContent = 'Failed';
  } finally {
    if (send) send.disabled = false;
  }
}
