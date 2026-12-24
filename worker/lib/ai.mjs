export const MODEL_ID = '@cf/meta/llama-3.3-70b-instruct-fp8-fast';

export async function streamAnswer(env, messages, { maxTokens = 900 } = {}) {
  const response = await env.AI.run(MODEL_ID, {
    messages,
    max_tokens: maxTokens,
    stream: true,
  });
  if (!response || typeof response.pipeTo !== 'function') {
    const text = typeof response?.response === 'string' ? response.response : '';
    if (!text) throw new Error('The model returned no text.');
    return text;
  }
  const reader = response.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let full = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index;
    while ((index = buffer.indexOf('\n\n')) !== -1) {
      const raw = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      if (!raw.startsWith('data:')) continue;
      const payload = raw.replace(/^data:\s?/, '').trim();
      if (!payload || payload === '[DONE]') continue;
      try {
        const text = extractText(JSON.parse(payload));
        if (text) full += text;
      } catch {
        // Ignore keep-alive frames that are not JSON.
      }
    }
  }
  if (buffer.trim() && buffer.trim() !== '[DONE]') {
    try {
      const text = extractText(JSON.parse(buffer));
      if (text) full += text;
    } catch {
      // Ignore a trailing partial frame.
    }
  }
  return full;
}

export function extractText(payload) {
  if (typeof payload === 'string') return payload;
  if (!payload || typeof payload !== 'object') return '';
  const candidates = [
    payload.response,
    payload.choices?.[0]?.message?.content,
    payload.choices?.[0]?.text,
    payload.result?.response,
    payload.message?.content,
  ];
  for (const candidate of candidates) {
    if (typeof candidate === 'string') return candidate;
    if (Array.isArray(candidate)) {
      const text = candidate.map((part) => (typeof part === 'string' ? part : part?.text ?? '')).join('');
      if (text) return text;
    }
  }
  return '';
}

export function parseSse(buffer) {
  return buffer.split('\n\n').filter(Boolean).map((frame) => {
    const data = frame.split('\n').find((line) => line.startsWith('data:'));
    return data ? data.replace(/^data:\s?/, '').trim() : '';
  }).filter(Boolean);
}
