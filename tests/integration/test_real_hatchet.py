"""Integration tests against a real Hatchet instance.

Skipped by default. Run with HATCHET_INTEGRATION_TEST=1 and a valid
HATCHET_API_TOKEN to exercise the live API.
"""
import os
from datetime import datetime, timedelta, timezone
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
    # Real Hatchet returns {"rows": [...], "pagination": {...}}; the curation
    # projects each row by response_fields, so the result has shape {"rows": [...]}.
    assert isinstance(result, dict), result
    assert "status" not in result or result.get("status", 200) < 400, result


async def test_list_runs_against_real_hatchet(operations, curation, auth_ctx, http):
    entry = next(e for e in curation if e["mcp_name"] == "list_runs")
    op_meta = operations[entry["operationId"]]
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    result = await call_operation(
        op_meta, entry, {"limit": 5, "since": since}, http, auth_ctx
    )
    assert isinstance(result, dict), result
    assert "status" not in result or result.get("status", 200) < 400, result
