import { dispatchApi } from '../api/dispatch.mjs';

const fields = {
  form: document.getElementById('github-form'),
  input: document.getElementById('github-repository'),
  button: document.getElementById('github-lookup'),
  note: document.getElementById('github-note'),
  state: document.getElementById('github-state'),
  result: document.getElementById('github-result'),
  copy: document.getElementById('github-copy'),
};

function setText(node, value, fallback = '—') {
  if (!node) return;
  node.textContent = value === null || value === undefined || value === '' ? fallback : String(value);
}

function row(label, value) {
  const item = document.createElement('div');
  item.className = 'data-row';
  const key = document.createElement('span');
  key.textContent = label;
  const val = document.createElement('span');
  val.textContent = value;
  item.append(key, val);
  return item;
}

function render(data) {
  setText(fields.state, data.state_label || 'GitHub unavailable');
  setText(fields.copy, data.message || (data.state === 'ready'
    ? 'Public metadata was read from the fixed GitHub service.'
    : 'The repository lookup did not return a usable summary.'));
  fields.result.replaceChildren();
  if (data.state !== 'ready') {
    fields.result.appendChild(row('Repository', '—'));
    fields.result.appendChild(row('Default branch', '—'));
    fields.result.appendChild(row('Language', '—'));
    fields.result.appendChild(row('Stars / forks', '—'));
    fields.result.appendChild(row('Last update', '—'));
    return;
  }
  const repo = data.repository || {};
  fields.result.append(
    row('Repository', repo.full_name),
    row('Default branch', repo.default_branch),
    row('Language', repo.language),
    row('Stars / forks', `${repo.stars ?? '—'} / ${repo.forks ?? '—'}`),
    row('Last update', repo.updated_at),
    row('Archived', repo.archived ? 'Yes' : 'No'),
  );
}

async function lookup() {
  const repository = fields.input.value.trim();
  if (!/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(repository)) {
    fields.note.textContent = 'Use owner/repository, for example octocat/Hello-World.';
    setText(fields.state, 'INVALID INPUT');
    fields.result.replaceChildren(row('Repository', '—'), row('Default branch', '—'), row('Language', '—'), row('Stars / forks', '—'), row('Last update', '—'));
    return;
  }
  fields.button.disabled = true;
  fields.note.textContent = 'Reading public repository metadata…';
  try {
    const response = await dispatchApi(2002, 'github', { repository });
    render(response.data);
    fields.note.textContent = dataNote(response.data);
  } catch (error) {
    setText(fields.state, 'GITHUB UNAVAILABLE');
    fields.copy.textContent = error.message || 'The GitHub lookup failed.';
    fields.note.textContent = 'The lookup could not be completed.';
  } finally {
    fields.button.disabled = false;
  }
}

function dataNote(data) {
  return data.state === 'ready'
    ? 'Public metadata only. No code was downloaded or executed.'
    : (data.error?.message || 'The lookup did not return a usable summary.');
}

fields.form.addEventListener('submit', (event) => {
  event.preventDefault();
  void lookup();
});
