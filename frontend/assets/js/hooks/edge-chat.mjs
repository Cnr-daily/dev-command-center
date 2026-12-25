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

function appendMessage(log, role, text) {
  const article = document.createElement('p');
  article.className = `chat-message ${role === 'user' ? 'is-user' : ''}`.trim();
  article.textContent = text;
  log.append(article);
  log.scrollTop = log.scrollHeight;
}

function appendLoading(log) {
  const article = document.createElement('p');
  article.className = 'chat-message chat-message--loading';
  article.setAttribute('role', 'status');
  article.setAttribute('aria-label', 'Edge model is working');
  const spinner = document.createElement('span');
  spinner.className = 'loading-spinner';
  spinner.setAttribute('aria-hidden', 'true');
  article.append(spinner);
  log.append(article);
  log.scrollTop = log.scrollHeight;
  return article;
}

function removeLoading(node) {
  if (node?.isConnected) node.remove();
}

export function mountEdgeChat({ log, form, input, send, status: statusNode, sessionId: sessionNode, initialEmpty }) {
  let active = false;

  function setStatus(value) {
    if (statusNode) statusNode.textContent = value;
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (active) return;
    const message = input.value.trim();
    if (!message) return;
    active = true;
    send.disabled = true;
    input.value = '';
    setStatus('Sending');
    appendMessage(log, 'user', message);
    const loading = appendLoading(log);
    try {
      const response = await fetch(`/api/chat?session=${encodeURIComponent(sessionId())}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || data.status !== 'ok') throw new Error(data.error?.message || `Request failed (${response.status}).`);
      removeLoading(loading);
      appendMessage(log, 'assistant', data.reply || 'The edge model returned no reply.');
      if (sessionNode) sessionNode.textContent = sessionId().slice(0, 8);
      setStatus('Idle · Workers AI · llama-3.3-70b');
    } catch (error) {
      removeLoading(loading);
      appendMessage(log, 'status', `Edge request failed: ${error.message}`);
      setStatus('Offline');
    } finally {
      active = false;
      send.disabled = false;
    }
  });

  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  if (initialEmpty) {
    const empty = document.createElement('p');
    empty.className = 'chat-empty';
    empty.textContent = initialEmpty;
    log.append(empty);
  }
  if (sessionNode) sessionNode.textContent = sessionId().slice(0, 8);
  setStatus('Idle · Workers AI · llama-3.3-70b');
}
