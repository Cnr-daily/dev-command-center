import { handleChat, handleSession, handleRecommendation, handleStatus, json, errorJson, readJson } from './lib/api.mjs';

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;

    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: corsHeaders() });
    }

    if (path === '/api/status' && request.method === 'GET') {
      return json(await handleStatus(env));
    }

    if (path === '/api/chat' && request.method === 'POST') {
      return await handleChat(request, env, url);
    }

    if (path.startsWith('/api/session/') && request.method === 'GET') {
      return await handleSession(request, env, url);
    }

    if (path === '/api/recommend' && request.method === 'POST') {
      return await handleRecommendation(request, env, url);
    }

    if (path === '/api') {
      return json({
        service: 'dev-command-center-edge',
        model: env.MODEL || 'unset',
        runtime: 'Cloudflare Workers',
        docs: '/api/status',
      });
    }

    if (path.startsWith('/api/')) {
      return errorJson('not_found', 'No route for this path.', 404);
    }

    if (env.ASSETS) {
      return env.ASSETS.fetch(request);
    }

    return errorJson('not_found', 'No route for this path.', 404);
  },
};

function corsHeaders() {
  return {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Vary': 'Origin',
  };
}
