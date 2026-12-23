const API_SOURCE = 'frontend';

export function buildApiPacket(index, destination, payload = {}) {
  if (!Number.isSafeInteger(index) || index <= 0) {
    throw new TypeError('API index must be a positive safe integer.');
  }
  if (typeof destination !== 'string' || destination.length < 1 || destination.length > 64) {
    throw new TypeError('API destination is invalid.');
  }
  if (payload === null || typeof payload !== 'object' || Array.isArray(payload)) {
    throw new TypeError('API payload must be an object.');
  }
  return { index, source: API_SOURCE, destination, payload };
}

export async function dispatchApi(index, destination, payload = {}, fetcher = fetch) {
  const packet = buildApiPacket(index, destination, payload);
  const response = await fetcher('/api/dispatch', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(packet),
  });
  let body;
  try {
    body = await response.json();
  } catch {
    throw new Error('API returned an invalid response.');
  }
  if (!response.ok || body.status !== 'ok') {
    throw new Error(body.error?.message || 'API request failed.');
  }
  return body;
}
