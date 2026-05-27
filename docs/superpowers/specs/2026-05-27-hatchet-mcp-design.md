# hatchet-mcp Design

**Status:** Approved · **Date:** 2026-05-27 · **Author:** Alexander Yusupov

A small Python package that loads Hatchet's OpenAPI 3.1 spec, filters operations against a hand-curated allowlist, and exposes them as MCP tools over stdio for Claude Code.

## Background

A previous external contribution to Hatchet (issue #3576) proposed an auto-generated MCP server with 139 tools. Maintainers rejected it as "a bit too LLM-coded for comfort." A separate stalled PR (#3255) hand-codes eight tools in TypeScript inside Hatchet's docs site, but couples tightly to the docs deployment and omits `trigger_workflow`.

`hatchet-mcp` takes the middle path: **spec-driven generation, hand-curated surface.** The transformation from OpenAPI op → MCP tool is mechanical (transparent to most spec changes), but the set of exposed tools is hand-controlled (small, well-described, defensible). Smaller surface → better LLM tool selection → fewer surprises.

The project ships as an OSS package on PyPI under MIT, with public contributions accepted.

## Non-goals (v1)

- **Auto-generate tools from the spec.** Every exposed tool must appear in `mcp-tools.yaml` explicitly.
- **More than ~15 tools.** Resist completeness.
- **Bulk operations.** Single-run cancel/replay only. Bulk is a footgun for LLMs.
- **Wrap workflow source editing.** Files are edited via Read/Edit tools, not MCP.
- **Re-implement docs search.** Hatchet ships its own docs MCP at `docs.hatchet.run/api/mcp`.
- **Hosted HTTP server.** stdio only for v1.
- **Caching, rate limiting, session management.** Out of scope.
- **Per-request JWT refresh.** Token + tenant resolved once at startup.
- **Multi-tenant per process.** One tenant per server invocation.
- **Pagination cursors.** v1 relies on `limit` defaults to bound responses; the LLM cannot iterate page cursors. If users need it later, expose a `cursor` arg in the curation.

## Key design decisions

1. **Dynamic, not generated.** The server loads `hatchet-openapi.yaml` and `mcp-tools.yaml` at startup and registers tools in memory. No codegen, no committed generated files. Restart picks up spec changes.

2. **Bearer auth, tenant from JWT.** User sets `HATCHET_API_TOKEN`. The server extracts the tenant ID from the JWT `sub` claim (Hatchet convention). Fallback to `HATCHET_TENANT_ID` env if decode fails. **No signature verification locally** — the Hatchet API does that.

3. **Path tenant param is derived, not exposed.** Paths like `/api/v1/stable/tenants/{tenant}/workflow-runs` have `{tenant}` injected by the handler. The LLM never sees it.

4. **Tight defaults, opt-in expansion.** Tools that return collections default to `limit=20` and `since_hours=24` unless the LLM overrides. Prevents context blowup from "list all runs."

5. **Writes opt-in via env var.** `trigger_workflow`, `cancel_run`, `replay_run` only register when `HATCHET_MCP_ALLOW_WRITES=true`. Default off.

6. **Always return a dict, never raise.** API failures are wrapped into a structured error envelope so the LLM can reason about them.

7. **stderr-only logging.** stdio MCP uses stdout for the protocol. Anything else on stdout breaks the connection silently.

## Architecture

```
                                     ┌──────────────────────┐
                                     │ hatchet-openapi.yaml │  (committed)
                                     │ mcp-tools.yaml       │  (committed)
                                     └──────────┬───────────┘
                                                │ loaded at startup, validated
                                                ▼
┌──────────────────┐    stdio      ┌────────────────────────────┐    HTTPS    ┌─────────────┐
│   Claude Code    │◄─────────────►│       hatchet_mcp           │────────────►│ Hatchet API │
│   (MCP client)   │ JSON-RPC over │  server.py · handler.py     │  Bearer +   │             │
└──────────────────┘ stdin/stdout  │  schema.py · auth.py · spec │  tenant     └─────────────┘
                                   └────────────────────────────┘
                                                │ stderr
                                                ▼
                                          (logs only)
```

## Package layout

```
hatchet-mcp/
├── pyproject.toml                      # MIT, py>=3.11, fastmcp/httpx/pyyaml/pyjwt + dev deps
├── README.md                           # install · register · smoke test
├── LICENSE                             # MIT
├── CONTRIBUTING.md                     # tests, ruff, add a test for any new behavior
├── .env.example                        # token, URL=app.hatchet.run, writes=false, log level
├── .github/workflows/
│   ├── ci.yml                          # ruff + pytest --cov --cov-fail-under=90
│   └── integration.yml                 # nightly + workflow_dispatch, gated on secret
├── scripts/fetch-spec.sh               # redocly bundle; writes into hatchet_mcp/
├── hatchet_mcp/
│   ├── __init__.py
│   ├── __main__.py                     # `python -m hatchet_mcp` → server.main()
│   ├── server.py                       # build_server(...) [testable] + main() [env + run]
│   ├── handler.py                      # call_operation(op_meta, tool_cfg, args, http_client, auth_ctx) → dict
│   ├── schema.py                       # build_input_schema(op, cfg) → JSON Schema [pure]
│   ├── auth.py                         # get_tenant_id, auth_headers [pure]
│   ├── spec.py                         # load_spec, index_operations [pure]
│   ├── errors.py                       # wrap_api_error(...) → {error, status, detail}
│   ├── mcp-tools.yaml                  # curation file (the only artifact a maintainer edits)
│   └── hatchet-openapi.yaml            # bundled spec; top comment records source SHA
└── tests/
    ├── conftest.py                     # synthetic spec + curation fixtures
    ├── test_auth.py
    ├── test_schema.py                  # snapshot per OpenAPI shape
    ├── test_handler.py                 # mocked httpx via respx
    ├── test_server.py                  # build_server: registration, gating, drift
    ├── test_errors.py
    ├── test_spec_drift.py              # committed spec ↔ curation cross-check (real files)
    └── integration/
        └── test_real_hatchet.py        # opt-in via HATCHET_INTEGRATION_TEST=1
```

## Module responsibilities

Each module is ~30–60 lines.

| Module | Public surface | Depends on |
|---|---|---|
| `auth.py` | `get_tenant_id(token, env_fallback) -> str` (uses `jwt.decode(token, options={"verify_signature": False})`) · `auth_headers(token) -> dict` | `pyjwt` |
| `spec.py` | `load_spec(path) -> dict` · `index_operations(spec) -> dict[op_id, (method, path, op_obj)]` | `pyyaml` |
| `schema.py` | `build_input_schema(op, tool_cfg) -> dict` — merges path/query/body params into one flat JSON Schema, drops `derived_params`, applies `defaults`, preserves descriptions | stdlib |
| `handler.py` | `async call_operation(op_meta, tool_cfg, args, http_client, auth_ctx) -> dict` — substitutes path, builds query/body, calls API, filters response, wraps errors | `httpx`, `errors` |
| `errors.py` | `wrap_api_error(exc_or_response) -> dict` | stdlib |
| `server.py` | `build_server(operations, curation, auth_ctx, http_client, allow_writes) -> FastMCP` · `main() -> None` | `fastmcp` + all the above |

**`auth_ctx`** is a plain dict: `{"token": str, "tenant_id": str}`. It's built once in `main()` and passed by reference into every handler closure — handlers never re-decode the JWT.

**`operations`** is the indexed map produced by `spec.index_operations(...)`: `{operationId: (method, path, op_obj)}`. `build_server` consumes this map (not the raw spec) so tests can pass synthetic operations without going through YAML parsing.

The split between `build_server(...)` (pure, testable) and `main()` (env loader + run) is deliberate. `main()` reads the world; `build_server(...)` is a pure function from config → MCP instance. Tests construct `build_server(...)` with synthetic operations + curation and assert on registered tools without touching the network or filesystem. **Drift validation lives inside `build_server`**, so the same code path runs in tests and in production startup.

## Startup sequence

```
1. Read env:
     HATCHET_API_TOKEN          (required; abort with actionable message if unset)
     HATCHET_API_URL            (default: https://app.hatchet.run)
     HATCHET_TENANT_ID          (optional; fallback if JWT decode fails)
     HATCHET_MCP_ALLOW_WRITES   (default: false)
     HATCHET_LOG_LEVEL          (default: INFO)

2. Configure logging → sys.stderr at the chosen level
   logging.basicConfig(stream=sys.stderr, level=..., force=True)
   # force=True overrides any handler configured by an imported module

3. tenant_id = auth.get_tenant_id(token, env_fallback)
     decode JWT (no signature verify) → sub claim
     if missing/malformed → use HATCHET_TENANT_ID env
     if still missing → raise with actionable message
   auth_ctx = {"token": token, "tenant_id": tenant_id}

4. pkg_root = Path(hatchet_mcp.__file__).parent
   spec_dict = spec.load_spec(pkg_root / "hatchet-openapi.yaml")
   operations = spec.index_operations(spec_dict)
   # → {op_id: (method, path, op_obj)}

5. curation = yaml.safe_load(pkg_root / "mcp-tools.yaml")["tools"]
   # Both yaml files live inside the hatchet_mcp/ package so they ship in the wheel.

6. http_client = httpx.AsyncClient(base_url=API_URL, timeout=30.0)

7. mcp = build_server(
     operations=operations,
     curation=curation,
     auth_ctx=auth_ctx,
     http_client=http_client,
     allow_writes=allow_writes,
   )
   # build_server performs drift validation internally:
   # - assert every entry["operationId"] is in operations
   # - assert every derived_params value is a recognized sentinel (only ${AUTH_TENANT_ID} in v1)
   # - assert each op's requestBody (if any) uses application/json — skip-or-fail by config
   # On any failure → raise RuntimeError listing the offending entries, e.g.:
   #     "mcp-tools.yaml references operationIds not found in spec: ['v1FooBar']. "
   #     "Re-run scripts/fetch-spec.sh and adjust curation if Hatchet renamed them."

8. Log: "hatchet-mcp ready · tenant=… · tools=N · writes=on|off"

9. asyncio.run(_serve(mcp, http_client))
   # where _serve is:
   #   async def _serve(mcp, http_client):
   #       try:
   #           await mcp.run_async()           # async API; blocks until client disconnect
   #       finally:
   #           await http_client.aclose()      # release connection pool cleanly
```

`main()` is sync (the `console_scripts` entry point requires it); it builds the server, then delegates to an async `_serve(...)` via `asyncio.run`. If the installed FastMCP version only exposes a sync `run()`, wrap the entire `_serve` body around `await asyncio.to_thread(mcp.run)` instead — the `try/finally` shape stays identical. Either way, the HTTP client closes on Ctrl-C, client disconnect, or any unhandled exception.

## Per-request flow

```
LLM args dict
     │
     ▼
1. Resolve path: start with op.path template
     for each {param} in template:
       if param in derived_params:
         value = _resolve_sentinel(derived_params[param], auth_ctx)
         # private helper in handler.py
         # currently only ${AUTH_TENANT_ID} is supported; unknown sentinel raises
       else:
         value = args.pop(param)
     substitute

2. Build query dict: remaining args matching op params with in: query

3. Build body: remaining args if op has requestBody
   (inlined flat at top level; matched against the body schema's properties)
   v1 only handles application/json bodies; other content types (multipart,
   form-encoded) are skipped from curation, not handled inline.

4. Headers: auth.auth_headers(auth_ctx["token"])
   → {"Authorization": "Bearer <token>"}

5. response = await http_client.request(
     method,
     path,
     params=query_dict,
     json=body_dict,    # None if no body
     headers=headers,
   )

6. Branch:
     200..<300  → try: data = response.json()
                  except ValueError: return errors.wrap_api_error(response)
                    # non-JSON response (binary, text/plain, empty) wraps as a parse error

                  if tool_cfg has response_fields:
                    return project_fields(data, response_fields)
                    # dotted paths; missing → null
                  else:
                    return data           # full pass-through
     4xx/5xx   → return errors.wrap_api_error(response)
     timeout   → return errors.wrap_api_error(exc)
     other exc → return errors.wrap_api_error(exc)

7. Return dict (always; never raises to FastMCP)
```

When a tool's curation entry omits `response_fields`, the full response body is returned as-is. Use field projection deliberately on large list responses; omit it on detail responses (`get_run`) where the LLM benefits from the full structure.

## Error envelope

Returned to the LLM as a normal tool result, so the model can reason about the failure rather than seeing a generic "tool error."

```python
{
  "error":  "Hatchet API returned 404",   # human-readable summary
  "status": 404,                           # HTTP status, OR 0 as a sentinel for non-HTTP failures
  "detail": "workflow run not found"       # API body if present, else exception class name
}
```

- **4xx** → real status + detail; LLM can decide to retry or change params
- **5xx** → real status + generic message; LLM should typically not retry
- **Timeout / network / unexpected exception** → `status: 0` (sentinel; never a valid HTTP code), `error: "Network error"` or similar, `detail: <exception class name>`

The `status: 0` sentinel lets the LLM distinguish "Hatchet rejected my request" (real status code) from "we never got an answer" (status 0) without parsing the error string.

## Curation file

`mcp-tools.yaml` is the single user-maintained artifact. It controls which OpenAPI operations are exposed, what the LLM sees them as, descriptions, response field projection, and which params are derived from auth vs asked from the LLM.

### Curation entry schema

Each entry under `tools:` accepts these fields:

| Field | Type | Required | Purpose |
|---|---|---|---|
| `operationId` | str | yes | Must match an `operationId` in the bundled OpenAPI spec; drift validated at startup |
| `mcp_name` | str | yes | The name the LLM sees (snake_case by convention) |
| `description` | str | yes | The description the LLM sees when selecting tools; multi-line YAML block strings preferred |
| `requires_write` | bool | no (default `false`) | If `true`, only registered when `HATCHET_MCP_ALLOW_WRITES=true` |
| `derived_params` | map | no | `{param_name: sentinel}` — handler injects these instead of asking the LLM. Currently only `${AUTH_TENANT_ID}` is supported as a sentinel; unknown sentinels raise at startup |
| `defaults` | map | no | `{param_name: value}` — applied as JSON Schema `default` for any param the LLM doesn't override |
| `response_fields` | list[str] | no | Dotted paths to project from the response (`metadata.id`, `name`); missing paths return `null`. If omitted, the full response is passed through |

### Starter set for v1

```yaml
tools:
  - operationId: workflowList
    mcp_name: list_workflows
    description: |
      List all workflows registered for the current tenant. Use this when
      the user asks what workflows are available, or to discover the name
      to use for triggering.
    response_fields: [metadata.id, name, description]

  - operationId: v1WorkflowRunList
    mcp_name: list_runs
    description: |
      List recent workflow runs. Use this to answer questions about recent
      activity, failures, or to find a run ID for further inspection.
      Defaults to the last 24 hours, max 20 results — adjust if user asks
      for more.
    derived_params:
      tenant: ${AUTH_TENANT_ID}
    defaults:
      since_hours: 24
      limit: 20
    response_fields: [metadata.id, status, displayName, startedAt, finishedAt, workflowVersionId]

  - operationId: v1WorkflowRunGet
    mcp_name: get_run
    description: |
      Get full details of a specific workflow run by ID, including all
      tasks, their statuses, inputs, and outputs.
    derived_params:
      tenant: ${AUTH_TENANT_ID}

  - operationId: logLineList
    mcp_name: get_run_logs
    description: |
      Get application-level log output (print statements, logger calls)
      for a workflow run. Use this to diagnose why a task failed.
    derived_params:
      tenant: ${AUTH_TENANT_ID}

  - operationId: v1TaskEventList
    mcp_name: get_run_events
    description: |
      Get the lifecycle event log for a workflow run (queued, started,
      finished, failed events with timestamps). Use this to understand
      the sequence of what happened.
    derived_params:
      tenant: ${AUTH_TENANT_ID}

  - operationId: workerList
    mcp_name: list_workers
    description: |
      List all workers connected to the current tenant. Use this to check
      if any workers are unhealthy or missing.
    derived_params:
      tenant: ${AUTH_TENANT_ID}
    response_fields: [metadata.id, name, status, lastHeartbeatAt]

  # === WRITES (only registered when HATCHET_MCP_ALLOW_WRITES=true) ===

  - operationId: v1WorkflowRunTrigger
    mcp_name: trigger_workflow
    description: |
      Trigger a new run of a registered workflow with the given input.
      Returns the new run ID. Does not wait for completion — use get_run
      to poll for results.
    requires_write: true
    derived_params:
      tenant: ${AUTH_TENANT_ID}

  - operationId: v1TaskCancel
    mcp_name: cancel_run
    description: |
      Cancel a specific running or queued workflow run by ID.
    requires_write: true
    derived_params:
      tenant: ${AUTH_TENANT_ID}

  - operationId: v1TaskReplay
    mcp_name: replay_run
    description: |
      Replay a previously failed or cancelled run with the same input.
      Returns a new run ID.
    requires_write: true
    derived_params:
      tenant: ${AUTH_TENANT_ID}
```

The implementation must verify these `operationId`s against the actual bundled spec at startup. Hatchet's spec uses camelCase op IDs; if any have been renamed, the YAML adjusts, not the code.

## Test strategy

Coverage target: **90% line coverage** enforced by `pytest --cov-fail-under=90` in CI.

| File | What it covers | Fixtures |
|---|---|---|
| `test_auth.py` | JWT happy path · missing `sub` · malformed token · env fallback · both missing → raises | none |
| `test_schema.py` | snapshot per shape: GET no-params, GET query, POST flat body, POST nested body (2-level), path-param-with-derived, defaults applied, descriptions preserved | `synthetic_spec` |
| `test_handler.py` | path substitution · derived takes precedence over args · query/body building · response filtering (dotted, missing) · 200/404/500/timeout/network-error each wrapped correctly | `mock_http` (respx), `auth_ctx` |
| `test_server.py` | `build_server` registers N tools · writes excluded when off · writes included when on · drift raises listing missing op IDs · custom curation overrides · **stdout discipline** (capture stdout during build + a fake tool call, assert zero bytes) | `synthetic_spec`, `synthetic_curation` |
| `test_errors.py` | each branch of `wrap_api_error` | none |
| `test_spec_drift.py` | loads the real committed `hatchet_mcp/hatchet-openapi.yaml` + `hatchet_mcp/mcp-tools.yaml` (paths resolved via `pathlib.Path(hatchet_mcp.__file__).parent`), asserts every op exists, every sentinel is known, every body is JSON | none (real files) |
| `integration/test_real_hatchet.py` | smoke against real Hatchet, gated by `HATCHET_INTEGRATION_TEST=1` (module-level `pytestmark = pytest.mark.skipif(not os.getenv("HATCHET_INTEGRATION_TEST"), reason="opt-in")`) | real env |

Test dependencies: `pytest>=8`, `pytest-asyncio>=0.23`, `pytest-cov>=5`, `respx>=0.21`.

## CI + packaging

**`pyproject.toml`:**

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "hatchet-mcp"
version = "0.1.0"
description = "Curated Hatchet MCP server for Claude Code"
readme = "README.md"
requires-python = ">=3.11"
license = "MIT"
dependencies = ["fastmcp>=0.2", "httpx>=0.27", "pyyaml>=6.0", "pyjwt>=2.8"]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-asyncio>=0.23", "pytest-cov>=5", "respx>=0.21", "ruff>=0.5"]

[project.scripts]
hatchet-mcp = "hatchet_mcp.__main__:main"

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

**`.github/workflows/ci.yml`:**

```yaml
name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix: { python: ["3.11", "3.12", "3.13"] }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: ${{ matrix.python }} }
      - run: pip install -e ".[dev]"
      - run: ruff check .
      - run: pytest --cov=hatchet_mcp --cov-fail-under=90 --cov-report=term-missing
```

**`.github/workflows/integration.yml`:**

```yaml
name: Integration
on:
  schedule: [{ cron: "0 6 * * *" }]
  workflow_dispatch:
jobs:
  integration:
    runs-on: ubuntu-latest
    if: ${{ secrets.HATCHET_TEST_TOKEN != '' }}
    env:
      HATCHET_API_TOKEN: ${{ secrets.HATCHET_TEST_TOKEN }}
      HATCHET_INTEGRATION_TEST: "1"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -e ".[dev]"
      - run: pytest tests/integration/ -v
```

The `if: secrets.HATCHET_TEST_TOKEN != ''` guard makes the integration workflow silently skip on forks (which don't have the secret), avoiding noisy red Xs on fork PRs.

## README outline

Three screens, no fluff:

1. One-line description + badge row: CI status (GitHub Actions), PyPI version (`img.shields.io/pypi/v/hatchet-mcp`), supported Python versions (`pypi/pyversions/hatchet-mcp`), license (MIT)
2. **Why curated** — two paragraphs framing the spec-driven + curated approach; link to Hatchet issue #3576 and PR #3255 as context
3. **Install** — `pip install hatchet-mcp` (and `pip install -e ".[dev]"` for contributors)
4. **Configure** — env var table (token, URL, tenant fallback, writes, log level)
5. **Register with Claude Code** — exact `claude mcp add` command, `claude mcp list` smoke test
6. **Try it** — three example prompts that exercise list / get / trigger
7. **Adding a tool** — edit `mcp-tools.yaml`, restart, done
8. **Updating the spec** — `./scripts/fetch-spec.sh <sha>`, review diff, commit
9. **Limitations** — explicit v1 scope: no bulk, no HTTP transport, no source editing, single-tenant per process
10. **Contributing** — link to CONTRIBUTING.md
11. **License** — MIT

## Acceptance criteria

Done when **all** of:

1. `python -m hatchet_mcp` starts and writes nothing to stdout with `HATCHET_API_TOKEN` set
2. `claude mcp add hatchet stdio -- python -m hatchet_mcp` succeeds
3. `claude mcp list` shows hatchet healthy
4. "list my Hatchet workflows" in a Claude Code session → `list_workflows` tool call → real data
5. With `HATCHET_MCP_ALLOW_WRITES=true`: "trigger TestWorkflow with input {…}" creates an actual run
6. With `HATCHET_MCP_ALLOW_WRITES` unset: `trigger_workflow`, `cancel_run`, `replay_run` are absent from `tools/list`
7. Adding an entry to `mcp-tools.yaml` + restart → new tool appears, zero Python changes
8. A misspelled `operationId` causes startup to fail with an error listing the missing IDs
9. **CI passes:** `ruff` clean + `pytest --cov-fail-under=90` green on every PR
10. **stdout discipline:** a unit test asserts that `build_server(...)` + a fake tool call produce zero bytes on stdout
11. **Drift test:** committed `mcp-tools.yaml` ↔ committed `hatchet-openapi.yaml` cross-check passes in CI

## Manual verification

After implementation, in a real Claude Code session:

1. Start Hatchet (self-hosted local or Cloud test tenant)
2. Define a trivial test workflow that takes `{name: string}` and returns `{greeting: string}`; start a worker
3. Register `hatchet-mcp` with Claude Code
4. "What Hatchet workflows are available?" → verify `list_workflows` is called, returns the test workflow
5. "List the most recent 5 workflow runs." → verify `list_runs` is called with `limit=5`
6. With writes on: "Trigger the test workflow with name='world' and wait for it to complete." → verify `trigger_workflow` + polling `get_run`
7. Force a failure in the test workflow code. Trigger it. Ask: "Why did run X fail?" → verify Claude calls `get_run_logs` and `get_run_events`
8. "Replay the failed run." → verify `replay_run` is called

## Known pitfalls (documented for the implementation plan)

- **Bundled spec may have circular references.** If `yaml.safe_load` fails or schema generation hangs, track visited refs.
- **FastMCP API may differ from the sketch.** Check the installed version's actual registration API (`add_tool` vs decorators) before wiring up `server.py`.
- **operationIds are camelCase in the spec, snake_case in some generated SDKs.** Use the IDs as they appear in the spec, not in generated client code.
- **Some endpoints take nested request bodies.** For v1, skip any op with a body more than 2 levels deep from the curation rather than try to handle it.
- **`response_fields` paths use dotted notation.** Missing keys return `null` for the field, never raise.

## References

- Handoff document: `/tmp/hatchet-mcp-handoff.md` (the source of this design)
- Hatchet issue #3576 — rejected auto-generated MCP proposal (the "too LLM-coded" precedent)
- Hatchet PR #3255 — stalled hand-coded MCP in docs site (the alternative we're improving on)
- Hatchet docs MCP: `https://docs.hatchet.run/api/mcp` (out of scope; their docs, not ours)
- FastMCP: `https://github.com/jlowin/fastmcp`
- MCP spec: `https://modelcontextprotocol.io/`
