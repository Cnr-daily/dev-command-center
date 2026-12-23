import { dispatchApi } from './dispatch.mjs';

const DESTINATION = 'trading_terminal';

export const TERMINAL_ROUTES = Object.freeze({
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

export async function status(fetcher) {
  return dispatchApi(TERMINAL_ROUTES.status, DESTINATION, {}, fetcher);
}

export async function analyze(payload, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.analyze, DESTINATION, payload, fetcher);
}

export async function discover(payload, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.discover, DESTINATION, payload, fetcher);
}

export async function stress(payload, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.stress, DESTINATION, payload, fetcher);
}

export async function chatStart(message, sessionId, context = '', fetcher) {
  const payload = { message, session_id: sessionId };
  if (context) payload.context = context;
  return dispatchApi(TERMINAL_ROUTES.chat_start, DESTINATION, payload, fetcher);
}

export async function chatStatus(jobId, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.chat_status, DESTINATION, { job_id: jobId }, fetcher);
}

export async function alpacaAssets(payload = {}, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.alpaca_assets, DESTINATION, payload, fetcher);
}

export async function placeOrder(payload, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.place_order, DESTINATION, payload, fetcher);
}

export async function candles(payload, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.alpaca_candles, DESTINATION, payload, fetcher);
}

export async function hermesRecommend(payload, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.hermes_recommend, DESTINATION, payload, fetcher);
}

export async function hermesRecommendStatus(jobId, fetcher) {
  return dispatchApi(TERMINAL_ROUTES.hermes_recommend_status, DESTINATION, { job_id: jobId }, fetcher);
}