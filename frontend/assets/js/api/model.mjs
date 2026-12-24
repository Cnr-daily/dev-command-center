import { dispatchApi } from './dispatch.mjs';

const DESTINATION = 'model_dashboard';

export const MODEL_ROUTES = Object.freeze({
  status: 6001,
  start: 6002,
  poll: 6003,
});

export async function status(fetcher) {
  return dispatchApi(MODEL_ROUTES.status, DESTINATION, {}, fetcher);
}

export async function start(message, sessionId, context = '', fetcher) {
  const payload = { message, session_id: sessionId };
  if (context) payload.context = context;
  return dispatchApi(MODEL_ROUTES.start, DESTINATION, payload, fetcher);
}

export async function poll(jobId, fetcher) {
  return dispatchApi(MODEL_ROUTES.poll, DESTINATION, { job_id: jobId }, fetcher);
}