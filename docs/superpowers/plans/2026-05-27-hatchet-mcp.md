# hatchet-mcp Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a curated, spec-driven MCP server for Hatchet that exposes ~10 hand-described tools over stdio to Claude Code.

**Architecture:** Python package; loads `hatchet-openapi.yaml` + `mcp-tools.yaml` at startup, registers each curated operation as a FastMCP tool, translates LLM args + auth context into HTTPS calls against the Hatchet API, returns structured error envelopes instead of raising.

**Tech Stack:** Python ≥3.11, FastMCP (stdio MCP server), httpx (HTTP client), PyJWT (JWT decode without signature verification), PyYAML, hatchling (build backend), pytest + pytest-asyncio + pytest-cov + respx (testing), ruff (lint).

**Spec:** `docs/superpowers/specs/2026-05-27-hatchet-mcp-design.md` — read first; this plan implements that spec end-to-end.

---

## File Structure

The plan creates these files in this order. Each module has one clear responsibility; tests live in `tests/` mirroring the package layout.

```
hatchet-mcp/
├── pyproject.toml                          # Task 1
├── .gitignore                              # Task 1
├── LICENSE                                 # Task 1
├── README.md                               # Task 15
├── CONTRIBUTING.md                         # Task 16
├── .env.example                            # Task 14
├── .github/workflows/
│   ├── ci.yml                              # Task 17
│   └── integration.yml                     # Task 18
├── scripts/fetch-spec.sh                   # Task 2
├── hatchet_mcp/
│   ├── __init__.py                         # Task 4 (empty)
│   ├── __main__.py                         # Task 10
│   ├── auth.py                             # Task 4
│   ├── errors.py                           # Task 5
│   ├── spec.py                             # Task 6
│   ├── schema.py                           # Task 7
│   ├── handler.py                          # Task 8
│   ├── server.py                           # Tasks 9 + 10
│   ├── hatchet-openapi.yaml                # Task 2 (committed; ships with the wheel)
│   └── mcp-tools.yaml                      # Task 3 (the curation file; ships with the wheel)
└── tests/
    ├── __init__.py                         # Task 4 (empty)
    ├── conftest.py                         # Task 4 (grows with each TDD task)
    ├── test_auth.py                        # Task 4
    ├── test_errors.py                      # Task 5
    ├── test_spec.py                        # Task 6
    ├── test_schema.py                      # Task 7
    ├── test_handler.py                     # Task 8
    ├── test_server.py                      # Tasks 9 + 11
    ├── test_spec_drift.py                  # Task 12
    └── integration/
        ├── __init__.py                     # Task 19
        └── test_real_hatchet.py            # Task 19
```

**Why yaml inside the package:** when installed via `pip install hatchet-mcp`, only files under `hatchet_mcp/` ship in the wheel (hatchling's default). Files at the repo root (`mcp-tools.yaml`, `hatchet-openapi.yaml`) would be left behind, and `main()` would fail to find them. Putting them inside the package directory packages them automatically. Maintainers still edit them in place at `hatchet_mcp/mcp-tools.yaml`.

**Conventions for every code task:**
- TDD order: write failing test → run to confirm failure → write minimal code → run to confirm pass → commit.
- Commit at the end of each task. Conventional commits: `feat:`, `test:`, `chore:`, `docs:`, `ci:`.
- All imports at top of file. Type hints required on public functions. No comments unless the WHY is non-obvious.
- `pytest-asyncio` is configured with `asyncio_mode = "auto"` in `pyproject.toml`, so async tests need no decorator.

---

## Task 1: Project scaffolding (pyproject + .gitignore + LICENSE)

No tests for this task — it's configuration.

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `LICENSE`

- [ ] **Step 1: Write `pyproject.toml`**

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
authors = [{name = "Alexander Yusupov"}]
keywords = ["mcp", "hatchet", "claude-code", "fastmcp"]
classifiers = [
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "License :: OSI Approved :: MIT License",
    "Operating System :: OS Independent",
]
dependencies = [
    "fastmcp>=2.0,<3.0",
    "httpx>=0.27",
    "pyyaml>=6.0",
    "pyjwt>=2.8",
]

[project.optional-dependencies]
dev = [
    "pytest>=8",
    "pytest-asyncio>=0.23",
    "pytest-cov>=5",
    "respx>=0.21",
    "ruff>=0.5",
]

[project.scripts]
hatchet-mcp = "hatchet_mcp.__main__:main"

[project.urls]
Homepage = "https://github.com/sasha-id/hatchet-mcp"
Issues = "https://github.com/sasha-id/hatchet-mcp/issues"

[tool.hatch.build.targets.wheel]
packages = ["hatchet_mcp"]
# hatchling includes every file under hatchet_mcp/ in the wheel, including
# hatchet-openapi.yaml and mcp-tools.yaml. main() resolves them via
# Path(__file__).parent at runtime.

[tool.hatch.build.targets.sdist]
include = ["hatchet_mcp", "scripts", "README.md", "LICENSE", "CONTRIBUTING.md"]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "W", "UP", "B", "SIM"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 2: Write `.gitignore`**

```gitignore
# Python
__pycache__/
*.py[cod]
*$py.class
*.egg-info/
build/
dist/
.eggs/
.venv/
venv/

# Testing
.pytest_cache/
.coverage
htmlcov/
.tox/

# Editor
.vscode/
.idea/
*.swp
.DS_Store

# Env
.env
!.env.example
```

- [ ] **Step 3: Write `LICENSE` (MIT)**

```
MIT License

Copyright (c) 2026 Alexander Yusupov

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

- [ ] **Step 4: Verify the install works**

Run: `pip install -e ".[dev]"`
Expected: installs all deps without error. (Won't run yet — no `hatchet_mcp/` package — that's fine, hatchling will warn but the dev deps will install.)

If hatchling errors because the package dir is missing, create an empty `hatchet_mcp/__init__.py` and retry. (Task 4 will replace it anyway.)

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml .gitignore LICENSE
git commit -m "chore: project scaffolding (pyproject, gitignore, LICENSE)"
```

---

## Task 2: Fetch and commit the Hatchet OpenAPI spec

The bundled spec is the source of truth for which `operationId`s exist. We fetch it once, commit it, and re-fetch later when Hatchet ships changes.

**Prerequisites:** Node.js on PATH (for `npx @redocly/cli`). On macOS: `brew install node`. On Linux: use your distro's package manager or [nvm](https://github.com/nvm-sh/nvm).

**Files:**
- Create: `scripts/fetch-spec.sh`
- Create: `hatchet_mcp/hatchet-openapi.yaml` (via script; the script ensures `hatchet_mcp/` exists)

- [ ] **Step 1: Write `scripts/fetch-spec.sh`**

```bash
#!/usr/bin/env bash
# Fetch a pinned snapshot of Hatchet's OpenAPI spec and bundle $refs.
# Usage:  ./scripts/fetch-spec.sh [HATCHET_SHA_OR_TAG]
# Default: main

set -euo pipefail

HATCHET_REF="${1:-main}"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "${REPO_ROOT}/hatchet_mcp"
TARGET="${REPO_ROOT}/hatchet_mcp/hatchet-openapi.yaml"
TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

echo "Cloning hatchet-dev/hatchet @ ${HATCHET_REF} into ${TMPDIR}..."
git clone --quiet --depth 1 --branch "${HATCHET_REF}" \
    https://github.com/hatchet-dev/hatchet.git "${TMPDIR}/hatchet" 2>/dev/null \
  || (git clone --quiet https://github.com/hatchet-dev/hatchet.git "${TMPDIR}/hatchet" \
      && git -C "${TMPDIR}/hatchet" checkout --quiet "${HATCHET_REF}")

RESOLVED_SHA="$(git -C "${TMPDIR}/hatchet" rev-parse HEAD)"

echo "Bundling OpenAPI spec via @redocly/cli..."
cd "${TMPDIR}/hatchet/api-contracts"
npx --yes @redocly/cli bundle ./openapi/openapi.yaml \
    --output "${TMPDIR}/hatchet-bundled.yaml" --ext yaml

{
  echo "# Hatchet OpenAPI spec, bundled and pinned."
  echo "# Source: hatchet-dev/hatchet @ ${RESOLVED_SHA}"
  echo "# Re-fetched via: ./scripts/fetch-spec.sh ${HATCHET_REF}"
  echo "# Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  cat "${TMPDIR}/hatchet-bundled.yaml"
} > "${TARGET}"

echo "Wrote ${TARGET}"
echo "Pinned SHA: ${RESOLVED_SHA}"
```

- [ ] **Step 2: Make it executable**

Run: `chmod +x scripts/fetch-spec.sh`

- [ ] **Step 3: Run it once to produce `hatchet_mcp/hatchet-openapi.yaml`**

Run: `./scripts/fetch-spec.sh main`
Expected: prints "Wrote ..." and "Pinned SHA: ...", produces `hatchet_mcp/hatchet-openapi.yaml` (likely several MB).

If `npx @redocly/cli` is missing, the script will install it on-demand. Requires Node.js available on PATH.

- [ ] **Step 4: Verify the starter set's `operationId`s exist in the fetched spec**

Run:
```bash
python -c "
import yaml
spec = yaml.safe_load(open('hatchet_mcp/hatchet-openapi.yaml'))
needed = {
  'workflowList', 'v1WorkflowRunList', 'v1WorkflowRunGet',
  'logLineList', 'v1TaskEventList', 'workerList',
  'v1WorkflowRunTrigger', 'v1TaskCancel', 'v1TaskReplay',
}
found = set()
for path, methods in spec.get('paths', {}).items():
    for method, op in methods.items():
        if isinstance(op, dict) and 'operationId' in op:
            found.add(op['operationId'])
missing = needed - found
print('missing:', sorted(missing))
print('found:', sorted(needed & found))
"
```
Expected: `missing: []` and `found: [...all 9 IDs...]`.

If any are missing, list them — Hatchet may have renamed; Task 3 (curation file) will substitute the actual IDs from the spec.

- [ ] **Step 5: Commit**

```bash
git add scripts/fetch-spec.sh hatchet_mcp/hatchet-openapi.yaml
git commit -m "chore: pin Hatchet OpenAPI spec via fetch-spec.sh"
```

---

## Task 3: Curation file (`hatchet_mcp/mcp-tools.yaml`)

**Files:**
- Create: `hatchet_mcp/mcp-tools.yaml`

- [ ] **Step 1: Write `hatchet_mcp/mcp-tools.yaml` with the v1 starter set**

```yaml
# Hand-curated allowlist of Hatchet OpenAPI operations exposed as MCP tools.
# Each entry must reference an operationId present in hatchet_mcp/hatchet-openapi.yaml
# (drift validated at startup and in test_spec_drift.py).
# Lives inside the hatchet_mcp/ package so it ships with the wheel.
#
# Hatchet's operationIds use kebab-case-with-colons (e.g. `workflow:list`).
# Quote them in YAML to keep the colon from being parsed as a key/value separator.
# Path params with hyphens (e.g. `{v1-workflow-run}`) are sanitized to underscores
# in the LLM-facing input schema (e.g. `v1_workflow_run`); see schema.py / handler.py.

tools:
  - operationId: "workflow:list"
    mcp_name: list_workflows
    description: |
      List all workflows registered for the current tenant. Use this when
      the user asks what workflows are available, or to discover the name
      to use for triggering.
    derived_params:
      tenant: ${AUTH_TENANT_ID}
    response_list_at: rows
    response_fields: [metadata.id, name, description]

  - operationId: "v1-workflow-run:list"
    mcp_name: list_runs
    description: |
      List recent workflow runs. Use this to answer questions about recent
      activity, failures, or to find a run ID for further inspection. The
      `since` arg is required (ISO 8601 datetime); supply a value within the
      last day or two for recent activity unless the user asks for a wider
      window. `only_tasks=false` (default) includes DAG-style multi-step
      workflows in addition to single tasks.
    derived_params:
      tenant: ${AUTH_TENANT_ID}
    defaults:
      limit: 20
      only_tasks: false
    response_list_at: rows
    response_fields: [metadata.id, status, displayName, startedAt, finishedAt, workflowVersionId]

  - operationId: "v1-workflow-run:get"
    mcp_name: get_run
    description: |
      Get full details of a specific workflow run by its external ID, including
      all tasks, their statuses, inputs, and outputs. Pass the run ID as the
      `v1_workflow_run` argument.

  - operationId: "v1-log-line:list"
    mcp_name: get_task_logs
    description: |
      Get application-level log output (print statements, logger calls) for
      a single task in a workflow run. Use this to diagnose why a task failed.
      Pass the task external ID as the `task` argument.
    response_list_at: rows
    response_fields: [createdAt, message, level, taskId]

  - operationId: "v1-task-event:list"
    mcp_name: get_task_events
    description: |
      Get the lifecycle event log for a single task in a workflow run
      (queued, started, finished, failed events with timestamps). Use this
      to understand the sequence of what happened. Pass the task external
      ID as the `task` argument.
    response_list_at: rows
    response_fields: [timestamp, eventType, message, errorMessage]

  - operationId: "worker:list"
    mcp_name: list_workers
    description: |
      List all workers connected to the current tenant. Use this to check
      if any workers are unhealthy or missing.
    derived_params:
      tenant: ${AUTH_TENANT_ID}
    response_list_at: rows
    response_fields: [metadata.id, name, status, lastHeartbeatAt]

  # === WRITES (registered only when HATCHET_MCP_ALLOW_WRITES=true) ===

  - operationId: "v1-workflow-run:create"
    mcp_name: trigger_workflow
    description: |
      Trigger a new run of a registered workflow with the given input. Returns
      the new run details. Does not wait for completion — use get_run to poll
      for results. `workflowName` and `input` are required.
    requires_write: true
    derived_params:
      tenant: ${AUTH_TENANT_ID}

  - operationId: "v1-task:cancel"
    mcp_name: cancel_run
    description: |
      Cancel running or queued tasks by external ID. Pass `externalIds` as a
      list containing the run or task ID(s) to cancel.
    requires_write: true
    derived_params:
      tenant: ${AUTH_TENANT_ID}

  - operationId: "v1-task:replay"
    mcp_name: replay_run
    description: |
      Replay previously failed or cancelled tasks with the same input. Pass
      `externalIds` as a list containing the run or task ID(s) to replay.
    requires_write: true
    derived_params:
      tenant: ${AUTH_TENANT_ID}
```

These operationIds were confirmed against the fetched spec (Hatchet @ `afbde7cf`).
If a future `fetch-spec.sh` run surfaces renames, update the IDs here to match.

- [ ] **Step 2: Sanity-check YAML loads**

Run:
```bash
python -c "import yaml; print(len(yaml.safe_load(open('hatchet_mcp/mcp-tools.yaml'))['tools']), 'tools')"
```
Expected: `9 tools` (6 reads + 3 writes).

- [ ] **Step 3: Commit**

```bash
git add hatchet_mcp/mcp-tools.yaml
git commit -m "feat: add curated mcp-tools.yaml starter set"
```

---

## Task 4: `auth.py` — JWT tenant extraction (TDD)

**Files:**
- Create: `hatchet_mcp/__init__.py` (empty)
- Create: `hatchet_mcp/auth.py`
- Create: `tests/__init__.py` (empty)
- Create: `tests/conftest.py` (will grow over subsequent tasks)
- Create: `tests/test_auth.py`

- [ ] **Step 1: Create empty package markers**

```bash
mkdir -p hatchet_mcp tests
: > hatchet_mcp/__init__.py
: > tests/__init__.py
```

- [ ] **Step 2: Write `tests/conftest.py` (initial; later TDD tasks append fixtures, never re-import)**

```python
"""Shared fixtures for hatchet_mcp tests.

Imports are consolidated at the top. Later TDD tasks only append new
fixture definitions below — they do not re-import.
"""
import jwt
import pytest


def _make_jwt(payload: dict) -> str:
    """Encode an unsigned-looking JWT with the given payload. Decode happens
    with verify_signature=False so signature content is irrelevant."""
    return jwt.encode(payload, "irrelevant", algorithm="HS256")
```

- [ ] **Step 3: Write the failing tests**

`tests/test_auth.py`:

```python
import pytest

from hatchet_mcp import auth

from .conftest import _make_jwt


def test_get_tenant_id_from_jwt_sub_claim():
    token = _make_jwt({"sub": "tenant-abc", "exp": 9999999999})
    assert auth.get_tenant_id(token, env_fallback=None) == "tenant-abc"


def test_get_tenant_id_falls_back_to_env_when_sub_missing():
    token = _make_jwt({"exp": 9999999999})
    assert auth.get_tenant_id(token, env_fallback="env-tenant") == "env-tenant"


def test_get_tenant_id_falls_back_to_env_on_malformed_token():
    assert auth.get_tenant_id("not-a-jwt", env_fallback="env-tenant") == "env-tenant"


def test_get_tenant_id_raises_when_both_missing():
    token = _make_jwt({"exp": 9999999999})
    with pytest.raises(RuntimeError, match="tenant"):
        auth.get_tenant_id(token, env_fallback=None)


def test_get_tenant_id_raises_on_malformed_and_no_fallback():
    with pytest.raises(RuntimeError, match="tenant"):
        auth.get_tenant_id("not-a-jwt", env_fallback=None)


def test_auth_headers_returns_bearer():
    assert auth.auth_headers("my-token") == {"Authorization": "Bearer my-token"}
```

- [ ] **Step 4: Run tests, confirm they fail with import error**

Run: `pytest tests/test_auth.py -v`
Expected: collection error / `ModuleNotFoundError: hatchet_mcp.auth`.

- [ ] **Step 5: Implement `hatchet_mcp/auth.py`**

```python
"""JWT tenant extraction and Authorization header builder."""
from __future__ import annotations

import jwt


def get_tenant_id(token: str, env_fallback: str | None) -> str:
    """Return the Hatchet tenant ID for a Bearer token.

    Decodes the JWT payload without signature verification (Hatchet itself
    verifies on the server). Reads the `sub` claim. Falls back to
    `env_fallback` if the claim is missing or the token is malformed.
    Raises RuntimeError if neither source yields a tenant ID.
    """
    sub: str | None = None
    try:
        payload = jwt.decode(token, options={"verify_signature": False})
        if isinstance(payload, dict):
            sub_val = payload.get("sub")
            if isinstance(sub_val, str) and sub_val:
                sub = sub_val
    except jwt.InvalidTokenError:
        sub = None

    if sub is not None:
        return sub
    if env_fallback:
        return env_fallback
    raise RuntimeError(
        "Could not resolve tenant ID: JWT `sub` claim missing/malformed and "
        "HATCHET_TENANT_ID env var unset. Set HATCHET_TENANT_ID or use a "
        "token whose `sub` claim is the tenant ID."
    )


def auth_headers(token: str) -> dict[str, str]:
    """Build the Authorization header dict for a Bearer token."""
    return {"Authorization": f"Bearer {token}"}
```

- [ ] **Step 6: Run tests, confirm they pass**

Run: `pytest tests/test_auth.py -v`
Expected: 6 passed.

- [ ] **Step 7: Commit**

```bash
git add hatchet_mcp/__init__.py hatchet_mcp/auth.py tests/__init__.py tests/conftest.py tests/test_auth.py
git commit -m "feat(auth): JWT tenant extraction with env fallback"
```

---

## Task 5: `errors.py` — API error wrapper (TDD)

**Files:**
- Create: `hatchet_mcp/errors.py`
- Create: `tests/test_errors.py`

- [ ] **Step 1: Write the failing tests**

`tests/test_errors.py`:

```python
import httpx

from hatchet_mcp import errors


def test_wraps_httpx_response_4xx_with_body():
    request = httpx.Request("GET", "https://example/api/x")
    response = httpx.Response(
        404, json={"message": "workflow run not found"}, request=request
    )
    result = errors.wrap_api_error(response)
    assert result["status"] == 404
    assert "404" in result["error"]
    assert "workflow run not found" in result["detail"]


def test_wraps_httpx_response_5xx_without_useful_body():
    request = httpx.Request("GET", "https://example/api/x")
    response = httpx.Response(500, text="<html>oops</html>", request=request)
    result = errors.wrap_api_error(response)
    assert result["status"] == 500
    assert "500" in result["error"]
    # Detail should not be empty even when body is non-JSON
    assert result["detail"]


def test_wraps_timeout_with_sentinel_zero_status():
    exc = httpx.ReadTimeout("read timed out")
    result = errors.wrap_api_error(exc)
    assert result["status"] == 0
    assert "Network" in result["error"] or "timed" in result["error"].lower()
    assert result["detail"] == "ReadTimeout"


def test_wraps_connection_error_with_sentinel_zero_status():
    exc = httpx.ConnectError("conn refused")
    result = errors.wrap_api_error(exc)
    assert result["status"] == 0
    assert result["detail"] == "ConnectError"


def test_wraps_unexpected_exception():
    exc = RuntimeError("something else")
    result = errors.wrap_api_error(exc)
    assert result["status"] == 0
    assert result["detail"] == "RuntimeError"
```

- [ ] **Step 2: Run tests, confirm they fail**

Run: `pytest tests/test_errors.py -v`
Expected: `ModuleNotFoundError: hatchet_mcp.errors`.

- [ ] **Step 3: Implement `hatchet_mcp/errors.py`**

```python
"""Wrap API failures into a structured envelope the LLM can reason about."""
from __future__ import annotations

import httpx


def wrap_api_error(exc_or_response: httpx.Response | Exception) -> dict:
    """Return a {error, status, detail} envelope.

    For HTTP responses: status is the real HTTP status code.
    For exceptions (timeout, network, unexpected): status is 0 (sentinel).
    """
    if isinstance(exc_or_response, httpx.Response):
        status = exc_or_response.status_code
        detail = _extract_detail(exc_or_response)
        return {
            "error": f"Hatchet API returned {status}",
            "status": status,
            "detail": detail,
        }

    exc = exc_or_response
    return {
        "error": f"Network error: {exc.__class__.__name__}",
        "status": 0,
        "detail": exc.__class__.__name__,
    }


def _extract_detail(response: httpx.Response) -> str:
    """Pull a short, useful string out of an error response body."""
    try:
        data = response.json()
    except ValueError:
        text = (response.text or "").strip()
        return text[:200] if text else response.reason_phrase or "no body"

    for key in ("message", "error", "detail", "description"):
        value = data.get(key) if isinstance(data, dict) else None
        if isinstance(value, str) and value:
            return value
    return str(data)[:200]
```

- [ ] **Step 4: Run tests, confirm they pass**

Run: `pytest tests/test_errors.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add hatchet_mcp/errors.py tests/test_errors.py
git commit -m "feat(errors): structured envelope wrapper for API failures"
```

---

## Task 6: `spec.py` — load + index OpenAPI operations (TDD)

**Files:**
- Modify: `tests/conftest.py` (add `synthetic_spec` fixture)
- Create: `hatchet_mcp/spec.py`
- Create: `tests/test_spec.py`

- [ ] **Step 1: Extend `tests/conftest.py` with `synthetic_spec`**

Append to `tests/conftest.py` (pytest already imported in Task 4):

```python
@pytest.fixture
def synthetic_spec() -> dict:
    """Minimal OpenAPI spec exercising every shape build_input_schema handles."""
    return {
        "openapi": "3.1.0",
        "info": {"title": "synth", "version": "0"},
        "paths": {
            "/api/v1/things": {
                "get": {
                    "operationId": "thingList",
                    "summary": "List things",
                    "parameters": [
                        {
                            "name": "limit",
                            "in": "query",
                            "description": "Max things",
                            "schema": {"type": "integer", "default": 50},
                        },
                    ],
                    "responses": {"200": {"description": "ok"}},
                },
            },
            "/api/v1/tenants/{tenant}/things": {
                "get": {
                    "operationId": "tenantThingList",
                    "parameters": [
                        {
                            "name": "tenant",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                        },
                        {
                            "name": "since_hours",
                            "in": "query",
                            "schema": {"type": "integer"},
                        },
                    ],
                    "responses": {"200": {"description": "ok"}},
                },
            },
            "/api/v1/tenants/{tenant}/things/{thing_id}/cancel": {
                "post": {
                    "operationId": "thingCancel",
                    "parameters": [
                        {"name": "tenant", "in": "path", "required": True,
                         "schema": {"type": "string"}},
                        {"name": "thing_id", "in": "path", "required": True,
                         "schema": {"type": "string"}},
                    ],
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "reason": {
                                            "type": "string",
                                            "description": "Why cancel",
                                        },
                                    },
                                    "required": ["reason"],
                                },
                            },
                        },
                    },
                    "responses": {"200": {"description": "ok"}},
                },
            },
        },
    }
```

- [ ] **Step 2: Write the failing tests**

`tests/test_spec.py`:

```python
import pytest
import yaml

from hatchet_mcp import spec


def test_load_spec_parses_yaml(tmp_path):
    f = tmp_path / "x.yaml"
    f.write_text(yaml.safe_dump({"openapi": "3.1.0", "paths": {}}))
    out = spec.load_spec(str(f))
    assert out == {"openapi": "3.1.0", "paths": {}}


def test_index_operations_returns_op_id_keyed_map(synthetic_spec):
    index = spec.index_operations(synthetic_spec)
    assert set(index.keys()) == {"thingList", "tenantThingList", "thingCancel"}


def test_index_operations_records_method_and_path(synthetic_spec):
    index = spec.index_operations(synthetic_spec)
    method, path, op = index["tenantThingList"]
    assert method == "get"
    assert path == "/api/v1/tenants/{tenant}/things"
    assert op["operationId"] == "tenantThingList"


def test_index_operations_ignores_path_items_without_operation_id(synthetic_spec):
    synthetic_spec["paths"]["/decorative"] = {"summary": "no ops here"}
    index = spec.index_operations(synthetic_spec)
    assert "decorative" not in index


def test_index_operations_raises_on_duplicate_op_id(synthetic_spec):
    synthetic_spec["paths"]["/duplicate"] = {
        "get": {"operationId": "thingList", "responses": {}}
    }
    with pytest.raises(RuntimeError, match="duplicate"):
        spec.index_operations(synthetic_spec)


def test_index_operations_resolves_body_schema_ref():
    """When requestBody.application/json.schema is a $ref, it must be inlined
    at index time so downstream (schema.py, handler.py) can see the properties."""
    spec_dict = {
        "openapi": "3.1.0",
        "paths": {
            "/api/x": {
                "post": {
                    "operationId": "createX",
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/XReq"}
                            }
                        }
                    },
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
        "components": {
            "schemas": {
                "XReq": {
                    "type": "object",
                    "properties": {"name": {"type": "string"}},
                    "required": ["name"],
                }
            }
        },
    }
    index = spec.index_operations(spec_dict)
    _, _, op = index["createX"]
    body_schema = op["requestBody"]["content"]["application/json"]["schema"]
    assert "$ref" not in body_schema
    assert body_schema["properties"]["name"]["type"] == "string"
    assert body_schema["required"] == ["name"]
```

- [ ] **Step 3: Run tests, confirm they fail**

Run: `pytest tests/test_spec.py -v`
Expected: `ModuleNotFoundError: hatchet_mcp.spec`.

- [ ] **Step 4: Implement `hatchet_mcp/spec.py`**

```python
"""Load and index the Hatchet OpenAPI spec."""
from __future__ import annotations

import yaml

# Standard OpenAPI HTTP methods that carry an operation object.
_HTTP_METHODS = frozenset(
    {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
)


def load_spec(path: str) -> dict:
    """Read a YAML OpenAPI document from disk."""
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def index_operations(spec_dict: dict) -> dict[str, tuple[str, str, dict]]:
    """Flatten `paths.<path>.<method>` into `{operationId: (method, path, op_obj)}`.

    Path-level fields (`summary`, `description`, `parameters`, ...) are skipped.
    Operations without an `operationId` are skipped. Duplicate operationIds
    raise RuntimeError because a curation entry could otherwise resolve to
    either one. Body schemas referenced via `$ref` are inlined so that
    downstream (schema.py, handler.py) can see properties directly.
    """
    components = (spec_dict.get("components") or {}).get("schemas") or {}
    index: dict[str, tuple[str, str, dict]] = {}
    for path, path_item in (spec_dict.get("paths") or {}).items():
        if not isinstance(path_item, dict):
            continue
        for method, op in path_item.items():
            if method not in _HTTP_METHODS or not isinstance(op, dict):
                continue
            op_id = op.get("operationId")
            if not isinstance(op_id, str) or not op_id:
                continue
            if op_id in index:
                prev_method, prev_path, _ = index[op_id]
                raise RuntimeError(
                    f"duplicate operationId {op_id!r} in spec: "
                    f"{prev_method.upper()} {prev_path} and {method.upper()} {path}"
                )
            index[op_id] = (method, path, _resolve_body_schema_ref(op, components))
    return index


def _resolve_body_schema_ref(op: dict, components: dict) -> dict:
    """Inline an `application/json` requestBody schema's top-level `$ref`.

    Hatchet's bundled spec keeps body schemas as `$ref` pointers into
    `components.schemas`. Downstream code (`schema.build_input_schema`,
    `handler._build_body`) iterates `schema["properties"]` directly, so the
    reference must be inlined first. Returns a shallow-copied op; returns the
    op unchanged if there's no body, no ref, or the ref doesn't resolve.
    Nested `$ref` inside properties is intentionally left alone — v1 only
    inspects top-level body properties.
    """
    body = op.get("requestBody")
    if not isinstance(body, dict):
        return op
    content = body.get("content") or {}
    json_body = content.get("application/json")
    if not isinstance(json_body, dict):
        return op
    schema = json_body.get("schema")
    if not isinstance(schema, dict) or "$ref" not in schema:
        return op
    ref = schema["$ref"]
    if not isinstance(ref, str) or not ref.startswith("#/components/schemas/"):
        return op
    name = ref.rsplit("/", 1)[-1]
    resolved = components.get(name)
    if not isinstance(resolved, dict):
        return op
    return {
        **op,
        "requestBody": {
            **body,
            "content": {
                **content,
                "application/json": {**json_body, "schema": resolved},
            },
        },
    }
```

- [ ] **Step 5: Run tests, confirm they pass**

Run: `pytest tests/test_spec.py -v`
Expected: 6 passed.

- [ ] **Step 6: Commit**

```bash
git add hatchet_mcp/spec.py tests/conftest.py tests/test_spec.py
git commit -m "feat(spec): load YAML + index operations by operationId"
```

---

## Task 7: `schema.py` — OpenAPI op → MCP inputSchema (TDD)

**Files:**
- Create: `hatchet_mcp/schema.py`
- Create: `tests/test_schema.py`

- [ ] **Step 1: Write the failing tests**

`tests/test_schema.py`:

```python
from hatchet_mcp import schema


def _op(synthetic_spec, op_id):
    """Helper: pull an op object out of the synthetic spec by operationId."""
    for path_item in synthetic_spec["paths"].values():
        for method, op in path_item.items():
            if isinstance(op, dict) and op.get("operationId") == op_id:
                return op
    raise KeyError(op_id)


def test_get_no_params_yields_empty_object_schema(synthetic_spec):
    out = schema.build_input_schema(_op(synthetic_spec, "thingList"), {})
    assert out["type"] == "object"
    # `limit` is a query param, so it should appear with its default
    assert "limit" in out["properties"]
    assert out["properties"]["limit"]["default"] == 50
    assert out["properties"]["limit"]["description"] == "Max things"


def test_derived_params_are_dropped_from_schema(synthetic_spec):
    cfg = {"derived_params": {"tenant": "${AUTH_TENANT_ID}"}}
    out = schema.build_input_schema(_op(synthetic_spec, "tenantThingList"), cfg)
    assert "tenant" not in out["properties"]
    assert "since_hours" in out["properties"]


def test_defaults_from_curation_override_spec(synthetic_spec):
    cfg = {
        "derived_params": {"tenant": "${AUTH_TENANT_ID}"},
        "defaults": {"since_hours": 24},
    }
    out = schema.build_input_schema(_op(synthetic_spec, "tenantThingList"), cfg)
    assert out["properties"]["since_hours"]["default"] == 24


def test_post_body_inlined_flat(synthetic_spec):
    # Only `tenant` is derived; `thing_id` stays in the schema so the LLM
    # provides it. `reason` comes from the body and should also be required.
    cfg = {"derived_params": {"tenant": "${AUTH_TENANT_ID}"}}
    out = schema.build_input_schema(_op(synthetic_spec, "thingCancel"), cfg)
    assert "tenant" not in out["properties"]
    assert "thing_id" in out["properties"]
    assert "thing_id" in out["required"]
    assert "reason" in out["properties"]
    assert out["properties"]["reason"]["type"] == "string"
    assert out["properties"]["reason"]["description"] == "Why cancel"
    assert "reason" in out["required"]


def test_required_path_params_marked_required(synthetic_spec):
    out = schema.build_input_schema(_op(synthetic_spec, "tenantThingList"), {})
    assert "tenant" in out["required"]


def test_required_excludes_derived_params(synthetic_spec):
    cfg = {"derived_params": {"tenant": "${AUTH_TENANT_ID}"}}
    out = schema.build_input_schema(_op(synthetic_spec, "tenantThingList"), cfg)
    assert "tenant" not in out["required"]


def test_hyphenated_param_names_are_sanitized_to_underscores():
    """Hatchet uses hyphenated path param names like {v1-workflow-run} which
    can't be Python kwargs. build_input_schema must translate to underscored
    names for the LLM-facing schema."""
    op = {
        "operationId": "getThing",
        "parameters": [
            {
                "name": "v1-workflow-run",
                "in": "path",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
                "description": "The run ID",
            },
        ],
    }
    out = schema.build_input_schema(op, {})
    assert "v1_workflow_run" in out["properties"]
    assert "v1-workflow-run" not in out["properties"]
    assert "v1_workflow_run" in out["required"]
    assert out["properties"]["v1_workflow_run"]["description"] == "The run ID"
```

- [ ] **Step 2: Run tests, confirm they fail**

Run: `pytest tests/test_schema.py -v`
Expected: `ModuleNotFoundError: hatchet_mcp.schema`.

- [ ] **Step 3: Implement `hatchet_mcp/schema.py`**

```python
"""Translate an OpenAPI operation into an MCP inputSchema (JSON Schema)."""
from __future__ import annotations

from typing import Any


def build_input_schema(op: dict, tool_cfg: dict) -> dict:
    """Build a flat JSON Schema for one OpenAPI operation.

    - Merges path + query + body params into one `properties` object.
    - Drops any param named in `tool_cfg["derived_params"]`.
    - Applies any `tool_cfg["defaults"]` as JSON Schema `default` values.
    - Preserves each param's `description`.
    - Marks required: path params (always) + body required + LLM-required.
    - Sanitizes hyphenated param names to underscores for the LLM-facing
      schema (Python kwargs can't contain hyphens). The handler unsanitizes
      at request time via the same `replace("-", "_")` rule. derived_params
      and defaults keys in curation use the *original* spec names (with
      hyphens); they're matched before sanitization.
    """
    derived = set((tool_cfg.get("derived_params") or {}).keys())
    defaults = tool_cfg.get("defaults") or {}

    properties: dict[str, dict[str, Any]] = {}
    required: list[str] = []

    for param in op.get("parameters") or []:
        name = param.get("name")
        if not name or name in derived:
            continue
        safe_name = _sanitize(name)
        prop = dict(param.get("schema") or {})
        if "description" in param:
            prop["description"] = param["description"]
        if name in defaults:
            prop["default"] = defaults[name]
        properties[safe_name] = prop
        if param.get("required") or param.get("in") == "path":
            required.append(safe_name)

    body_schema = _extract_json_body_schema(op)
    if body_schema:
        for name, prop in (body_schema.get("properties") or {}).items():
            if name in derived:
                continue
            safe_name = _sanitize(name)
            properties[safe_name] = dict(prop)
            if name in defaults:
                properties[safe_name]["default"] = defaults[name]
        for name in body_schema.get("required") or []:
            safe_name = _sanitize(name)
            if name not in derived and safe_name not in required:
                required.append(safe_name)

    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def _sanitize(name: str) -> str:
    """Map an OpenAPI param name to a valid Python identifier."""
    return name.replace("-", "_")


def _extract_json_body_schema(op: dict) -> dict | None:
    """Return the JSON Schema for an `application/json` request body, if any."""
    body = op.get("requestBody")
    if not isinstance(body, dict):
        return None
    content = body.get("content") or {}
    json_body = content.get("application/json")
    if not isinstance(json_body, dict):
        return None
    return json_body.get("schema") or None
```

- [ ] **Step 4: Run tests, confirm they pass**

Run: `pytest tests/test_schema.py -v`
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add hatchet_mcp/schema.py tests/test_schema.py
git commit -m "feat(schema): OpenAPI op -> flat MCP inputSchema"
```

---

## Task 8: `handler.py` — call_operation with respx mocks (TDD)

**Files:**
- Modify: `tests/conftest.py` (add `auth_ctx` fixture)
- Create: `hatchet_mcp/handler.py`
- Create: `tests/test_handler.py`

- [ ] **Step 1: Extend `tests/conftest.py` with `auth_ctx`**

Append to `tests/conftest.py`:

```python
@pytest.fixture
def auth_ctx() -> dict:
    return {"token": "test-token", "tenant_id": "tenant-xyz"}
```

- [ ] **Step 2: Write the failing tests**

`tests/test_handler.py`:

```python
import httpx
import pytest
import respx

from hatchet_mcp import handler


def _op_meta(method, path, op):
    return (method, path, op)


async def test_calls_url_with_path_substitution_and_auth(auth_ctx):
    op = {"operationId": "thingList", "parameters": []}
    cfg = {}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            route = r.get("/api/v1/things").respond(200, json={"ok": True})
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/things", op), cfg, {}, http, auth_ctx
            )
            assert route.called
            assert out == {"ok": True}
            assert route.calls.last.request.headers["authorization"] == "Bearer test-token"


async def test_derived_tenant_substituted_into_path(auth_ctx):
    op = {
        "operationId": "tenantThingList",
        "parameters": [
            {"name": "tenant", "in": "path", "required": True, "schema": {"type": "string"}}
        ],
    }
    cfg = {"derived_params": {"tenant": "${AUTH_TENANT_ID}"}}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            route = r.get("/api/v1/tenants/tenant-xyz/things").respond(200, json={})
            await handler.call_operation(
                _op_meta("get", "/api/v1/tenants/{tenant}/things", op),
                cfg, {}, http, auth_ctx,
            )
            assert route.called


async def test_query_params_passed_through(auth_ctx):
    op = {
        "operationId": "tenantThingList",
        "parameters": [
            {"name": "tenant", "in": "path", "required": True, "schema": {"type": "string"}},
            {"name": "since_hours", "in": "query", "schema": {"type": "integer"}},
        ],
    }
    cfg = {"derived_params": {"tenant": "${AUTH_TENANT_ID}"}}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            route = r.get("/api/v1/tenants/tenant-xyz/things",
                          params={"since_hours": "24"}).respond(200, json={})
            await handler.call_operation(
                _op_meta("get", "/api/v1/tenants/{tenant}/things", op),
                cfg, {"since_hours": 24}, http, auth_ctx,
            )
            assert route.called


async def test_post_body_built_from_args(auth_ctx):
    op = {
        "operationId": "thingCancel",
        "parameters": [
            {"name": "tenant", "in": "path", "required": True, "schema": {"type": "string"}}
        ],
        "requestBody": {
            "content": {"application/json": {"schema": {"type": "object"}}},
        },
    }
    cfg = {"derived_params": {"tenant": "${AUTH_TENANT_ID}"}}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            route = r.post("/api/v1/tenants/tenant-xyz/cancel",
                           json={"reason": "user request"}).respond(200, json={"ok": True})
            await handler.call_operation(
                _op_meta("post", "/api/v1/tenants/{tenant}/cancel", op),
                cfg, {"reason": "user request"}, http, auth_ctx,
            )
            assert route.called


async def test_response_fields_projection(auth_ctx):
    op = {"operationId": "x", "parameters": []}
    cfg = {"response_fields": ["metadata.id", "name"]}
    body = {"metadata": {"id": "abc", "version": 1}, "name": "thing", "extra": "drop"}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            r.get("/api/v1/x").respond(200, json=body)
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/x", op), cfg, {}, http, auth_ctx,
            )
            assert out == {"metadata.id": "abc", "name": "thing"}


async def test_response_fields_missing_path_returns_null(auth_ctx):
    op = {"operationId": "x", "parameters": []}
    cfg = {"response_fields": ["metadata.id", "missing.field"]}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            r.get("/api/v1/x").respond(200, json={"metadata": {"id": "abc"}})
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/x", op), cfg, {}, http, auth_ctx,
            )
            assert out == {"metadata.id": "abc", "missing.field": None}


async def test_no_response_fields_passes_full_body(auth_ctx):
    op = {"operationId": "x", "parameters": []}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            r.get("/api/v1/x").respond(200, json={"a": 1, "b": 2})
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/x", op), {}, {}, http, auth_ctx,
            )
            assert out == {"a": 1, "b": 2}


async def test_4xx_wrapped_into_error_envelope(auth_ctx):
    op = {"operationId": "x", "parameters": []}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            r.get("/api/v1/x").respond(404, json={"message": "nope"})
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/x", op), {}, {}, http, auth_ctx,
            )
            assert out["status"] == 404
            assert "404" in out["error"]
            assert out["detail"] == "nope"


async def test_timeout_wrapped_into_error_envelope(auth_ctx):
    op = {"operationId": "x", "parameters": []}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            r.get("/api/v1/x").mock(side_effect=httpx.ReadTimeout("slow"))
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/x", op), {}, {}, http, auth_ctx,
            )
            assert out["status"] == 0
            assert out["detail"] == "ReadTimeout"


async def test_unknown_sentinel_raises_at_request_time(auth_ctx):
    op = {
        "operationId": "x",
        "parameters": [
            {"name": "x", "in": "path", "required": True, "schema": {"type": "string"}}
        ],
    }
    cfg = {"derived_params": {"x": "${UNKNOWN_SENTINEL}"}}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with pytest.raises(RuntimeError, match="sentinel"):
            await handler.call_operation(
                _op_meta("get", "/api/v1/{x}", op), cfg, {}, http, auth_ctx,
            )


async def test_non_json_2xx_response_wrapped(auth_ctx):
    op = {"operationId": "x", "parameters": []}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            r.get("/api/v1/x").respond(200, text="not json")
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/x", op), {}, {}, http, auth_ctx,
            )
            assert out["status"] == 200
            assert "non-JSON" in out["error"]
            assert "not json" in out["detail"]


async def test_response_list_at_projects_each_row(auth_ctx):
    op = {"operationId": "x", "parameters": []}
    cfg = {"response_list_at": "rows", "response_fields": ["metadata.id", "name"]}
    body = {
        "rows": [
            {"metadata": {"id": "a"}, "name": "alpha", "extra": "drop"},
            {"metadata": {"id": "b"}, "name": "beta", "extra": "drop"},
        ],
        "pagination": {"next_page": None},
    }
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            r.get("/api/v1/x").respond(200, json=body)
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/x", op), cfg, {}, http, auth_ctx,
            )
            assert out == {
                "rows": [
                    {"metadata.id": "a", "name": "alpha"},
                    {"metadata.id": "b", "name": "beta"},
                ]
            }


async def test_response_list_at_missing_returns_empty_list(auth_ctx):
    """Defensive: if the list key isn't in the response (or isn't a list),
    return {key: []} instead of raising — the LLM sees an empty list, not a crash."""
    op = {"operationId": "x", "parameters": []}
    cfg = {"response_list_at": "rows", "response_fields": ["name"]}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            r.get("/api/v1/x").respond(200, json={"pagination": {}})
            out = await handler.call_operation(
                _op_meta("get", "/api/v1/x", op), cfg, {}, http, auth_ctx,
            )
            assert out == {"rows": []}


async def test_hyphenated_path_param_substituted_from_sanitized_arg(auth_ctx):
    """The path template has {v1-workflow-run}; the LLM provides v1_workflow_run.
    The handler must un-sanitize when looking up args."""
    op = {
        "operationId": "x",
        "parameters": [
            {"name": "v1-workflow-run", "in": "path", "required": True,
             "schema": {"type": "string"}},
        ],
    }
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            route = r.get("/api/v1/runs/run-abc").respond(200, json={})
            await handler.call_operation(
                _op_meta("get", "/api/v1/runs/{v1-workflow-run}", op),
                {}, {"v1_workflow_run": "run-abc"}, http, auth_ctx,
            )
            assert route.called
```

- [ ] **Step 3: Run tests, confirm they fail**

Run: `pytest tests/test_handler.py -v`
Expected: `ModuleNotFoundError: hatchet_mcp.handler`.

- [ ] **Step 4: Implement `hatchet_mcp/handler.py`**

```python
"""Generic OpenAPI op -> httpx call -> projected/wrapped result."""
from __future__ import annotations

import logging
import string
from typing import Any

import httpx

from . import errors
from .auth import auth_headers
from .schema import _sanitize

_log = logging.getLogger(__name__)


async def call_operation(
    op_meta: tuple[str, str, dict],
    tool_cfg: dict,
    args: dict[str, Any],
    http_client: httpx.AsyncClient,
    auth_ctx: dict[str, str],
) -> dict:
    """Translate (op, args, auth) into one HTTP call and return a dict.

    Never raises (except for programmer errors like unknown sentinels caught
    at startup): all transport/HTTP failures are wrapped as error envelopes.
    """
    method, path_template, op = op_meta
    args = dict(args)  # don't mutate caller's dict
    derived = tool_cfg.get("derived_params") or {}

    try:
        path = _substitute_path(path_template, args, derived, auth_ctx)
        query = _build_query(op, args)
        body = _build_body(op, args) if method.lower() in {"post", "put", "patch"} else None
        headers = auth_headers(auth_ctx["token"])
    except RuntimeError:
        raise  # unknown sentinel etc. — fail loud at request time

    try:
        response = await http_client.request(
            method.upper(),
            path,
            params=query or None,
            json=body if body else None,
            headers=headers,
        )
    except httpx.HTTPError as exc:
        _log.warning("HTTP transport error on %s %s: %s", method, path, exc)
        return errors.wrap_api_error(exc)
    except Exception as exc:  # noqa: BLE001 -- truly unexpected; surface as envelope
        _log.exception("Unexpected error on %s %s", method, path)
        return errors.wrap_api_error(exc)

    if response.status_code >= 400:
        return errors.wrap_api_error(response)

    try:
        data = response.json()
    except ValueError:
        # 2xx but body isn't JSON. Surface a distinct envelope so the LLM
        # doesn't see "Hatchet API returned 200" (which would be confusing).
        text = (response.text or "")[:200]
        return {
            "error": "Hatchet returned a non-JSON response",
            "status": response.status_code,
            "detail": text or response.reason_phrase or "empty body",
        }

    fields = tool_cfg.get("response_fields")
    list_at = tool_cfg.get("response_list_at")
    if list_at and fields:
        rows = data.get(list_at) if isinstance(data, dict) else None
        if not isinstance(rows, list):
            return {list_at: []}
        return {list_at: [_project_fields(row, fields) for row in rows]}
    if fields:
        return _project_fields(data, fields)
    return data


def _substitute_path(
    template: str,
    args: dict,
    derived: dict,
    auth_ctx: dict,
) -> str:
    """Replace each {param} in the path template.

    Pulls from derived_params first (resolving sentinels), then from `args`
    (the LLM-provided dict, keyed by sanitized — underscored — names since
    that's what the input schema exposed). Popping from args means a value
    consumed by the path won't also leak into query/body.
    """
    out = template
    for _, field_name, _, _ in string.Formatter().parse(template):
        if field_name is None:
            continue
        if field_name in derived:
            value = _resolve_sentinel(derived[field_name], auth_ctx)
        else:
            arg_key = _sanitize(field_name)
            if arg_key not in args:
                raise RuntimeError(
                    f"missing required path parameter {field_name!r} "
                    f"(expected as {arg_key!r} in args) for template {template!r}"
                )
            value = args.pop(arg_key)
        out = out.replace("{" + field_name + "}", str(value))
    return out


def _resolve_sentinel(sentinel: str, auth_ctx: dict) -> str:
    """Map an auth-derived sentinel to its value. Only ${AUTH_TENANT_ID} for v1."""
    if sentinel == "${AUTH_TENANT_ID}":
        return auth_ctx["tenant_id"]
    raise RuntimeError(
        f"unknown derived_params sentinel: {sentinel!r}. "
        "Supported sentinels: ${AUTH_TENANT_ID}."
    )


def _build_query(op: dict, args: dict) -> dict:
    """Pull remaining args matching the op's `in: query` parameters.

    Wire keys use the spec's original parameter name. Args are keyed by the
    sanitized name (what the LLM-facing schema exposed), so look up via
    `_sanitize`.
    """
    out: dict[str, Any] = {}
    for param in op.get("parameters") or []:
        if param.get("in") != "query":
            continue
        name = param.get("name")
        if not name:
            continue
        arg_key = _sanitize(name)
        if arg_key in args:
            out[name] = args.pop(arg_key)
    return out


def _build_body(op: dict, args: dict) -> dict:
    """Build a JSON body from remaining args matching the body schema's properties.

    Wire keys use the spec's original property name. Args are keyed by the
    sanitized name, so look up via `_sanitize` and write back the original.

    If the body schema declares properties, only matching args go into the body.
    If the schema has no declared properties (free-form object), all remaining
    args become the body keyed by their (sanitized) names — the LLM is expected
    to follow the op's documentation.
    """
    body = op.get("requestBody")
    if not isinstance(body, dict):
        return {}
    content = body.get("content") or {}
    json_body = content.get("application/json")
    if not isinstance(json_body, dict):
        return {}
    schema = json_body.get("schema") or {}
    properties = schema.get("properties") or {}

    if properties:
        out: dict[str, Any] = {}
        for name in properties:
            arg_key = _sanitize(name)
            if arg_key in args:
                out[name] = args.pop(arg_key)
        return out

    # Free-form body — drain args into the body.
    out = dict(args)
    args.clear()
    return out


def _project_fields(data: Any, fields: list[str]) -> dict:
    """Project dotted-path fields from `data`. Missing path → None."""
    out: dict[str, Any] = {}
    for path in fields:
        cur: Any = data
        for segment in path.split("."):
            if isinstance(cur, dict) and segment in cur:
                cur = cur[segment]
            else:
                cur = None
                break
        out[path] = cur
    return out
```

- [ ] **Step 5: Run tests, confirm they pass**

Run: `pytest tests/test_handler.py -v`
Expected: 14 passed.

If `test_non_json_2xx_response_wrapped` fails because the detail doesn't include "not json", inspect `errors._extract_detail` — it should return the first 200 chars of the body when JSON parse fails. The test asserts `"not json" in out["detail"]` so the truncation should preserve that.

- [ ] **Step 6: Commit**

```bash
git add hatchet_mcp/handler.py tests/conftest.py tests/test_handler.py
git commit -m "feat(handler): translate op + args + auth into HTTP call with error envelope"
```

---

## Task 9: `server.py` — `build_server` (TDD)

**Files:**
- Modify: `tests/conftest.py` (add `synthetic_curation` fixture)
- Create: `hatchet_mcp/server.py`
- Create: `tests/test_server.py`

- [ ] **Step 1: Extend `tests/conftest.py` with `synthetic_curation` and `operations_index`**

Append to `tests/conftest.py`:

```python
@pytest.fixture
def synthetic_curation() -> list[dict]:
    return [
        {
            "operationId": "thingList",
            "mcp_name": "list_things",
            "description": "List things.",
            "defaults": {"limit": 20},
        },
        {
            "operationId": "tenantThingList",
            "mcp_name": "list_tenant_things",
            "description": "List tenant things.",
            "derived_params": {"tenant": "${AUTH_TENANT_ID}"},
        },
        {
            "operationId": "thingCancel",
            "mcp_name": "cancel_thing",
            "description": "Cancel a thing.",
            "requires_write": True,
            "derived_params": {"tenant": "${AUTH_TENANT_ID}"},
        },
    ]


@pytest.fixture
def operations_index(synthetic_spec):
    from hatchet_mcp.spec import index_operations
    return index_operations(synthetic_spec)
```

- [ ] **Step 2: Write the failing tests**

`tests/test_server.py`:

```python
import httpx
import pytest

from hatchet_mcp import server


async def _registered_tool_names(mcp) -> set[str]:
    """Return the set of registered tool names from a FastMCP instance.

    Probes both modern (`list_tools()` async) and legacy (`_tool_manager._tools`)
    APIs so the test survives FastMCP version drift.
    """
    if hasattr(mcp, "list_tools"):
        result = mcp.list_tools()
        if hasattr(result, "__await__"):
            result = await result
        return {t.name for t in result}
    if hasattr(mcp, "_tool_manager"):
        return set(mcp._tool_manager._tools.keys())
    raise AssertionError(f"don't know how to introspect FastMCP {type(mcp)!r}")


async def test_build_server_registers_reads_only_when_writes_off(
    operations_index, synthetic_curation, auth_ctx
):
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        mcp = server.build_server(
            operations=operations_index,
            curation=synthetic_curation,
            auth_ctx=auth_ctx,
            http_client=http,
            allow_writes=False,
        )
        names = await _registered_tool_names(mcp)
        assert "list_things" in names
        assert "list_tenant_things" in names
        assert "cancel_thing" not in names


async def test_build_server_registers_writes_when_writes_on(
    operations_index, synthetic_curation, auth_ctx
):
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        mcp = server.build_server(
            operations=operations_index,
            curation=synthetic_curation,
            auth_ctx=auth_ctx,
            http_client=http,
            allow_writes=True,
        )
        names = await _registered_tool_names(mcp)
        assert names == {"list_things", "list_tenant_things", "cancel_thing"}


async def test_build_server_raises_on_missing_operation_id(
    operations_index, synthetic_curation, auth_ctx
):
    bad = synthetic_curation + [
        {"operationId": "doesNotExist", "mcp_name": "x", "description": "x"}
    ]
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with pytest.raises(RuntimeError, match="doesNotExist"):
            server.build_server(
                operations=operations_index,
                curation=bad,
                auth_ctx=auth_ctx,
                http_client=http,
                allow_writes=False,
            )


async def test_build_server_raises_on_unknown_sentinel(
    operations_index, synthetic_curation, auth_ctx
):
    bad = synthetic_curation + [
        {
            "operationId": "thingList",
            "mcp_name": "y",
            "description": "y",
            "derived_params": {"limit": "${SOMETHING_ELSE}"},
        }
    ]
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with pytest.raises(RuntimeError, match="sentinel"):
            server.build_server(
                operations=operations_index,
                curation=bad,
                auth_ctx=auth_ctx,
                http_client=http,
                allow_writes=False,
            )


async def test_build_server_raises_on_unknown_derived_param_key(
    operations_index, auth_ctx
):
    """derived_params keys must match a real path/query param on the op,
    or path substitution silently does nothing and the LLM sees garbage."""
    bad = [{
        "operationId": "thingList",
        "mcp_name": "x",
        "description": "x",
        "derived_params": {"nonexistent_param": "${AUTH_TENANT_ID}"},
    }]
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with pytest.raises(RuntimeError, match="derived_params"):
            server.build_server(
                operations=operations_index,
                curation=bad,
                auth_ctx=auth_ctx,
                http_client=http,
                allow_writes=False,
            )


async def test_build_server_raises_on_unknown_default_key(
    operations_index, auth_ctx
):
    """defaults keys must match a real param or body field, or the value is
    shown to the LLM in the schema but silently dropped at request time."""
    bad = [{
        "operationId": "thingList",
        "mcp_name": "x",
        "description": "x",
        "defaults": {"nonexistent_field": 42},
    }]
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with pytest.raises(RuntimeError, match="defaults"):
            server.build_server(
                operations=operations_index,
                curation=bad,
                auth_ctx=auth_ctx,
                http_client=http,
                allow_writes=False,
            )


async def test_build_server_raises_on_response_list_at_without_response_fields(
    operations_index, auth_ctx
):
    """response_list_at projects each row by response_fields; both must be set."""
    bad = [{
        "operationId": "thingList",
        "mcp_name": "x",
        "description": "x",
        "response_list_at": "rows",
    }]
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with pytest.raises(RuntimeError, match="response_list_at"):
            server.build_server(
                operations=operations_index,
                curation=bad,
                auth_ctx=auth_ctx,
                http_client=http,
                allow_writes=False,
            )
```

- [ ] **Step 3: Run tests, confirm they fail**

Run: `pytest tests/test_server.py -v`
Expected: `ModuleNotFoundError: hatchet_mcp.server`.

- [ ] **Step 4: Implement `hatchet_mcp/server.py` (build_server only; main comes in Task 10)**

```python
"""FastMCP server assembly + entry point."""
from __future__ import annotations

import logging
from typing import Any

import httpx
from fastmcp import FastMCP

from .handler import call_operation
from .schema import build_input_schema

_log = logging.getLogger(__name__)

# Recognized sentinels for derived_params. Adding a new one requires also
# wiring it into _resolve_sentinel in handler.py.
_KNOWN_SENTINELS = frozenset({"${AUTH_TENANT_ID}"})


def build_server(
    operations: dict[str, tuple[str, str, dict]],
    curation: list[dict],
    auth_ctx: dict[str, str],
    http_client: httpx.AsyncClient,
    allow_writes: bool,
) -> FastMCP:
    """Construct and return a FastMCP instance with one tool per curated entry.

    Validates the curation against the operations index before registering
    anything. Skips entries with `requires_write: true` unless `allow_writes`.
    """
    _validate_curation(operations, curation)

    mcp = FastMCP("hatchet")
    registered: list[str] = []

    for entry in curation:
        if entry.get("requires_write") and not allow_writes:
            continue

        op_id = entry["operationId"]
        op_meta = operations[op_id]
        _, _, op = op_meta
        input_schema = build_input_schema(op, entry)

        async def _handler(
            __op_meta=op_meta,
            __cfg=entry,
            __http=http_client,
            __auth=auth_ctx,
            **kwargs,
        ):
            return await call_operation(__op_meta, __cfg, kwargs, __http, __auth)

        _add_tool(
            mcp,
            name=entry["mcp_name"],
            description=entry["description"],
            input_schema=input_schema,
            handler=_handler,
        )
        registered.append(entry["mcp_name"])

    _log.info(
        "hatchet-mcp registered %d tool(s): %s",
        len(registered),
        ", ".join(registered) or "(none)",
    )
    return mcp


def _validate_curation(
    operations: dict[str, tuple[str, str, dict]],
    curation: list[dict],
) -> None:
    """Fail loudly on any drift between the curation and the spec.

    Catches mistakes that would otherwise produce silent runtime bugs:
    - operationId not in spec → no tool to back the handler
    - sentinel value not recognized → request-time crash
    - derived_params key not a real path/query param → value is silently dropped
    - defaults key not a real arg name → LLM is shown a phantom parameter
    - response_list_at without response_fields → per-row projection is undefined
    """
    missing = sorted(
        {e["operationId"] for e in curation if e["operationId"] not in operations}
    )
    if missing:
        raise RuntimeError(
            f"mcp-tools.yaml references operationIds not found in spec: {missing}. "
            "Re-run scripts/fetch-spec.sh and adjust mcp-tools.yaml if Hatchet renamed them."
        )

    unknown_sentinels: list[tuple[str, str]] = []
    bad_derived_keys: list[tuple[str, str]] = []
    bad_default_keys: list[tuple[str, str]] = []
    list_at_without_fields: list[str] = []

    for entry in curation:
        op_id = entry["operationId"]
        _, _, op = operations[op_id]
        op_param_names = {
            p["name"] for p in (op.get("parameters") or []) if isinstance(p, dict) and "name" in p
        }
        valid_arg_names = op_param_names | _body_property_names(op)

        for value in (entry.get("derived_params") or {}).values():
            if isinstance(value, str) and value.startswith("${") and value not in _KNOWN_SENTINELS:
                unknown_sentinels.append((op_id, value))

        for key in (entry.get("derived_params") or {}):
            if key not in op_param_names:
                bad_derived_keys.append((op_id, key))

        for key in (entry.get("defaults") or {}):
            if key not in valid_arg_names:
                bad_default_keys.append((op_id, key))

        if entry.get("response_list_at") and not entry.get("response_fields"):
            list_at_without_fields.append(op_id)

    if unknown_sentinels:
        raise RuntimeError(
            f"mcp-tools.yaml uses unknown derived_params sentinel(s): {unknown_sentinels}. "
            f"Supported: {sorted(_KNOWN_SENTINELS)}."
        )
    if bad_derived_keys:
        raise RuntimeError(
            f"mcp-tools.yaml derived_params keys not in op path/query params: {bad_derived_keys}. "
            "derived_params only substitutes path or query parameters, not body fields."
        )
    if bad_default_keys:
        raise RuntimeError(
            f"mcp-tools.yaml defaults keys not in op params or body schema: {bad_default_keys}. "
            "A default for a non-existent param would be shown to the LLM but silently dropped."
        )
    if list_at_without_fields:
        raise RuntimeError(
            f"mcp-tools.yaml entries with response_list_at but no response_fields: "
            f"{list_at_without_fields}. response_list_at projects each row by response_fields; "
            "both must be set together."
        )


def _body_property_names(op: dict) -> set[str]:
    """Names of top-level properties in the op's application/json body schema."""
    body = op.get("requestBody")
    if not isinstance(body, dict):
        return set()
    json_body = (body.get("content") or {}).get("application/json")
    if not isinstance(json_body, dict):
        return set()
    schema = json_body.get("schema") or {}
    return set((schema.get("properties") or {}).keys())


def _add_tool(
    mcp: FastMCP,
    *,
    name: str,
    description: str,
    input_schema: dict,
    handler: Any,
) -> None:
    """Register a tool with FastMCP 2.x.

    FastMCP 2's `add_tool(fn, name=..., description=...)` derives the input
    schema from `fn`'s signature. We synthesize a wrapper whose signature
    mirrors the JSON Schema we built, so the derived tool schema matches.
    """
    wrapper = _make_signed_wrapper(input_schema, handler)
    mcp.add_tool(wrapper, name=name, description=description)


def _make_signed_wrapper(input_schema: dict, handler: Any) -> Any:
    """Build an async wrapper whose signature mirrors input_schema.

    FastMCP 2.x derives the tool's input schema from the registered function's
    signature, so we build a wrapper whose params line up 1:1 with our schema.
    """
    import inspect

    type_map = {
        "string": str,
        "integer": int,
        "number": float,
        "boolean": bool,
        "object": dict,
        "array": list,
    }
    required = set(input_schema.get("required") or [])
    properties = input_schema.get("properties") or {}

    params: list[inspect.Parameter] = []
    for prop_name, prop in properties.items():
        annotation = type_map.get(prop.get("type", ""), Any)
        if "default" in prop:
            default: Any = prop["default"]
        elif prop_name not in required:
            default = None
        else:
            default = inspect.Parameter.empty
        params.append(
            inspect.Parameter(
                prop_name,
                inspect.Parameter.KEYWORD_ONLY,
                default=default,
                annotation=annotation,
            )
        )

    async def wrapper(**kwargs: Any) -> Any:
        return await handler(**kwargs)

    wrapper.__signature__ = inspect.Signature(params)  # type: ignore[attr-defined]
    return wrapper
```

- [ ] **Step 5: Run tests, confirm they pass**

Run: `pytest tests/test_server.py -v`
Expected: 7 passed.

If `_tool_names` introspection fails because the installed FastMCP exposes neither `list_tools` nor `_tool_manager`, inspect `dir(mcp)` and update the helper. The test exists specifically to catch FastMCP API drift.

- [ ] **Step 6: Commit**

```bash
git add hatchet_mcp/server.py tests/conftest.py tests/test_server.py
git commit -m "feat(server): build_server with drift + sentinel validation"
```

---

## Task 10: `server.py` — `main()` + `__main__.py`

This is the env-loading + run loop. Tested manually in Task 19 (no automated test for env handling — it's all I/O).

**Files:**
- Modify: `hatchet_mcp/server.py` (append `main()` and helpers)
- Create: `hatchet_mcp/__main__.py`

- [ ] **Step 1: Extend `hatchet_mcp/server.py` with `main()`**

This step does two things to `server.py`: (a) replace the import block at the top of the file with the expanded version below (adds `asyncio`, `os`, `sys`, `Path`, `yaml`, and the new `.auth` / `.spec` imports — all alphabetized to keep ruff E402 + I happy), and (b) append the entry-point function bodies at the end of the file.

**(a) Replace the import block at the top of `server.py` with:**

```python
"""FastMCP server assembly + entry point."""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path
from typing import Any

import httpx
import yaml
from fastmcp import FastMCP

from .auth import get_tenant_id
from .handler import call_operation
from .schema import build_input_schema
from .spec import index_operations, load_spec
```

**(b) Append to the end of `server.py`:**

```python
# === entry point ===


def main() -> None:
    """Console-script entry. Loads env, builds the server, runs the stdio loop."""
    token = os.environ.get("HATCHET_API_TOKEN")
    if not token:
        sys.stderr.write(
            "error: HATCHET_API_TOKEN env var is required. "
            "Set it to a Hatchet bearer token and retry.\n"
        )
        sys.exit(2)

    api_url = os.environ.get("HATCHET_API_URL", "https://app.hatchet.run").rstrip("/")
    env_tenant = os.environ.get("HATCHET_TENANT_ID") or None
    allow_writes = os.environ.get("HATCHET_MCP_ALLOW_WRITES", "").lower() == "true"
    log_level = os.environ.get("HATCHET_LOG_LEVEL", "INFO").upper()

    logging.basicConfig(
        stream=sys.stderr,
        level=log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )

    tenant_id = get_tenant_id(token, env_tenant)
    auth_ctx = {"token": token, "tenant_id": tenant_id}

    pkg_root = Path(__file__).resolve().parent
    spec_dict = load_spec(str(pkg_root / "hatchet-openapi.yaml"))
    operations = index_operations(spec_dict)

    with open(pkg_root / "mcp-tools.yaml", encoding="utf-8") as fh:
        curation = yaml.safe_load(fh)["tools"]

    http_client = httpx.AsyncClient(base_url=api_url, timeout=30.0)
    mcp = build_server(
        operations=operations,
        curation=curation,
        auth_ctx=auth_ctx,
        http_client=http_client,
        allow_writes=allow_writes,
    )

    _log.info(
        "hatchet-mcp ready · tenant=%s · api=%s · writes=%s",
        tenant_id,
        api_url,
        "on" if allow_writes else "off",
    )

    asyncio.run(_serve(mcp, http_client))


async def _serve(mcp: FastMCP, http_client: httpx.AsyncClient) -> None:
    """Run the MCP stdio loop, then close the HTTP client cleanly."""
    try:
        await mcp.run_async()
    finally:
        await http_client.aclose()
```

- [ ] **Step 2: Write `hatchet_mcp/__main__.py`**

```python
from .server import main

if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Smoke-check the import graph**

Run: `python -c "from hatchet_mcp import server; print(server.main)"`
Expected: prints `<function main at 0x...>` with no import errors.

- [ ] **Step 4: Smoke-check the entry point fails gracefully without a token**

Run: `unset HATCHET_API_TOKEN; python -m hatchet_mcp; echo "exit=$?"`
Expected:
```
error: HATCHET_API_TOKEN env var is required. ...
exit=2
```

- [ ] **Step 5: Append `main()` unit tests to `tests/test_server.py`**

These two tests give main() actual coverage so the 90% gate holds.

First, add `import jwt` to the imports block at the top of `tests/test_server.py` (alongside the existing `import httpx`, `import pytest`, `from hatchet_mcp import server`). Then append:

```python
def test_main_runs_through_to_asyncio_run(monkeypatch):
    """Happy path: env → JWT decode → file loads → build_server → asyncio.run."""
    token = jwt.encode({"sub": "tenant-xyz", "exp": 9999999999}, "x", algorithm="HS256")
    monkeypatch.setenv("HATCHET_API_TOKEN", token)
    monkeypatch.setenv("HATCHET_API_URL", "https://example.test")
    monkeypatch.delenv("HATCHET_TENANT_ID", raising=False)
    monkeypatch.delenv("HATCHET_MCP_ALLOW_WRITES", raising=False)

    captured = {"ran": False}

    def fake_run(coro):
        captured["ran"] = True
        coro.close()  # avoid "coroutine was never awaited" warning

    monkeypatch.setattr("asyncio.run", fake_run)

    server.main()  # should not raise

    assert captured["ran"], "main() did not reach asyncio.run"


def test_main_exits_when_token_missing(monkeypatch, capsys):
    monkeypatch.delenv("HATCHET_API_TOKEN", raising=False)
    with pytest.raises(SystemExit) as ei:
        server.main()
    assert ei.value.code == 2
    err = capsys.readouterr().err
    assert "HATCHET_API_TOKEN" in err
```

These tests depend on `hatchet_mcp/hatchet-openapi.yaml` and `hatchet_mcp/mcp-tools.yaml` being present — which they are after Task 2 + Task 3. If you're running tasks out of order, defer this test until those files exist.

- [ ] **Step 6: Run the full server test file**

Run: `pytest tests/test_server.py -v`
Expected: all build_server tests + 2 new main() tests pass (9 passed total so far; Task 11 adds 1 more, Task 13 verifies the coverage gate).

- [ ] **Step 7: Commit**

```bash
git add hatchet_mcp/server.py hatchet_mcp/__main__.py tests/test_server.py
git commit -m "feat(server): main() entry point with env loading + lifecycle + unit tests"
```

---

## Task 11: stdout discipline test (in `test_server.py`)

Adds the assertion that `build_server` + a fake tool call emits **zero bytes** on stdout. This is the safeguard for the stdio JSON-RPC protocol.

**Files:**
- Modify: `tests/test_server.py` (append the test)

- [ ] **Step 1: Add imports + append the test to `tests/test_server.py`**

Add to the top of `tests/test_server.py` (alongside existing imports):

```python
import io
from contextlib import redirect_stdout

import respx

from hatchet_mcp.handler import call_operation
```

Then append:

```python
async def test_stdout_stays_empty_during_build_and_handler_call(
    operations_index, synthetic_curation, auth_ctx
):
    """The MCP protocol owns stdout. Nothing else may write to it.

    This test captures stdout during build_server + a tool invocation and
    asserts it is empty. If anything we import sneaks a print()/sys.stdout.write,
    this test breaks before users hit a corrupted JSON-RPC stream in prod.
    """
    buf = io.StringIO()
    with redirect_stdout(buf):
        async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
            mcp = server.build_server(
                operations=operations_index,
                curation=synthetic_curation,
                auth_ctx=auth_ctx,
                http_client=http,
                allow_writes=True,
            )
            assert mcp is not None
            op_meta = operations_index["thingList"]
            with respx.mock(base_url="https://hatchet.test") as r:
                r.get("/api/v1/things").respond(200, json={"ok": True})
                await call_operation(op_meta, {}, {}, http, auth_ctx)

    assert buf.getvalue() == "", (
        f"Something wrote to stdout during build/call: {buf.getvalue()!r}. "
        "Anything on stdout corrupts the MCP JSON-RPC protocol."
    )
```

- [ ] **Step 2: Run the test, confirm it passes**

Run: `pytest tests/test_server.py::test_stdout_stays_empty_during_build_and_handler_call -v`
Expected: 1 passed.

If it fails, the captured stdout reveals which import emitted output. Common culprits: a module that prints a banner on import. Suppress or redirect to stderr.

- [ ] **Step 3: Commit**

```bash
git add tests/test_server.py
git commit -m "test(server): assert stdout stays empty during build + handler call"
```

---

## Task 12: `test_spec_drift.py` — committed-files cross-check

This test runs against the **real** committed `hatchet-openapi.yaml` and `mcp-tools.yaml`. It catches drift in CI before users hit a runtime startup failure.

**Files:**
- Create: `tests/test_spec_drift.py`

- [ ] **Step 1: Write the test**

```python
"""Cross-check the committed mcp-tools.yaml against the committed spec.

Runs against real files (no fixtures) so a fresh-fetched spec that renames
operationIds breaks CI before it breaks a user's startup.
"""
from pathlib import Path

import yaml

from hatchet_mcp.server import _validate_curation
from hatchet_mcp.spec import index_operations, load_spec


import hatchet_mcp

PKG_ROOT = Path(hatchet_mcp.__file__).resolve().parent


def test_curation_matches_committed_spec():
    spec_path = PKG_ROOT / "hatchet-openapi.yaml"
    curation_path = PKG_ROOT / "mcp-tools.yaml"

    assert spec_path.exists(), (
        f"Missing {spec_path}. Run ./scripts/fetch-spec.sh main."
    )
    assert curation_path.exists(), f"Missing {curation_path}."

    spec_dict = load_spec(str(spec_path))
    operations = index_operations(spec_dict)
    curation = yaml.safe_load(curation_path.read_text())["tools"]

    # Raises RuntimeError listing offending entries if anything drifts.
    _validate_curation(operations, curation)


def test_every_curated_op_has_json_body_or_none():
    """v1 doesn't support multipart/form-encoded bodies; assert none slipped in."""
    spec_path = PKG_ROOT / "hatchet-openapi.yaml"
    curation_path = PKG_ROOT / "mcp-tools.yaml"
    spec_dict = load_spec(str(spec_path))
    operations = index_operations(spec_dict)
    curation = yaml.safe_load(curation_path.read_text())["tools"]

    bad: list[tuple[str, list[str]]] = []
    for entry in curation:
        _, _, op = operations[entry["operationId"]]
        body = op.get("requestBody")
        if not isinstance(body, dict):
            continue
        content_types = list((body.get("content") or {}).keys())
        if content_types and "application/json" not in content_types:
            bad.append((entry["operationId"], content_types))

    assert not bad, (
        f"v1 only handles application/json bodies; offenders: {bad}. "
        "Remove these from mcp-tools.yaml until v1 grows multipart support."
    )
```

- [ ] **Step 2: Run the test**

Run: `pytest tests/test_spec_drift.py -v`
Expected: 2 passed (assumes Task 2 + Task 3 left the curation in sync with the fetched spec).

If `test_curation_matches_committed_spec` fails with "operationIds not found", inspect the bundled spec and update `mcp-tools.yaml` to use the real op IDs. If `test_every_curated_op_has_json_body_or_none` fails, remove the offending entries from curation.

- [ ] **Step 3: Commit**

```bash
git add tests/test_spec_drift.py
git commit -m "test: drift check between committed spec and curation"
```

---

## Task 13: Verify coverage threshold

After Tasks 4–12, the full unit suite should hit the 90% line-coverage gate.

**Files:** none.

- [ ] **Step 1: Run the full unit suite with coverage**

Run:
```bash
pytest --cov=hatchet_mcp --cov-fail-under=90 --cov-report=term-missing tests/ --ignore=tests/integration
```
Expected: all tests pass, coverage ≥ 90%, no `--cov-fail-under` failure.

If coverage is below 90%, the `term-missing` report identifies uncovered lines. Add targeted tests in the relevant `tests/test_<module>.py`.

Lines that are intentionally hard to cover (the `sys.exit(2)` branch in `main()`, the `if __name__ == "__main__"` block, the FastMCP-decorator fallback in `_add_tool`) can be marked with `# pragma: no cover` if absolutely necessary. Prefer real tests where reasonable.

- [ ] **Step 2: Commit any added tests (no commit if none added)**

```bash
git add tests/
git commit -m "test: tighten coverage to satisfy 90% gate"  # only if tests added
```

---

## Task 14: `.env.example`

**Files:**
- Create: `.env.example`

- [ ] **Step 1: Write `.env.example`**

```bash
# Hatchet API bearer token. Required.
# Get from: https://app.hatchet.run > Settings > API Tokens
HATCHET_API_TOKEN=

# Hatchet API base URL.
# Default: https://app.hatchet.run (Hatchet Cloud)
# Self-hosted example: http://localhost:8080
HATCHET_API_URL=https://app.hatchet.run

# Tenant ID fallback. Only needed if your token's `sub` claim isn't the
# tenant ID. The server reads `sub` from the JWT first.
# HATCHET_TENANT_ID=

# Set to "true" to register write tools (trigger_workflow, cancel_run, replay_run).
# Default off — reads-only is safer for first-run.
HATCHET_MCP_ALLOW_WRITES=false

# Logging level for the server. Goes to stderr, never stdout (stdout is the
# MCP JSON-RPC channel).
HATCHET_LOG_LEVEL=INFO
```

- [ ] **Step 2: Commit**

```bash
git add .env.example
git commit -m "docs: add .env.example with all supported env vars"
```

---

## Task 15: `README.md`

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write `README.md`**

````markdown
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

## Try it

In a Claude Code session:

- "What Hatchet workflows are available?" → `list_workflows`
- "Show me the 5 most recent workflow runs." → `list_runs`
- (with writes enabled) "Trigger TestWorkflow with input `{name: 'world'}`." → `trigger_workflow`

## Adding a tool

Tools are declared in `hatchet_mcp/mcp-tools.yaml`:

```yaml
- operationId: someHatchetOperationId
  mcp_name: my_tool
  description: |
    What the tool does, written for an LLM picking it from a list.
  derived_params:
    tenant: ${AUTH_TENANT_ID}   # path params injected from auth context
  defaults:
    limit: 50                   # JSON Schema defaults
  response_fields:              # project only these fields out of the response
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

`test_spec_drift.py` will catch any operationId renames before they hit users.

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
````

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: README with install, configure, register, contribute"
```

---

## Task 16: `CONTRIBUTING.md`

**Files:**
- Create: `CONTRIBUTING.md`

- [ ] **Step 1: Write `CONTRIBUTING.md`**

```markdown
# Contributing to hatchet-mcp

Thanks for considering a contribution. This project stays small on purpose — see [the spec](docs/superpowers/specs/2026-05-27-hatchet-mcp-design.md) for the philosophy.

## Setup

```bash
git clone https://github.com/sasha-id/hatchet-mcp.git
cd hatchet-mcp
pip install -e ".[dev]"
./scripts/fetch-spec.sh main
pytest
```

## Adding or changing a tool

The exposed tool surface lives in `hatchet_mcp/mcp-tools.yaml`. Most contributions are edits to that file:

1. Find the OpenAPI `operationId` you want to expose (search `hatchet_mcp/hatchet-openapi.yaml`)
2. Add an entry under `tools:` following the schema in the design doc
3. Run `pytest tests/test_spec_drift.py` to confirm the new operationId resolves
4. Add the tool to the README's example list if it's user-facing
5. Open a PR

If you need to add a new sentinel for `derived_params` (e.g., `${AUTH_USER_ID}`), wire it into both `server._KNOWN_SENTINELS` and `handler._resolve_sentinel`, and add a unit test.

## Code style

- `ruff check .` must be clean
- All public functions need type hints
- No comments unless the WHY is non-obvious (well-named identifiers > prose)
- Tests live alongside the code they exercise, mirroring the `hatchet_mcp/` layout under `tests/`

## Test discipline

- Coverage gate is **90%** (`pytest --cov-fail-under=90`)
- Add a test for every behavior change
- Unit tests must not require network access; use `respx` to mock HTTP
- Integration tests (against real Hatchet) live in `tests/integration/` and only run when `HATCHET_INTEGRATION_TEST=1`

## Spec updates

To bump the bundled Hatchet OpenAPI spec:

```bash
./scripts/fetch-spec.sh <hatchet-sha-or-tag>
pytest tests/test_spec_drift.py  # fails if any curated op was renamed
git add hatchet_mcp/hatchet-openapi.yaml
git commit -m "chore: bump Hatchet OpenAPI spec to <sha>"
```

## Commit style

Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`, `ci:`). One change per commit; small commits are easier to review.
```

- [ ] **Step 2: Commit**

```bash
git add CONTRIBUTING.md
git commit -m "docs: CONTRIBUTING with setup, style, and test guidance"
```

---

## Task 17: `.github/workflows/ci.yml`

**Files:**
- Create: `.github/workflows/ci.yml`

- [ ] **Step 1: Write the CI workflow**

```yaml
name: CI

on:
  push:
    branches: [main, master]
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        python: ["3.11", "3.12", "3.13"]

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}
          cache: pip

      - name: Install
        run: pip install -e ".[dev]"

      - name: Lint (ruff)
        run: ruff check .

      - name: Test with coverage
        run: pytest --cov=hatchet_mcp --cov-fail-under=90 --cov-report=term-missing tests/ --ignore=tests/integration
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/ci.yml
git commit -m "ci: lint + test with coverage gate across py3.11-3.13"
```

---

## Task 18: `.github/workflows/integration.yml`

**Files:**
- Create: `.github/workflows/integration.yml`

- [ ] **Step 1: Write the integration workflow**

```yaml
name: Integration

on:
  schedule:
    - cron: "0 6 * * *"
  workflow_dispatch:

jobs:
  integration:
    runs-on: ubuntu-latest
    if: ${{ secrets.HATCHET_TEST_TOKEN != '' }}
    env:
      HATCHET_API_TOKEN: ${{ secrets.HATCHET_TEST_TOKEN }}
      HATCHET_API_URL: ${{ secrets.HATCHET_TEST_URL || 'https://app.hatchet.run' }}
      HATCHET_INTEGRATION_TEST: "1"

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip

      - run: pip install -e ".[dev]"

      - run: pytest tests/integration/ -v
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/integration.yml
git commit -m "ci: nightly integration workflow gated on HATCHET_TEST_TOKEN secret"
```

---

## Task 19: Integration test scaffold

**Files:**
- Create: `tests/integration/__init__.py` (empty)
- Create: `tests/integration/test_real_hatchet.py`

- [ ] **Step 1: Create empty package marker**

```bash
mkdir -p tests/integration
: > tests/integration/__init__.py
```

- [ ] **Step 2: Write the integration test**

```python
"""Integration tests against a real Hatchet instance.

Skipped by default. Run with HATCHET_INTEGRATION_TEST=1 and a valid
HATCHET_API_TOKEN to exercise the live API.
"""
import os
from pathlib import Path

import httpx
import pytest
import yaml

import hatchet_mcp
from hatchet_mcp.auth import get_tenant_id
from hatchet_mcp.handler import call_operation
from hatchet_mcp.spec import index_operations, load_spec


pytestmark = pytest.mark.skipif(
    not os.getenv("HATCHET_INTEGRATION_TEST"),
    reason="opt-in via HATCHET_INTEGRATION_TEST=1",
)


PKG_ROOT = Path(hatchet_mcp.__file__).resolve().parent


@pytest.fixture(scope="module")
def operations():
    return index_operations(load_spec(str(PKG_ROOT / "hatchet-openapi.yaml")))


@pytest.fixture(scope="module")
def curation():
    return yaml.safe_load((PKG_ROOT / "mcp-tools.yaml").read_text())["tools"]


@pytest.fixture(scope="module")
def auth_ctx():
    token = os.environ["HATCHET_API_TOKEN"]
    tenant_id = get_tenant_id(token, os.environ.get("HATCHET_TENANT_ID"))
    return {"token": token, "tenant_id": tenant_id}


@pytest.fixture
async def http(auth_ctx):
    url = os.environ.get("HATCHET_API_URL", "https://app.hatchet.run").rstrip("/")
    async with httpx.AsyncClient(base_url=url, timeout=30.0) as client:
        yield client


async def test_list_workflows_against_real_hatchet(operations, curation, auth_ctx, http):
    entry = next(e for e in curation if e["mcp_name"] == "list_workflows")
    op_meta = operations[entry["operationId"]]
    result = await call_operation(op_meta, entry, {}, http, auth_ctx)
    # Real Hatchet returns either {"rows": [...]} or a list/dict shape; we
    # just assert no error envelope was returned.
    assert "status" not in result or result.get("status", 200) < 400, result


async def test_list_runs_against_real_hatchet(operations, curation, auth_ctx, http):
    entry = next(e for e in curation if e["mcp_name"] == "list_runs")
    op_meta = operations[entry["operationId"]]
    result = await call_operation(op_meta, entry, {"limit": 5}, http, auth_ctx)
    assert "status" not in result or result.get("status", 200) < 400, result
```

- [ ] **Step 3: Confirm the test is skipped by default**

Run: `pytest tests/integration/ -v`
Expected: `2 skipped` (because `HATCHET_INTEGRATION_TEST` is unset).

- [ ] **Step 4: Commit**

```bash
git add tests/integration/__init__.py tests/integration/test_real_hatchet.py
git commit -m "test(integration): real-Hatchet smoke tests gated on env"
```

---

## Task 20: Manual smoke verification

End-to-end check that what we built actually works as a Claude Code MCP server.

**Files:** none (manual checks).

- [ ] **Step 1: Verify the CLI starts cleanly**

```bash
export HATCHET_API_TOKEN="<a real token>"
python -m hatchet_mcp < /dev/null > /tmp/out 2> /tmp/err
echo "stdout bytes: $(wc -c < /tmp/out)"   # expect 0
head /tmp/err                                # expect "ready" log
```
Expected: stdout empty, stderr shows the "hatchet-mcp ready" log line. The process exits because `</dev/null` closes the input stream.

- [ ] **Step 2: Register with Claude Code**

```bash
claude mcp add hatchet stdio -- python -m hatchet_mcp
claude mcp list
```
Expected: `hatchet` appears, status healthy.

- [ ] **Step 3: Drive the read tools**

In a Claude Code session:

```
What Hatchet workflows are available?
```

Expected: Claude calls `list_workflows`; returns a list of workflows for your tenant.

```
List the 5 most recent workflow runs.
```

Expected: Claude calls `list_runs` with `limit=5`; returns runs.

- [ ] **Step 4: Drive the write tools (with writes enabled)**

```bash
claude mcp remove hatchet
HATCHET_MCP_ALLOW_WRITES=true claude mcp add hatchet stdio -- python -m hatchet_mcp
```

In a Claude Code session:

```
Trigger the test workflow with input {name: 'world'}.
```

Expected: Claude calls `trigger_workflow`; a new run appears in the Hatchet dashboard.

- [ ] **Step 5: Drive the diagnostic tools**

In a Claude Code session, after a known failed run:

```
Why did run <run_id> fail?
```

Expected: Claude calls `get_run`, `get_run_logs`, and `get_run_events` to piece together the failure.

- [ ] **Step 6: Confirm writes hidden when env unset**

```bash
claude mcp remove hatchet
claude mcp add hatchet stdio -- python -m hatchet_mcp   # writes default off
```

In a Claude Code session:

```
What Hatchet tools do you have access to?
```

Expected: `trigger_workflow`, `cancel_run`, `replay_run` are absent from the list.

- [ ] **Step 7: Confirm drift detection works**

Edit `mcp-tools.yaml`, add an entry with `operationId: doesNotExist`. Restart the server.

```bash
python -m hatchet_mcp 2>&1 | head -10
```

Expected: an error message listing `doesNotExist` and pointing at `scripts/fetch-spec.sh`. Server exits non-zero.

Revert the change before continuing.

- [ ] **Step 8: Confirm the contribution flow works**

Add a new entry to `mcp-tools.yaml` (e.g., `eventList` → `list_events`) without touching any Python. Restart. Verify the new tool appears in `tools/list` via Claude Code.

If it does: zero-Python-change contribution flow confirmed. Revert if desired, or commit if it's a real addition.

- [ ] **Step 9: Tag v0.1.0**

```bash
git tag -a v0.1.0 -m "Initial release: curated Hatchet MCP server"
git push --tags
```

(Skip if not ready to release.)

- [ ] **Step 10: Commit any fixes the smoke surfaced**

If any of Steps 1–9 revealed bugs, commit each fix as its own conventional commit (`fix: <symptom>`). If no fixes were needed, skip this step.

---

## Done criteria (mirrors spec acceptance criteria)

1. ✅ `python -m hatchet_mcp` starts and writes nothing to stdout with `HATCHET_API_TOKEN` set — Task 20 step 1
2. ✅ `claude mcp add hatchet stdio -- python -m hatchet_mcp` succeeds — Task 20 step 2
3. ✅ `claude mcp list` shows hatchet healthy — Task 20 step 2
4. ✅ "list my Hatchet workflows" → `list_workflows` returns real data — Task 20 step 3
5. ✅ With writes on, `trigger_workflow` creates a real run — Task 20 step 4
6. ✅ With writes unset, write tools absent from `tools/list` — Task 20 step 6
7. ✅ New `mcp-tools.yaml` entry + restart → new tool with zero Python changes — Task 20 step 8
8. ✅ Misspelled `operationId` → startup fails with clear error — Task 20 step 7
9. ✅ CI passes (`ruff` + `pytest --cov-fail-under=90`) — Task 13 + Task 17
10. ✅ stdout discipline test green — Task 11
11. ✅ Drift test green — Task 12
