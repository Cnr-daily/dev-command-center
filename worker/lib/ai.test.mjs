import test from 'node:test';
import assert from 'node:assert/strict';
import { extractText, parseSse } from './ai.mjs';
import { parseRecommendation, recommendationPrompt } from './recommend.mjs';

test('extractText handles Workers AI and OpenAI shaped payloads', () => {
  assert.equal(extractText({ response: 'hello' }), 'hello');
  assert.equal(extractText({ choices: [{ message: { content: 'world' } }] }), 'world');
  assert.equal(extractText({ choices: [{ text: 'plain' }] }), 'plain');
  assert.equal(extractText({}), '');
});

test('parseSse extracts data frames and ignores done markers', () => {
  const frames = parseSse('data: {"response":"a"}\n\ndata: [DONE]\n\n');
  assert.deepEqual(frames, ['{"response":"a"}', '[DONE]']);
});

test('parseRecommendation validates action, side, and conservative defaults', () => {
  const parsed = parseRecommendation('Here is the JSON: {"action":"BUY","symbol":"AAPL","quantity":10,"order_type":"limit","limit_price":100.5,"time_in_force":"gtc","confidence":0.8,"rationale":"Test","risks":["risk"]}');
  assert.equal(parsed.action, 'buy');
  assert.equal(parsed.side, 'buy');
  assert.equal(parsed.quantity, 10);
  assert.equal(parsed.order_type, 'limit');
  assert.equal(parsed.limit_price, 100.5);
  assert.equal(parsed.time_in_force, 'gtc');
  assert.equal(parsed.confidence, 0.8);
  assert.deepEqual(parsed.risks, ['risk']);
});

test('parseRecommendation rejects unknown actions and malformed JSON', () => {
  assert.equal(parseRecommendation('{"action":"market_buy"}'), null);
  assert.equal(parseRecommendation('not json'), null);
  assert.equal(parseRecommendation(''), null);
});

test('recommendation prompt asks for a stable JSON shape', () => {
  const prompt = recommendationPrompt('AAPL', 'context');
  assert.match(prompt, /"action"/);
  assert.match(prompt, /AAPL/);
  assert.match(prompt, /context/);
});
