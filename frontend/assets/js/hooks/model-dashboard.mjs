import * as modelApi from '../api/model.mjs?v=1';

const POLL_MS = 1200;
const MAX_WAIT_MS = 130000;
const STATUS_MS = 5000;
const SESSION_KEY = 'model-dashboard-session';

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
  article.setAttribute('aria-label', 'Model is working');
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

function setText(node, value) {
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

function renderJobDetail(node, job) {
  if (!node) return;
  if (!job) {
    setText(node, 'No active job');
    return;
  }
  const session = job.session_id ? job.session_id.slice(0, 8) : 'new';
  setText(
    node,
    `${job.id.slice(0, 8)} · ${job.state} · ${Math.round(job.elapsed || 0)}s · session ${session}`,
  );
}

function renderRecent(node, jobs) {
  if (!node) return;
  node.replaceChildren();
  if (!jobs.length) {
    const empty = document.createElement('p');
    empty.className = 'side-empty';
    empty.textContent = 'No jobs yet.';
    node.append(empty);
    return;
  }
  for (const job of jobs.slice(0, 5)) {
    const row = document.createElement('div');
    row.className = 'recent-job';
    const state = document.createElement('strong');
    state.textContent = job.state;
    const meta = document.createElement('span');
    const time = job.created ? new Date(job.created * 1000) : null;
    meta.textContent = `${Math.round(job.elapsed || 0)}s · ${
      time && !Number.isNaN(time.getTime())
        ? time.toLocaleTimeString()
        : 'queued'
    }`;
    row.append(state, meta);
    node.append(row);
  }
}

function runtimeLabel(state) {
  if (state === 'running') return 'Running';
  if (state === 'queued') return 'Queued';
  if (state === 'ready') return 'Ready';
  if (state === 'idle') return 'Idle';
  return 'Stopped';
}

function runtimeClass(state) {
  if (state === 'running') return 'is-running';
  if (state === 'queued') return 'is-queued';
  if (state === 'ready' || state === 'idle') return 'is-ready';
  return 'is-stopped';
}

export function mountChat({
  log,
  form,
  input,
  send,
  status: statusNode,
  jobDetail,
  jobState,
  jobSession,
  jobElapsed,
  recentJobs,
  recentCount,
  runtimeNode,
  runtimeState2,
  pendingNode,
  recentCount2,
}) {
  let active = false;
  let statusTimer = null;

  function renderRuntime(data) {
    if (!data) return;
    const state = data.worker || 'stopped';
    if (runtimeNode) {
      runtimeNode.textContent = runtimeLabel(state);
      runtimeNode.className = `runtime-state ${runtimeClass(state)}`;
    }
    if (runtimeState2) runtimeState2.textContent = runtimeLabel(state);
    if (pendingNode) pendingNode.textContent = String(data.pending ?? 0);
    const jobs = data.recent_jobs || [];
    if (recentJobs) renderRecent(recentJobs, jobs);
    if (recentCount) recentCount.textContent = String(jobs.length);
    if (recentCount2) recentCount2.textContent = String(jobs.length);
  }

  async function refresh() {
    try {
      const response = await modelApi.status();
      renderRuntime(response.data);
    } catch {
      if (runtimeNode) {
        runtimeNode.textContent = 'Unavailable';
        runtimeNode.className = 'runtime-state is-stopped';
      }
    }
  }

  function renderJob(body) {
    if (!body) return;
    renderJobDetail(jobDetail, body);
    if (jobState) jobState.textContent = body.state === 'error' ? 'Failed' : body.state;
    if (jobSession) jobSession.textContent = body.session_id ? body.session_id.slice(0, 12) : '—';
    if (jobElapsed) jobElapsed.textContent = `${Math.round(body.elapsed || 0)}s`;
  }

  async function ask(message) {
    if (active) return;
    active = true;
    send.disabled = true;
    input.value = '';
    setText(statusNode, 'Queued');
    appendMessage(log, 'user', message);
    const loading = appendLoading(log);
    const sessionId = getSessionId();
    let jobId = null;
    const startedAt = Date.now();
    try {
      const started = (await modelApi.start(message, sessionId)).data;
      if (started.state === 'busy') {
        throw new Error(started.message || 'The model runtime is busy.');
      }
      if (!started.job_id) throw new Error('The model runtime did not return a job id.');
      jobId = started.job_id;
      renderJob({
        id: jobId,
        state: 'queued',
        elapsed: 0,
        session_id: sessionId,
      });
      setText(statusNode, 'Queued');
    } catch (error) {
      removeLoading(loading);
      active = false;
      send.disabled = false;
      appendMessage(log, 'status', `Could not start the model: ${error.message}`);
      setText(statusNode, 'Idle · solar-mini-4-5 · ultra');
      return;
    }

    const deadline = Date.now() + MAX_WAIT_MS;
    let failures = 0;
    try {
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
        let body;
        try {
          body = (await modelApi.poll(jobId)).data;
        } catch (error) {
          failures += 1;
          setText(statusNode, `Reconnecting · ${Math.round((Date.now() - startedAt) / 1000)}s`);
          if (failures >= 5) {
            removeLoading(loading);
            appendMessage(
              log,
              'status',
              'Job status is unavailable; the job may still be running.',
            );
            setText(statusNode, 'Idle · solar-mini-4-5 · ultra');
            return;
          }
          await new Promise((resolve) => setTimeout(resolve, 1500));
          continue;
        }
        failures = 0;
        renderJob(body);
        if (body.state === 'ready') {
          removeLoading(loading);
          appendMessage(log, 'assistant', body.reply || 'No reply returned.');
          setText(statusNode, 'Idle · solar-mini-4-5 · ultra');
          return;
        }
        if (body.state === 'error') {
          removeLoading(loading);
          appendMessage(log, 'status', `The model failed: ${body.error || 'unknown error'}`);
          setText(statusNode, 'Idle · solar-mini-4-5 · ultra');
          return;
        }
        setText(statusNode, `Running · ${Math.round((Date.now() - startedAt) / 1000)}s`);
      }
      removeLoading(loading);
      appendMessage(
        log,
        'status',
        'The job is still running. Wait for it to finish before sending another message.',
      );
      setText(statusNode, 'Still running');
    } catch (error) {
      removeLoading(loading);
      appendMessage(log, 'status', `Model conversation failed: ${error.message}`);
      setText(statusNode, 'Idle · solar-mini-4-5 · ultra');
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

  setText(statusNode, 'Idle · solar-mini-4-5 · ultra');
  if (jobState) jobState.textContent = 'Idle';
  if (jobElapsed) jobElapsed.textContent = '0s';
  refresh();
  statusTimer = setInterval(refresh, STATUS_MS);
  void statusTimer;
}