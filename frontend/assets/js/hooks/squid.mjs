import { dispatchApi } from '../api/dispatch.mjs';

const ROUTES = {
  status: 4001,
  preview: 4002,
  apply: 4003,
  action: 4004,
};
const DESTINATION = 'squid_proxy';
const PHRASES = {
  start: 'START SQUID',
  pause: 'PAUSE SQUID',
  resume: 'RESUME SQUID',
  stop: 'STOP SQUID',
};

let previewReady = false;
let applyReady = false;
let serviceReady = false;

const fields = {
  headline: document.getElementById('squid-headline'),
  copy: document.getElementById('squid-copy'),
  state: document.getElementById('squid-state'),
  serviceState: document.getElementById('squid-service-state'),
  address: document.getElementById('squid-address'),
  port: document.getElementById('squid-port'),
  configState: document.getElementById('squid-config-state'),
  validation: document.getElementById('squid-validation'),
  auth: document.getElementById('squid-auth'),
  filter: document.getElementById('squid-filter'),
  endpointNote: document.getElementById('squid-endpoint-note'),
  controlState: document.getElementById('control-state'),
  controlDescription: document.getElementById('control-description'),
  serviceAction: document.getElementById('service-action'),
  serviceRequest: document.getElementById('service-request'),
  serviceConfirm: document.getElementById('service-confirm'),
  serviceNote: document.getElementById('service-note'),
  logState: document.getElementById('log-state'),
  logRows: document.getElementById('log-rows'),
  logNote: document.getElementById('log-note'),
  connectionsState: document.getElementById('connections-state'),
  sourceNetworks: document.getElementById('source-networks'),
  outboundDestinations: document.getElementById('outbound-destinations'),
  logSummary: document.getElementById('log-summary'),
  filterState: document.getElementById('filter-state'),
  filterNote: document.getElementById('filter-note'),
  domainInput: document.getElementById('domain-input'),
  previewFilter: document.getElementById('preview-filter'),
  applyFilter: document.getElementById('apply-filter'),
  filterConfirm: document.getElementById('filter-confirm'),
  filterPreview: document.getElementById('filter-preview'),
  logNote: document.getElementById('log-note'),
  sidebarState: document.getElementById('sidebar-state'),
  sidebarCopy: document.getElementById('sidebar-copy'),
};

function setText(node, value, fallback = '—') {
  if (!node) return;
  node.textContent = value === null || value === undefined || value === '' ? fallback : String(value);
}

function list(value, empty = 'None configured') {
  if (!Array.isArray(value) || !value.length) return empty;
  return value.slice(0, 8).join(', ') + (value.length > 8 ? ` (+${value.length - 8} more)` : '');
}

function destinationSummary(connections) {
  const counts = connections.outbound_destination_counts;
  if (!Array.isArray(counts) || !counts.length) {
    return list(connections.outbound_destinations, 'No destinations parsed');
  }
  const summary = counts.slice(0, 8).map((item) => `${item.host} (${item.requests})`).join(', ');
  return summary + (counts.length > 8 ? ` (+${counts.length - 8} more)` : '');
}

function rows(entries) {
  const fragment = document.createDocumentFragment();
  for (const entry of entries) {
    const row = document.createElement('tr');
    const values = [
      entry.timestamp,
      entry.client,
      entry.method,
      entry.destination,
      entry.path,
      String(entry.status),
      entry.bytes === null || entry.bytes === undefined ? '—' : String(entry.bytes),
    ];
    for (const value of values) {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.appendChild(cell);
    }
    fragment.appendChild(row);
  }
  return fragment;
}

function render(data) {
  const endpoint = data.endpoint || {};
  const config = data.config || {};
  const connections = data.connections || {};
  const entries = connections.recent_requests || [];

  setText(fields.headline, data.state_label || data.state || 'Squid status');
  setText(fields.copy, `Local address ${endpoint.summary || 'not detected'}. Configuration is read from ${config.path || 'the Squid config'}.`);
  setText(fields.state, data.state || 'unknown');
  setText(fields.serviceState, data.state_label || data.state || 'UNKNOWN');
  setText(fields.address, endpoint.summary || 'No listener detected');
  setText(fields.port, endpoint.port ?? '—');
  setText(fields.configState, config.valid ? `${config.state} · valid` : config.state);
  setText(fields.validation, config.valid ? 'Passed' : 'Not verified');
  setText(fields.auth, config.auth_configured ? 'Configured' : 'Not configured');
  setText(fields.filter, data.filter_actions_enabled ? 'Ready' : (config.managed_include_supported ? 'Helper unavailable' : 'Not supported'));
  setText(fields.endpointNote, `Callable address: ${endpoint.summary || 'not detected'}. The filter file is ${config.managed_filter_path || 'not managed'}.`);

  const serviceEnabled = data.service_actions_enabled === true;
  serviceReady = serviceEnabled;
  previewReady = config.managed_include_supported === true;
  applyReady = data.filter_actions_enabled === true;
  fields.serviceAction.disabled = !serviceReady;
  fields.serviceConfirm.disabled = !serviceReady;
  fields.serviceRequest.disabled = !serviceReady;
  fields.previewFilter.disabled = !previewReady;
  fields.applyFilter.disabled = !applyReady;
  setText(fields.controlState, serviceEnabled ? 'READY' : 'LOCKED');
  setText(fields.filterState, applyReady ? 'READY' : (previewReady ? 'PREVIEW ONLY' : 'LOCKED'));
  setText(fields.controlDescription, serviceEnabled
    ? 'Approve an action with its exact phrase. The local authorization prompt must be accepted.'
    : 'Service controls are unavailable until the local Squid service can be authorized.');
  setText(fields.filterNote, applyReady
    ? 'Filter changes are validated, backed up, and rolled back if Squid rejects them.'
    : (previewReady
      ? 'Preview is available. Apply needs the root-owned helper installed.'
      : 'Filter changes need a managed Squid include and the root-owned helper.'));

  setText(fields.logState, connections.log_readable ? `${entries.length} recent` : (connections.log_status || 'UNAVAILABLE'));
  setText(fields.connectionsState, connections.log_readable ? 'LOG READABLE' : (connections.log_state || 'UNAVAILABLE'));
  setText(fields.sourceNetworks, list(connections.source_networks, 'No CIDR source rules'));
  setText(fields.outboundDestinations, destinationSummary(connections));
  setText(fields.logSummary, connections.log_readable ? `${entries.length} recent entries` : (connections.log_status || 'Unavailable'));
  setText(fields.logNote, connections.log_readable
    ? 'Recent entries are read from the local Squid access log. Query strings are omitted.'
    : `Access log ${connections.log_state || 'unavailable'} at ${connections.log_path || 'the configured path'}. Read access is required to show requests.`);

  if (!connections.log_readable) {
    fields.logRows.replaceChildren();
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.colSpan = 7;
    cell.textContent = connections.log_readable ? '' : `Access log ${connections.log_state || 'unavailable'} (${connections.log_path || 'unknown path'}).`;
    row.appendChild(cell);
    fields.logRows.appendChild(row);
  } else if (!entries.length) {
    fields.logRows.replaceChildren();
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.colSpan = 7;
    cell.textContent = 'No parsable requests in the recent log window.';
    row.appendChild(cell);
    fields.logRows.appendChild(row);
  } else {
    fields.logRows.replaceChildren(rows(entries));
  }

  setText(fields.sidebarState, data.state_label || 'SQUID');
  setText(fields.sidebarCopy, data.state_label || 'Squid status');
}

function showFailure(message) {
  setText(fields.headline, 'Squid update failed');
  setText(fields.copy, message);
  setText(fields.state, 'ERROR');
  setText(fields.serviceState, 'ERROR');
  setText(fields.controlState, 'LOCKED');
  setText(fields.filterState, 'LOCKED');
}

async function request(route, payload = {}) {
  const response = await dispatchApi(ROUTES[route], DESTINATION, payload);
  return response.data;
}

async function refresh() {
  try {
    render(await request('status'));
  } catch (error) {
    showFailure(error.message || 'The local Squid service could not be read.');
  }
}

function parseDomains() {
  return fields.domainInput.value.split(/[\n,]+/).map((value) => value.trim()).filter(Boolean);
}

function setBusy(busy) {
  fields.serviceAction.disabled = busy || !serviceReady;
  fields.serviceConfirm.disabled = busy || !serviceReady;
  fields.serviceRequest.disabled = busy || !serviceReady;
  fields.previewFilter.disabled = busy || !previewReady;
  fields.applyFilter.disabled = busy || !applyReady;
}

async function runService() {
  const action = fields.serviceAction.value;
  const phrase = fields.serviceConfirm.value.trim().toUpperCase();
  if (phrase !== PHRASES[action]) {
    fields.serviceNote.textContent = `Type ${PHRASES[action]} exactly, then try again.`;
    return;
  }
  setBusy(true);
  fields.serviceNote.textContent = `Waiting for local authorization to ${action} Squid…`;
  try {
    await request('action', { action, confirmation: phrase });
    fields.serviceNote.textContent = `${action} completed. Refreshing status…`;
    await refresh();
  } catch (error) {
    fields.serviceNote.textContent = error.message || 'The service action was not completed.';
  } finally {
    setBusy(false);
  }
}

async function preview() {
  setBusy(true);
  fields.filterNote.textContent = 'Validating the proposed filter…';
  try {
    const data = await request('preview', { domains: parseDomains() });
    fields.filterPreview.textContent = data.config_preview || 'No filter content.';
    fields.filterNote.textContent = data.changed ? 'Preview is ready. Enter the apply phrase to commit it.' : 'No change from the current filter.';
  } catch (error) {
    fields.filterPreview.textContent = '';
    fields.filterNote.textContent = error.message || 'The filter preview failed.';
  } finally {
    setBusy(false);
  }
}

async function apply() {
  const phrase = fields.filterConfirm.value.trim().toUpperCase();
  if (phrase !== 'APPLY SQUID FILTER') {
    fields.filterNote.textContent = 'Type APPLY SQUID FILTER exactly, then try again.';
    return;
  }
  setBusy(true);
  fields.filterNote.textContent = 'Validating, backing up, and applying the filter…';
  try {
    await request('apply', { domains: parseDomains(), confirmation: phrase });
    fields.filterNote.textContent = 'Filter applied and Squid reloaded.';
    fields.filterPreview.textContent = '';
    await refresh();
  } catch (error) {
    fields.filterNote.textContent = error.message || 'The filter was not applied.';
  } finally {
    setBusy(false);
  }
}

fields.serviceRequest.addEventListener('click', runService);
fields.previewFilter.addEventListener('click', preview);
fields.applyFilter.addEventListener('click', apply);
void refresh();
