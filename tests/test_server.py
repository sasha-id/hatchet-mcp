import io
from contextlib import redirect_stdout

import httpx
import jwt
import pytest
import respx

from hatchet_mcp import server
from hatchet_mcp.handler import call_operation


async def _registered_tool_names(mcp) -> set[str]:
    """Return the set of registered tool names from a FastMCP instance.

    Probes multiple FastMCP introspection APIs in priority order so the test
    survives FastMCP version drift:
      1. ``get_tools()`` async (FastMCP 2.x) — returns a dict {name: Tool}
      2. ``list_tools()`` async or sync — returns a list of Tool objects
      3. ``_tool_manager._tools`` dict (internal, last resort)
    """
    # FastMCP 2.x: get_tools() returns a coroutine that resolves to dict
    if hasattr(mcp, "get_tools"):
        result = mcp.get_tools()
        if hasattr(result, "__await__"):
            result = await result
        if isinstance(result, dict):
            return set(result.keys())
        # If it returned a list-like of Tool objects with .name
        return {t.name for t in result}

    # Older FastMCP: list_tools() returns a list of Tool-like objects
    if hasattr(mcp, "list_tools"):
        result = mcp.list_tools()
        if hasattr(result, "__await__"):
            result = await result
        # May be a result wrapper with .tools attribute
        if hasattr(result, "tools"):
            result = result.tools
        return {t.name for t in result}

    # Internal fallback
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


async def test_tool_invocation_through_fastmcp_drops_none_defaults(
    operations_index, synthetic_curation, auth_ctx
):
    """FastMCP/Pydantic binds every wrapper parameter, filling None for omitted
    optionals. The handler must drop those before sending the request, or
    Hatchet sees ?param=&otherparam= and 400s. This test exercises the FULL
    stack — Tool.run → wrapper → _handler → call_operation → httpx — to catch
    regressions that direct call_operation tests miss.

    We use the synthetic 'list_tenant_things' tool which has a single optional
    query param (since_hours) plus the derived 'tenant' path param. Calling
    tool.run({}) should NOT include since_hours=None on the wire.
    """
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        mcp = server.build_server(
            operations=operations_index,
            curation=synthetic_curation,
            auth_ctx=auth_ctx,
            http_client=http,
            allow_writes=False,
        )
        tools = await mcp.get_tools()
        tool = tools["list_tenant_things"]

        with respx.mock(base_url="https://hatchet.test") as r:
            route = r.get("/api/v1/tenants/tenant-xyz/things").respond(200, json={})
            await tool.run({})

            assert route.called
            sent_url = str(route.calls.last.request.url)
            assert "since_hours=" not in sent_url, (
                f"None-valued optional leaked onto the wire: {sent_url}"
            )


async def test_validate_curation_rejects_duplicate_mcp_names(
    operations_index, auth_ctx
):
    bad = [
        {"operationId": "thingList", "mcp_name": "same_name", "description": "a"},
        {"operationId": "tenantThingList", "mcp_name": "same_name",
         "description": "b", "derived_params": {"tenant": "${AUTH_TENANT_ID}"}},
    ]
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with pytest.raises(RuntimeError, match="duplicate"):
            server.build_server(
                operations=operations_index,
                curation=bad,
                auth_ctx=auth_ctx,
                http_client=http,
                allow_writes=False,
            )


def test_main_exits_when_token_not_jwt_and_no_tenant_fallback(monkeypatch, capsys):
    """Non-JWT tokens (e.g. opaque API keys) raise RuntimeError from get_tenant_id.
    main() must catch it and exit cleanly instead of dumping a traceback."""
    monkeypatch.setenv("HATCHET_API_TOKEN", "not-a-jwt-just-some-string")
    monkeypatch.delenv("HATCHET_TENANT_ID", raising=False)
    with pytest.raises(SystemExit) as ei:
        server.main()
    assert ei.value.code == 2
    err = capsys.readouterr().err
    assert "error:" in err
    assert "tenant" in err.lower()
