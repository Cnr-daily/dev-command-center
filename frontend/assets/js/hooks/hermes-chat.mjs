import * as terminalApi from '../api/terminal.mjs?v=2';

const POLL_MS = 1200;
const MAX_WAIT_MS = 130000;
const SESSION_KEY = 'hermes-chat-session';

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
  article.setAttribute('aria-label', 'Hermes is researching');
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

function setStatus(node, value) {
  if (node) node.textContent = value;
}

function getSessionId() {
  try {
    const existing = sessionStorage.getItem(SESSION_KEY);
    if (existing) return existing;
    const created =
      crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    sessionStorage.setItem(SESSION_KEY, created);
    return created;
  } catch {
    return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  }
}

export function mountChat({ log, form, input, send, status, getContext }) {
  let active = false;

  async function ask(message) {
    if (active) return;
    active = true;
    send.disabled = true;
    input.value = '';
    setStatus(status, 'Queued');
    appendMessage(log, 'user', message);
    const loading = appendLoading(log);
    const sessionId = getSessionId();
    const context = typeof getContext === 'function' ? getContext() : '';
    let jobId = null;
    const startedAt = Date.now();
    try {
      const startedResponse = await terminalApi.chatStart(message, sessionId, context);
      const started = startedResponse.data;
      if (started.state === 'busy') throw new Error(started.message || 'The research is busy.');
      if (!started.job_id) throw new Error('The research did not return an id.');
      jobId = started.job_id;
      setStatus(status, 'Researching');
    } catch (error) {
      removeLoading(loading);
      active = false;
      send.disabled = false;
      appendMessage(log, 'status', `Could not start the research: ${error.message}`);
      setStatus(status, 'Idle · solar-mini-4-5 · ultra');
      return;
    }

    const deadline = Date.now() + MAX_WAIT_MS;
    let statusFailures = 0;
    try {
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
        let body;
        try {
          const response = await terminalApi.chatStatus(jobId);
          body = response.data;
        } catch (error) {
          statusFailures += 1;
          setStatus(status, `Reconnecting · ${Math.round((Date.now() - startedAt) / 1000)}s`);
          if (statusFailures >= 5) {
            removeLoading(loading);
            appendMessage(log, 'status', 'Research status is unavailable; the job may still be running.');
            setStatus(status, 'Idle · solar-mini-4-5 · ultra');
            return;
          }
          await new Promise((resolve) => setTimeout(resolve, 1500));
          continue;
        }
        statusFailures = 0;
        if (body.state === 'ready') {
          removeLoading(loading);
          appendMessage(log, 'assistant', body.reply || 'No reply returned.');
          setStatus(status, 'Idle · solar-mini-4-5 · ultra');
          return;
        }
        if (body.state === 'error') {
          removeLoading(loading);
          appendMessage(log, 'status', `Research failed: ${body.error || 'unknown error'}`);
          setStatus(status, 'Idle · solar-mini-4-5 · ultra');
          return;
        }
        setStatus(status, `Researching · ${Math.round((Date.now() - startedAt) / 1000)}s`);
      }
      removeLoading(loading);
      appendMessage(
        log,
        'status',
        'The research is still running. Check the research state before sending another message',
      );
      setStatus(status, 'Still researching');
    } catch (error) {
      removeLoading(loading);
      appendMessage(log, 'status', `Research status failed: ${error.message}`);
      setStatus(status, 'Idle · solar-mini-4-5 · ultra');
    } finally {
      removeLoading(loading);
      active = false;
      send.disabled = false;
    }
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message || active) return;
    ask(message);
  });

  setStatus(status, 'Idle · solar-mini-4-5 · ultra');
}