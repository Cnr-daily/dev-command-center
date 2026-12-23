# Flask backend

The backend is separate from the static frontend and split by responsibility:

- `server.py` (repository root) — localhost entry point.
- `command_center/web_host/` — static page hosting.
- `command_center/api_engine/` — packet validation, direct-index routing, source/destination guard, and response envelopes.
- `command_center/modules/<focus>/` — one handler per product module.
- `tests/` — packet, route, host, and safety tests.

## Run

From the project root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python server.py
```

Open `http://127.0.0.1:5000/`. The server binds to loopback and runs with Flask debug/reload disabled.

## API

`POST /api/dispatch` accepts `{ "index": 2001, "source": "frontend", "destination": "repositories", "payload": {} }`. The integer index selects the route in O(1) using a dictionary. The engine then checks that source and destination match the registered route before dispatching. It never forwards arbitrary URLs or executes caller-supplied commands.

Initial route indexes and their destinations are documented in the root `README.md` and `docs/architecture.md`. Squid reads local service/config/log state; Cloudflare reads only with an OAuth access token and `CLOUDFLARE_ACCOUNT_ID`. Repositories and trading remain preview states.

## Tests

Run `../.venv/bin/python -m unittest discover -s backend/tests -v` from this directory, or from the project root use `.venv/bin/python -m unittest discover -s backend/tests -v`.
