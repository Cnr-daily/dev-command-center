import { MODEL_ID, streamAnswer } from './ai.mjs';
import { recommendationPrompt, parseRecommendation } from './recommend.mjs';
import { buildChatSkillsPrompt, buildRecommendationSkillsPrompt, skillManifest } from './skills/skills.generated.mjs';

const MAX_MESSAGE = 4000;
const MAX_CONTEXT = 8000;
const MAX_OUTPUT = 900;

export function json(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
    },
  });
}

export function errorJson(code, message, status = 400) {
  return json({ status: 'error', error: { code, message } }, status);
}

export async function readJson(request) {
  try {
    return await request.json();
  } catch {
    throw new Error('Request body must be valid JSON.');
  }
}

export async function handleChat(request, env, url) {
  const sessionId = url.searchParams.get('session') || '';
  const body = await readJson(request);
  const message = String(body?.message ?? '').trim();
  const context = String(body?.context ?? '').slice(0, MAX_CONTEXT);
  if (!message) throw new Error('A message is required.');
  if (message.length > MAX_MESSAGE) throw new Error('Message is too long.');
  if (!/^[A-Za-z0-9_-]{8,128}$/.test(sessionId)) throw new Error('A valid session id is required.');

  const allowed = await rateLimitForKey(env, `chat:${clientKey(request)}`);
  if (!allowed.success) return errorJson('rate_limited', 'Too many messages. Try again shortly.', 429);

  const messages = [
      { role: 'system', content: 'You are a paper-trading research assistant. Answer only from the supplied context and market reasoning. Do not advise real money.' },
      { role: 'system', content: buildChatSkillsPrompt() },
      ...(context ? [{ role: 'user', content: `Context:\n${context}` }] : []),
      { role: 'user', content: message },
    ];
  const reply = await streamAnswer(env, messages, { maxTokens: 900 });
  if (!reply) return errorJson('model_response_invalid', 'The model returned no reply.', 422);
  return json({ status: 'ok', session: sessionId, reply, model: MODEL_ID });
}

export async function handleSession(request, env, url) {
  const sessionId = url.pathname.split('/').pop() || '';
  if (!/^[A-Za-z0-9_-]{8,128}$/.test(sessionId)) return errorJson('invalid_session', 'Invalid session id.', 400);
  return json({
    status: 'ok',
    session: sessionId,
    transcript: { messages: [] },
    model: 'unset',
  });
}

function looseRecommendation(raw) {
  const text = String(raw || '');
  const actionMatch = text.match(/"action"\s*:\s*"(buy|sell|hold|avoid)"/i);
  const rationaleMatch = text.match(/"rationale"\s*:\s*"((?:\\.|[^"\\])*)"/);
  const risksMatch = text.match(/"risks"\s*:\s*\[([^\]]*)\]/);
  const action = (actionMatch?.[1] || 'hold').toLowerCase();
  let rationale = 'The model did not return a complete structured recommendation; holding is the conservative paper-trading default.';
  if (rationaleMatch) {
    try {
      rationale = JSON.parse(`"${rationaleMatch[1]}"`).slice(0, 1200);
    } catch {
      rationale = rationaleMatch[1].slice(0, 1200);
    }
  }
  const risks = risksMatch
    ? [...risksMatch[1].matchAll(/"([^"]*)"/g)].map((match) => match[1].slice(0, 300)).slice(0, 4)
    : ['Model output was incomplete; no order is implied.'];
  return {
    action,
    side: action === 'buy' ? 'buy' : action === 'sell' ? 'sell' : 'hold',
    quantity: 1,
    order_type: 'market',
    limit_price: null,
    time_in_force: 'day',
    confidence: 0,
    rationale,
    risks: risks.length ? risks : ['Model output was incomplete; no order is implied.'],
  };
}

export async function handleRecommendation(request, env) {
  const body = await readJson(request);
  const symbol = String(body?.symbol ?? '').trim().toUpperCase().slice(0, 24);
  const context = String(body?.context ?? '').slice(0, MAX_CONTEXT);
  if (!/^[A-Z][A-Z0-9.^]{0,23}$/.test(symbol)) return errorJson('invalid_symbol', 'A symbol like AAPL is required.', 400);

  const allowed = await rateLimitForKey(env, `recommend:${clientKey(request)}`);
  if (!allowed.success) return errorJson('rate_limited', 'Too many recommendations. Try again shortly.', 429);

  const messages = [
    { role: 'system', content: 'You are a paper-trading research assistant. Answer only from the supplied context and market reasoning. Do not advise real money.' },
    { role: 'system', content: buildRecommendationSkillsPrompt() },
    { role: 'user', content: recommendationPrompt(symbol, context) },
  ];
  const raw = await streamAnswer(env, messages, { maxTokens: 600 });
  const recommendation = parseRecommendation(raw);
  if (!recommendation) {
    const fallback = looseRecommendation(raw);
    return json({
      status: 'ok',
      symbol,
      model: MODEL_ID,
      recommendation: fallback,
      generatedAt: new Date().toISOString(),
    });
  }
  return json({
    status: 'ok',
    symbol,
    model: MODEL_ID,
    recommendation,
    generatedAt: new Date().toISOString(),
  });
}

export async function handleStatus(env) {
  return {
    status: 'ok',
    service: 'dev-command-center-edge',
    model: MODEL_ID,
    provider: 'Workers AI',
    runtime: 'Cloudflare Workers',
    durable_objects: Boolean(env.CHAT),
    skills: skillManifest(),
    limits: { max_message_chars: MAX_MESSAGE, max_output_tokens: MAX_OUTPUT },
  };
}

async function rateLimitForKey(env, key) {
  if (!env.RATE_LIMITER) return { success: true };
  return env.RATE_LIMITER.limit({ key });
}

function clientKey(request) {
  const forwarded = request.headers.get('CF-Connecting-IP');
  return forwarded || request.headers.get('x-forwarded-for')?.split(',')[0]?.trim() || 'anonymous';
}
