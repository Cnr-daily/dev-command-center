# Staged roadmap

## Phase 0 — foundation (complete)

- Establish project structure, contributor rules, security boundaries, and the 300-line file limit.
- Add the `Second Brain/` session-note convention.

## Phase 1 — frontend (built; review ongoing)

- Build overview, repository, Cloudflare Workers, Squid, and non-live trading-terminal pages.
- Keep disconnected data states explicit and controls disabled until safe backend behavior exists.
- Refine responsive behavior and first-run guidance before user review.

## Phase 2 — local host and API routing (complete)

- Serve the frontend from Flask on loopback, with automatic fallback to another free port when 5000 is busy.
- Route indexed packets through a direct dictionary lookup with source/destination validation.
- Squid status/log inspection and Cloudflare read-only OAuth inventory are implemented; public GitHub metadata lookup and repositories/trading previews are available.

## Phase 3 — reviewed integrations (partial)

- After frontend review, define and test each feature contract.
- Add local repository discovery and bounded structure analysis.
- Cloudflare read-only Worker inventory is available through OAuth; analytics remain future work.
- Public GitHub repository metadata lookup is available on the Repositories page; code execution and pulls remain disabled.
- Squid inspection, preview, confirmation-gated service actions, and filter writes are implemented. Filter writes require the installed root-owned helper; log access depends on local file permissions.
- A three-zone quant research console is available: pasted-data analysis, cointegrated pair discovery, deterministic stress tests, a disabled paper ticket, and a background Hermes R&D chat using solar-mini-4-5/ultra reasoning with repo-local `trading-brain/` skills. Live data, broker connections, and order execution remain disabled.
- A standalone model console at `model-dashboard.html` exposes solar-mini-4-5/ultra through routes 6001-6003, with a background worker, isolated transcripts, a Python trigger, and model-text-only boundaries.

## Phase 4 — integration and hardening (deferred)

- Connect reviewed frontend views to real services.
- Validate path constraints, credential redaction, errors, and loopback binding.
- Run the full test suite and manual safety checks.
