# Contributing

## Setup

From the project root:

```sh
make setup
```

This creates `.venv` and installs `backend/requirements.txt`.

## Test and policy checks

```sh
make test
make check
```

`make test` runs the backend unittest suite, the frontend unittest suite, and the Node API-client tests. `make check` enforces the first-party 300-line limit and scans tracked files for obvious credential patterns.

The canonical test runner is standard-library `unittest`. `pyproject.toml` holds project metadata and Ruff tool configuration only; it is not a package build.

## Change rules

- Keep one logical change per commit with an imperative message.
- Build frontend behavior before its backend counterpart, including loading, empty, disconnected, error, and confirmation states.
- Keep the route registry, frontend hooks, tests, and README index tables in sync whenever routes or hooks change.
- Keep first-party files at or below 300 lines; vendored files under `trading-brain/skills/` are third-party assets and exempt.
- Do not commit credentials, machine-specific files, generated/vendor code, databases, logs, or local data.
- Update `CHANGELOG.md` and the version in `pyproject.toml` for user-visible changes.
- Open a pull request; do not commit directly to `main`.

## Security

Credentials stay outside the repository and are read only server-side. The trading console is paper-only by default; live execution stays disabled. Squid changes and Cloudflare authorization require explicit confirmation. See `docs/security.md` and `agents.md`.