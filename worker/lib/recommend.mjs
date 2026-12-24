const ACTION_WORDS = ['buy', 'sell', 'hold', 'avoid'];

export function recommendationPrompt(symbol, context) {
  return [
    'You are helping with paper-trading research, not real-money advice.',
    `Symbol: ${symbol}`,
    'Context:',
    context || 'No additional context was supplied.',
    '',
    'Return a single JSON object with exactly these keys and no markdown:',
    '{"action":"buy|sell|hold|avoid","symbol":"<SYMBOL>","side":"buy|sell","quantity":<number>,"order_type":"market|limit|stop","limit_price":<number|null>,"time_in_force":"day|gte|opg|ioc|fok|gtc","confidence":<0-1>,"rationale":"<2-3 sentences>","risks":["<risk>","<risk>"]}',
    'Use a conservative quantity. If the context is thin, choose hold and explain why.',
  ].join('\n');
}

export function parseRecommendation(raw) {
  if (!raw) return null;
  const start = raw.indexOf('{');
  const end = raw.lastIndexOf('}');
  if (start === -1 || end <= start) return null;
  let parsed;
  try {
    parsed = JSON.parse(raw.slice(start, end + 1));
  } catch {
    return null;
  }
  if (!parsed || typeof parsed !== 'object') return null;
  const action = String(parsed.action ?? '').toLowerCase();
  if (!ACTION_WORDS.includes(action)) return null;
  const side = action === 'buy' ? 'buy' : action === 'sell' ? 'sell' : 'hold';
  const quantity = Number(parsed.quantity);
  const limitPrice = parsed.limit_price === null || parsed.limit_price === undefined ? null : Number(parsed.limit_price);
  return {
    action,
    side,
    quantity: Number.isFinite(quantity) && quantity > 0 ? quantity : 1,
    order_type: ['market', 'limit', 'stop'].includes(parsed.order_type) ? parsed.order_type : 'market',
    limit_price: limitPrice !== null && Number.isFinite(limitPrice) && limitPrice > 0 ? limitPrice : null,
    time_in_force: ['day', 'gte', 'opg', 'ioc', 'fok', 'gtc'].includes(parsed.time_in_force) ? parsed.time_in_force : 'day',
    confidence: Math.min(1, Math.max(0, Number(parsed.confidence) || 0)),
    rationale: String(parsed.rationale ?? '').slice(0, 1200),
    risks: Array.isArray(parsed.risks) ? parsed.risks.map((risk) => String(risk).slice(0, 300)).slice(0, 4) : [],
  };
}
