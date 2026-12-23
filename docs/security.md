# Security and operational boundaries

This project can inspect source repositories, access a Cloudflare account, and interact with a local network service. Keep each integration narrow and transparent.

## Git repositories

- Require the user to choose allowed repository roots; resolve paths and reject traversal outside them.
- Begin with read-only status, history, and structure analysis.
- Do not execute repository hooks or arbitrary project commands during scanning.
- Ask for confirmation before pull, checkout, commit, push, deletion, or other mutations.

## GitHub

- Query the fixed `api.github.com` host only; reject arbitrary URLs or caller-selected destinations.
- Validate `owner/repository` before building the path.
- Return sanitized repository fields only. Never return tokens, full environment data, or repository contents.
- Public lookups need no credentials. A server-side `GITHUB_TOKEN` may be used for private repositories.

## Cloudflare

- Use the self-managed OAuth 2.0 authorization-code flow with the read-only `workers-platform.read` scope.
- Create the OAuth client with a loopback redirect URI such as `http://127.0.0.1:8765/oauth/cloudflare/callback`.
- Store client credentials and account ID outside source control. Never commit `.env` files or print tokens in logs.
- Exchange the authorization code server-side and store the access token outside the repository with owner-only permissions. Never return it to the browser.
- Request only the permissions required for the selected account and analytics.
- Show a clear disconnected/error state rather than fabricated statistics.
- Verify the token before listing Worker names, return names only, and never include the access token or Authorization header in responses.

## Local Squid proxy

- Scope the feature to the user's own Linux host; do not add remote proxy scanning or third-party targeting.
- Start with read-only service status and sanitized configuration inspection.
- Never expose proxy passwords, ACL secrets, or private addresses unnecessarily. Single-address source ACLs are omitted; CIDR rules are shown.
- Do not permit arbitrary commands. Any configuration write, reload, restart, enable, or disable must be an explicit, confirmed action with a visible preview and a recoverable backup where applicable.
- Filter writes execute only a root-owned helper outside the writable source tree. The installer must set owner root and mode not group/world-writable.
- Access logs are read only when the local API process has permission. If unreadable, show an unavailable state; do not fabricate entries. Query strings are stripped from displayed destinations.

## Local API engine

- Accept only a bounded JSON packet with an integer route index, the fixed frontend source identifier, a registered destination, and an object payload.
- Resolve the index with a dictionary lookup, then verify the source/destination pair against the registered route before dispatch.
- Reject unknown routes and mismatches without calling a handler. Never accept a caller-selected URL, shell command, module import, or external network destination.
- Treat source/destination fields as routing checks, not authentication. Keep the server loopback-only and do not enable permissive CORS.
- Keep handlers read-only/disconnected until the matching frontend feature and integration are reviewed.

## Dashboard and logs

- Bind to loopback by default. Do not enable remote access by default.
- Keep secrets server-side and redact them in the UI, logs, and error responses.
- Treat repository content and service configuration as untrusted input.
