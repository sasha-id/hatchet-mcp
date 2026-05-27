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

1. Find the OpenAPI `operationId` you want to expose (search `hatchet_mcp/hatchet-openapi.yaml`). Hatchet's IDs use kebab-case-with-colons (e.g. `workflow:list`) — quote them in YAML.
2. Add an entry under `tools:` following the schema in the design doc.
3. Run `pytest tests/test_spec_drift.py` to confirm the new operationId resolves and that all validation checks pass.
4. Add the tool to the README's example list if it's user-facing.
5. Open a PR.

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
