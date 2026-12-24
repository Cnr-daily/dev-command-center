# Edge worker

This directory deploys the Dev Command Center as a Cloudflare Worker. It serves the
static frontend from `../frontend` and provides the cloud AI endpoints used by the
trade terminal and model console.

## Routes

- `GET /api/status` — model, provider, Durable Object availability, and limits.
- `POST /api/chat?session=<id>` — JSON `{ "message": "...", "context": "..." }`
  and returns `{ "status": "ok", "reply": "..." }`. Sessions are stored in a
  Durable Object per session id.
- `GET /api/session/<id>` — returns the stored transcript for a session.
- `POST /api/recommend` — JSON `{ "symbol": "AAPL", "context": "..." }` and returns
  a validated paper-trading recommendation object.

## Bindings and limits

- `AI` — Workers AI, model `@cf/meta/llama-3.3-70b-instruct-fp8-fast`.
- `CHAT` — SQLite-backed Durable Object class `ChatSession`, one instance per session.
- `API_LIMIT` — 30 requests per minute per client, per Cloudflare location.

Messages are capped at 4,000 characters, context at 8,000, and output at 900 tokens.
The recommendation endpoint validates the model JSON and returns `422` if the shape
is unusable. Nothing in this Worker trades orders or reads local files.

## Local checks

```sh
node --test worker/lib/ai.test.mjs
npx wrangler deploy --dry-run --config worker/wrangler.jsonc
```

The dry-run requires Cloudflare authentication; the unit tests do not.

## Deploy

This worker is deployed from this repository by GitHub Actions using Wrangler.
Push to `main` or run the **Deploy Cloudflare Worker** workflow manually. The
workflow uses `worker/wrangler.jsonc`, bundles `../frontend` as Workers Assets,
and stores the Cloudflare API token as a repository secret. Do not upload the
Worker script manually; that bypasses the deployment files and asset bindings.
