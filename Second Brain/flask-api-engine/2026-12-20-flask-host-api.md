# Session note — Flask host and indexed API

- Added a loopback Flask host for all five frontend pages at `http://127.0.0.1:5000/`.
- Added a direct-index route registry plus a separate source/destination guard; packets are bounded and malformed/mismatched routes are rejected.
- Connected each page to a same-origin status hook. Feature handlers remain preview-only; no Git, Cloudflare, Squid, or trading operations run.
- Refined the overview with a safety-first setup sequence and clarified local API readiness versus disconnected integrations.
- Updated the root README with the request summary, run steps, route packet, and index map.
- Verification: 10 backend tests, 8 frontend tests, and 4 Node API-client tests pass; all five pages work on desktop/mobile without horizontal overflow.
- Next: user review before implementing any real integration.
