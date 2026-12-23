# Changelog

All notable changes to this project are documented here.
Format based on Keep a Changelog, and this project uses Semantic Versioning.

## [Unreleased]

### Added

- Continuous update rules in `agents.md`, including per-session checks, cadence, automation expectations, and the confirmation rule for git mutations.
- GitHub Actions CI for the backend suite, frontend suite, and repository policy checks.
- First-party 300-line limit enforcement through `scripts/check_first_party_lines.py`; vendored `trading-brain/skills/` remains exempt.
- Tracked-file credential scan through `scripts/check_no_secrets.py`.
- `make` targets for setup, test, policy checks, and running the app.
- Tooling cleanup: removed the unused pytest configuration and nonexistent `backend/src` pythonpath; runtime dependencies remain sourced from `backend/requirements.txt`.
- Dependabot configuration for pip and GitHub Actions.
- MIT license, changelog, contributing guide, and issue/pull request templates.

## [0.1.0] - 2026-12-23

### Added

- Initial local Flask command center with indexed API routes for overview, repositories, GitHub, Cloudflare Workers, Squid, and the paper-only trading terminal.
- Frontend pages for overview, repositories, Workers, Squid, and the trading console.
- Repo-local trading brain skills and session notes.