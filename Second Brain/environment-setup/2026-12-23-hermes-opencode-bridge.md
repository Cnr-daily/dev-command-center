# Hermes ↔ OpenCode agent bridge

Date: 2026-12-23

## Changed

- Added/updated OpenCode global MCP server `hermes-advisor` → `~/.hermes/opencode_bridge/hermes_bridge.py`
  (tool `hermes_query`). Full tool access: terminal, file, code execution, web/browser/vision,
  skills, todo, memory, session search, connections.
- Updated Hermes MCP server `opencode-advisor` → `~/.hermes/opencode_bridge/opencode_bridge.py`
  with two tools: `run_opencode` (agentic, runs `opencode run --format json` with full
  tool access, creates/continues a session, returns final text + actions + session ID)
  and `ask_opencode` (one-shot via `opencode api experimental.generate.text`). The bridge
  sets stdin=DEVNULL for subprocesses and defaults `run_opencode` to OpenCode's default
  model.
- Switched Hermes default model from `anthropic/claude-opus-4.6` (Nous Portal credits
  exhausted) to `upstage/solar-mini-4-5:free` so Hermes can run.
- Added `~/.hermes/opencode_bridge/README.md` with configuration, security notes and limits.

## Verified

- `hermes-advisor` connects in OpenCode with 1 tool (`mcp connected ... tools=1` in the
  OpenCode service log). Direct bridge tests with the full toolset: `echo FULL TOOLS OK`
  returned the output, created and read `/tmp/hermes_full_tools_test.txt`, Python printed
  `42`, and `ask_opencode`/`trading.sites` were absent (no recursion into OpenCode).
- `opencode-advisor` probes in Hermes with 2 tools. `run_opencode` was tested directly and
  through Hermes: Hermes called `mcp__opencode_advisor__run_opencode`, OpenCode's agent
  loop created `/tmp/opencode_hermes_test3.txt`, and Hermes verified the contents
  ("hermes3"). A direct multi-turn test continued the same OpenCode session and appended
  "third line". An earlier stale `opencode_bridge.py` process hid the new tool; killing it
  and starting a new Hermes session restored the 2-tool catalog.
- Hermes default model responds correctly (`hermes chat -q "Reply OK"`).

## Blockers / next steps

- `ask_opencode` still uses the rate-limited `experimental.generate.text` endpoint and can
  return HTTP 429 (~60-minute retries). `run_opencode` uses `opencode run` and is not
  affected by that endpoint's limit. Add a paid model/provider or OpenCode Go if either
  hits a limit. The OpenCode → Hermes direction is independent of OpenCode's model quota,
  but OpenCode must be able to run a session to call the tool.
- The Hermes gateway was not restarted: `hermes gateway restart` was blocked because the
  command runs inside the gateway. Run it from a normal terminal when the new default model
  needs to be loaded there.
- Full tools are now enabled in the OpenCode MCP server env. README documents the
  tradeoff and how to revert to read-only.
- Use `run_opencode` for agentic OpenCode work and `ask_opencode` for quick questions.
  Existing Hermes sessions may need a new session to see the refreshed 2-tool catalog.