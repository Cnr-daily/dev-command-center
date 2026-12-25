const MAX_MESSAGES = 200;
const TRANSCRIPT_KEY = 'transcript';

export class ChatSessionV2 {
  constructor(state, env) {
    this.state = state;
    this.env = env;
  }

  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname === '/internal/session' && request.method === 'GET') {
      const transcript = await this.transcript();
      return Response.json({
        status: 'ok',
        session: url.searchParams.get('session') || '',
        transcript,
        model: this.env.MODEL || 'unset',
      });
    }
    if (url.pathname === '/internal' && request.method === 'POST') {
      const body = await request.json().catch(() => null);
      if (!body?.message) return Response.json({ status: 'error', error: 'message required' }, { status: 400 });
      const transcript = await this.transcript();
      transcript.messages.push({ role: 'user', content: body.message, at: Date.now() });
      await this.state.storage.put(TRANSCRIPT_KEY, transcript);
      const answer = await this.answer(body);
      transcript.messages.push({ role: 'assistant', content: answer, at: Date.now() });
      await this.state.storage.put(TRANSCRIPT_KEY, transcript);
      return Response.json({ status: 'ok', reply: answer });
    }
    return Response.json({ status: 'error', error: 'not found' }, { status: 404 });
  }

  async transcript() {
    const stored = await this.state.storage.get(TRANSCRIPT_KEY);
    if (stored && Array.isArray(stored.messages)) return stored;
    return { messages: [], createdAt: Date.now() };
  }

  async answer(body) {
    try {
      const { streamAnswer } = await import('./ai.mjs');
      const messages = [
        { role: 'system', content: 'You are a concise research assistant for a paper-trading console. Answer in plain prose, 2-5 sentences, no tool calls.' },
        ...(body.context ? [{ role: 'user', content: `Context:\n${body.context}` }] : []),
        { role: 'user', content: body.message },
      ];
      const text = await streamAnswer(this.env, messages, { maxTokens: 900 });
      return text || 'The model returned an empty answer.';
    } catch (error) {
      return `Research unavailable: ${error.message}`;
    }
  }
}

export class ChatSession extends ChatSessionV2 {}
