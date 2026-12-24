import { dispatchApi } from '../api/dispatch.mjs';

const fields = {
  state: document.getElementById('cloudflare-state'),
  copy: document.getElementById('cloudflare-copy'),
  mode: document.getElementById('cloudflare-mode'),
  login: document.getElementById('cloudflare-login'),
  emptyTitle: document.getElementById('cloudflare-empty-title'),
  emptyCopy: document.getElementById('cloudflare-empty-copy'),
  list: document.getElementById('worker-list'),
  sidebarTitle: document.querySelector('.sidebar-status-title'),
  sidebarCopy: document.querySelector('.sidebar-status-copy'),
};

function setText(node, value, fallback = '—') {
  if (!node) return;
  node.textContent = value === null || value === undefined || value === '' ? fallback : String(value);
}

function render(data) {
  const connected = data.state === 'ready';
  setText(fields.state, data.state_label || 'Cloudflare is not connected');
  setText(fields.copy, data.error?.message || (connected
    ? 'Read-only Worker inventory is loaded from your account.'
    : 'No account has been authenticated and no analytics data has been loaded.'));
  setText(fields.mode, connected ? 'READ-ONLY' : (data.login_available ? 'OAUTH REQUIRED' : 'NOT CONNECTED'));
  fields.login.hidden = !data.login_available;
  setText(fields.emptyTitle, connected ? 'Workers loaded' : (data.login_available ? 'Sign in to load Workers' : 'Connect an account to load Workers'));
  setText(fields.emptyCopy, connected
    ? 'These names come from your account.'
    : (data.login_available
      ? 'Continue the Cloudflare sign-in flow. The access token stays private.'
      : 'Configure an OAuth client or account ID before this view can load Workers.'));
  fields.list.replaceChildren();
  if (connected) {
    if (fields.sidebarTitle) fields.sidebarTitle.textContent = 'CLOUDFLARE';
    if (fields.sidebarCopy) fields.sidebarCopy.textContent = 'Read-only preview';
  }
  if (!connected) return;
  for (const name of data.workers || []) {
    const item = document.createElement('li');
    item.textContent = name;
    fields.list.appendChild(item);
  }
}

async function refresh() {
  try {
    const response = await dispatchApi(3001, 'cloudflare_workers', {});
    render(response.data);
  } catch (error) {
    setText(fields.state, 'Cloudflare unavailable');
    setText(fields.copy, error.message || 'The Cloudflare status could not be read.');
    setText(fields.mode, 'ERROR');
    fields.login.hidden = false;
  }
}

void refresh();
