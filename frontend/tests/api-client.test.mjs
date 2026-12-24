import assert from 'node:assert/strict';
import test from 'node:test';

import { buildApiPacket, dispatchApi } from '../assets/js/api/dispatch.mjs';
import { TERMINAL_ROUTES, analyze, alpacaAssets, candles, chatStart, placeOrder } from '../assets/js/api/terminal.mjs';
import { MODEL_ROUTES, start as modelStart, poll as modelPoll, status as modelStatus } from '../assets/js/api/model.mjs';


test('packet carries the indexed route and explicit source/destination', () => {
  assert.deepEqual(buildApiPacket(2001, 'repositories', {}), {
    index: 2001,
    source: 'frontend',
    destination: 'repositories',
    payload: {},
  });
});

test('packet rejects invalid indexes and payloads', () => {
  assert.throws(() => buildApiPacket(2.5, 'repositories', {}), TypeError);
  assert.throws(() => buildApiPacket(2001, '', {}), TypeError);
  assert.throws(() => buildApiPacket(2001, 'repositories', []), TypeError);
});

test('dispatch posts JSON to the same-origin indexed endpoint', async () => {
  let captured;
  const responseBody = { status: 'ok', index: 2001, data: { state: 'not_configured' } };
  const fakeFetch = async (url, options) => {
    captured = { url, options };
    return { ok: true, json: async () => responseBody };
  };
  const result = await dispatchApi(2001, 'repositories', {}, fakeFetch);
  assert.equal(captured.url, '/api/dispatch');
  assert.equal(captured.options.method, 'POST');
  assert.equal(captured.options.credentials, 'same-origin');
  assert.deepEqual(JSON.parse(captured.options.body), buildApiPacket(2001, 'repositories', {}));
  assert.equal(result.data.state, 'not_configured');
});

test('terminal route map uses indexed destinations', () => {
  assert.deepEqual(TERMINAL_ROUTES, {
    status: 5001,
    analyze: 5002,
    discover: 5003,
    stress: 5004,
    chat_start: 5005,
    chat_status: 5006,
    alpaca_assets: 5007,
           place_order: 5008,
           alpaca_candles: 5009,
           hermes_recommend: 5010,
           hermes_recommend_status: 5011,
         });
});

test('terminal packets use the indexed routes', async () => {
  const captured = [];
  const fakeFetch = async (_url, options) => {
    captured.push(JSON.parse(options.body));
    return { ok: true, json: async () => ({ status: 'ok', data: { state: 'ready' } }) };
  };
  await analyze({ prices_y: [1, 2], prices_x: [3, 4] }, fakeFetch);
  await chatStart('hello', 'session', 'desk context', fakeFetch);
  await alpacaAssets({ limit: 10 }, fakeFetch);
  await placeOrder({ symbol: 'AAPL', qty: 1, side: 'buy', type: 'market' }, fakeFetch);
  await candles({ symbol: 'AAPL', timeframe: '1Day', limit: 10 }, fakeFetch);
  assert.equal(captured[0].index, 5002);
  assert.equal(captured[0].destination, 'trading_terminal');
  assert.deepEqual(captured[0].payload, { prices_y: [1, 2], prices_x: [3, 4] });
  assert.equal(captured[1].index, 5005);
  assert.deepEqual(captured[1].payload, {
    message: 'hello',
    session_id: 'session',
    context: 'desk context',
  });
  assert.equal(captured[2].index, 5007);
  assert.deepEqual(captured[2].payload, { limit: 10 });
  assert.equal(captured[3].index, 5008);
  assert.deepEqual(captured[3].payload, { symbol: 'AAPL', qty: 1, side: 'buy', type: 'market' });
  assert.equal(captured[4].index, 5009);
  assert.deepEqual(captured[4].payload, { symbol: 'AAPL', timeframe: '1Day', limit: 10 });
});

test('model route map uses indexed routes', () => {
  assert.deepEqual(MODEL_ROUTES, { status: 6001, start: 6002, poll: 6003 });
});

test('model packets use the indexed routes', async () => {
  const captured = [];
  const fakeFetch = async (_url, options) => {
    captured.push(JSON.parse(options.body));
    return { ok: true, json: async () => ({ status: 'ok', data: { state: 'ready' } }) };
  };
  await modelStatus(fakeFetch);
  await modelStart('hello', 'session', 'context', fakeFetch);
  await modelPoll('job-1', fakeFetch);
  assert.equal(captured[0].index, 6001);
  assert.equal(captured[0].destination, 'model_dashboard');
  assert.equal(captured[1].index, 6002);
  assert.deepEqual(captured[1].payload, {
    message: 'hello',
    session_id: 'session',
    context: 'context',
  });
  assert.equal(captured[2].index, 6003);
  assert.deepEqual(captured[2].payload, { job_id: 'job-1' });
});

test('dispatch rejects backend routing errors', async () => {
  const fakeFetch = async () => ({
    ok: false,
    json: async () => ({ status: 'error', error: { message: 'Destination mismatch.' } }),
  });
  await assert.rejects(dispatchApi(2001, 'repositories', {}, fakeFetch), /Destination mismatch/);
});
