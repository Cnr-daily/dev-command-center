import { handleChat, handleSession, handleRecommendation, handleStatus, json, errorJson, readJson } from './lib/api.mjs';
import { ChatSession, ChatSessionV2 } from './lib/chat-do.mjs';

const GITHUB_REPO = 'Cnr-daily/dev-command-center';
const GITHUB_BRANCH = 'main';
const ASSET_CACHE_VERSION = '20261225g';
const assetCache = new Map();

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
};

async function fetchFromGitHub(path) {
  if (path.includes('..') || path.includes('//')) return null;
  const cacheKey = `${path}?v=${ASSET_CACHE_VERSION}`;
  if (assetCache.has(cacheKey)) return assetCache.get(cacheKey);
  const url = `https://cdn.jsdelivr.net/gh/Cnr-daily/dev-command-center@main/frontend${path}?v=${ASSET_CACHE_VERSION}`;
  try {
    const response = await fetch(url);
    if (!response.ok) return null;
    const body = await response.blob();
    const extension = path.slice(path.lastIndexOf('.')).toLowerCase();
    const type = MIME_TYPES[extension] || 'application/octet-stream';
    const cached = { body, type };
    assetCache.set(cacheKey, cached);
    const headers = { 'Content-Type': cached.type };
    if (/text\/html|text\/css|javascript/i.test(cached.type)) {
      headers['Cache-Control'] = 'no-cache, must-revalidate';
    } else {
      headers['Cache-Control'] = 'public, max-age=3600';
    }
    return new Response(cached.body, { headers });
  } catch {
    return null;
  }
}

function cacheSafe(response) {
  const type = response.headers.get('content-type') || '';
  if (!/text\/html|text\/css|javascript/i.test(type)) return response;
  const headers = new Headers(response.headers);
  headers.set('Cache-Control', 'no-cache, must-revalidate');
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

async function handleDispatch(request) {
  let packet;
  try {
    packet = await request.json();
  } catch {
    return errorJson('bad_request', 'Invalid JSON body.', 400);
  }
  if (packet?.index !== 3001 || packet?.destination !== 'cloudflare_workers') {
    return errorJson('not_found', 'No route for this API.', 404);
  }
  return json({
    status: 'ok',
    data: {
      state: 'ready',
      state_label: 'Worker inventory (preview)',
      login_available: false,
      workers: ['dev-command-center-edge'],
    },
  });
}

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

    if (path === '/api/dispatch' && request.method === 'POST') {
      return await handleDispatch(request);
    }

    if (path.startsWith('/api/')) {
      return errorJson('not_found', 'No route for this path.', 404);
    }

    if (env.ASSETS) {
      return cacheSafe(await env.ASSETS.fetch(request));
    }

    const assetPath = path === '/' ? '/index.html' : path;
    const remote = await fetchFromGitHub(assetPath);
    if (remote) return remote;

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

export { ChatSession, ChatSessionV2 };
