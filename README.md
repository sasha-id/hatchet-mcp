# hatchet-mcp

[![CI](https://github.com/sasha-id/hatchet-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/sasha-id/hatchet-mcp/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/hatchet-mcp.svg)](https://pypi.org/project/hatchet-mcp/)
[![Python](https://img.shields.io/pypi/pyversions/hatchet-mcp.svg)](https://pypi.org/project/hatchet-mcp/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A curated [Model Context Protocol](https://modelcontextprotocol.io/) server that exposes [Hatchet](https://hatchet.run/) workflow operations to Claude Code (and other MCP clients) over stdio.

## Why curated?

Hatchet's REST API has ~140 operations. An auto-generated MCP server would expose all of them and bury the useful ones in noise. A previous attempt at that approach was [rejected upstream](https://github.com/hatchet-dev/hatchet/issues/3576) for being "too LLM-coded for comfort." A [hand-written alternative](https://github.com/hatchet-dev/hatchet/pull/3255) covers eight tools but couples to Hatchet's docs deployment and omits triggering.

`hatchet-mcp` takes the middle path: it loads Hatchet's OpenAPI spec at runtime and exposes a small, hand-curated allowlist of operations as MCP tools. The transformation is mechanical (it tolerates most spec changes), but the surface is hand-controlled (small, well-described, defensible). Smaller surface → better LLM tool selection → fewer surprises.

## Install

```bash
pip install hatchet-mcp
```

For development:

```bash
git clone https://github.com/sasha-id/hatchet-mcp.git
cd hatchet-mcp
pip install -e ".[dev]"
./scripts/fetch-spec.sh main   # one-time, fetches the Hatchet OpenAPI spec
pytest                         # runs the unit suite
```

## Configure

| Env var | Required | Default | Purpose |
|---|---|---|---|
| `HATCHET_API_TOKEN` | yes | — | Hatchet bearer token (Settings → API Tokens in the dashboard) |
| `HATCHET_API_URL` | no | `https://app.hatchet.run` | API base URL; override for self-hosted Hatchet |
| `HATCHET_TENANT_ID` | no | (read from JWT `sub`) | Fallback if your token doesn't encode the tenant in `sub` |
| `HATCHET_MCP_ALLOW_WRITES` | no | `false` | Set `true` to expose `trigger_workflow`, `cancel_run`, `replay_run` |
| `HATCHET_LOG_LEVEL` | no | `INFO` | Logging level; all output goes to stderr |

## Register with Claude Code

```bash
claude mcp add hatchet stdio -- python -m hatchet_mcp
claude mcp list   # should show "hatchet" healthy
```

## Tools

Read tools (always available):

- `list_workflows` — list workflows registered for the tenant
- `list_runs` — list recent workflow runs (requires `since` arg)
- `get_run` — get full details of a workflow run by ID
- `get_task_logs` — application log output for a single task
- `get_task_events` — lifecycle events for a single task
- `list_workers` — list workers connected to the tenant

Write tools (only when `HATCHET_MCP_ALLOW_WRITES=true`):

- `trigger_workflow` — trigger a new run
- `cancel_run` — cancel running or queued tasks
- `replay_run` — replay previously failed or cancelled tasks

## Try it

In a Claude Code session:

- "What Hatchet workflows are available?" → `list_workflows`
- "Show me the workflow runs from the last 6 hours." → `list_runs`
- (writes enabled) "Trigger TestWorkflow with input `{name: 'world'}`." → `trigger_workflow`

## Adding a tool

Tools are declared in `hatchet_mcp/mcp-tools.yaml`:

```yaml
- operationId: "some-hatchet-op-id"     # quote if it contains colons
  mcp_name: my_tool
  description: |
    What the tool does, written for an LLM picking it from a list.
  derived_params:
    tenant: ${AUTH_TENANT_ID}           # path params injected from auth context
  defaults:
    limit: 50                           # JSON Schema defaults
  response_list_at: rows                # for paginated list responses
  response_fields:                      # project these fields out of each row
    - metadata.id
    - name
```

Restart the server — no Python changes needed. See [the spec][spec] for the full curation entry schema.

## Updating the bundled OpenAPI spec

```bash
./scripts/fetch-spec.sh <git-sha-or-tag>
# Review the diff, then commit:
git add hatchet_mcp/hatchet-openapi.yaml
git commit -m "chore: bump Hatchet OpenAPI spec to <sha>"
```

`test_spec_drift.py` catches any operationId renames before they hit users.

## Limitations (v1)

- stdio transport only (no hosted HTTP server)
- Single tenant per process
- No bulk operations
- No workflow source editing (use Read/Edit tools instead)
- No pagination cursors — list endpoints default to small `limit`s
- Hatchet's own docs MCP at `docs.hatchet.run/api/mcp` covers documentation search; this server does not duplicate it

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).

[spec]: docs/superpowers/specs/2026-05-27-hatchet-mcp-design.md
