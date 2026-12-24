import test from 'node:test';
import assert from 'node:assert/strict';
import { handleStatus, handleRecommendation } from './api.mjs';
import { parseRecommendation } from './recommend.mjs';

const env = {
  AI: {
    run: async () => ({
      response: JSON.stringify({
        action: 'hold',
        symbol: 'AAPL',
        side: 'hold',
        quantity: 1,
        order_type: 'market',
        limit_price: null,
        time_in_force: 'day',
        confidence: 0.2,
        rationale: 'Thin context.',
        risks: ['No data'],
      }),
    }),
  },
  RATE_LIMITER: { limit: async () => ({ success: true }) },
  CHAT: { get: () => ({ fetch: async () => Response.json({ status: 'ok', reply: 'ok' }) }) },
};

function request(method, path, body) {
  return new Request(`http://localhost${path}`, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
}

test('status reports the model and limits', async () => {
  const response = await handleStatus(env);
  const body = await response;
  assert.equal(body.status, 'ok');
  assert.equal(body.model, '@cf/meta/llama-3.3-70b-instruct-fp8-fast');
  assert.equal(body.durable_objects, true);
  assert.equal(body.limits.max_output_tokens, 900);
});

test('recommend returns a validated paper order', async () => {
  const response = await handleRecommendation(request('POST', '/api/recommend', { symbol: 'aapl', context: 'quiet market' }), env);
  const body = await response.json();
  assert.equal(response.status, 200);
  assert.equal(body.symbol, 'AAPL');
  assert.equal(body.recommendation.action, 'hold');
  assert.equal(body.recommendation.side, 'hold');
});

test('recommend rejects an invalid symbol before calling the model', async () => {
  const response = await handleRecommendation(request('POST', '/api/recommend', { symbol: 'not a symbol' }), env);
  const body = await response.json();
  assert.equal(response.status, 400);
  assert.equal(body.error.code, 'invalid_symbol');
});
