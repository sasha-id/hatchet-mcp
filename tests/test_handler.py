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


async def test_post_with_json_body_sends_empty_dict_when_no_args(auth_ctx):
    """A POST op that declares an application/json requestBody must send
    `{}` on the wire even when the LLM provides no body args — some Hatchet
    write endpoints (cancel/replay with no filter) require an explicit JSON body."""
    op = {
        "operationId": "cancelAll",
        "parameters": [],
        "requestBody": {
            "content": {"application/json": {"schema": {"type": "object"}}},
        },
    }
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            route = r.post("/api/v1/cancel-all", json={}).respond(200, json={"ok": True})
            await handler.call_operation(
                _op_meta("post", "/api/v1/cancel-all", op), {}, {}, http, auth_ctx,
            )
            assert route.called


async def test_post_without_requestBody_sends_no_body(auth_ctx):
    """A POST op with no requestBody in the spec must NOT send a JSON body
    (would set an unwanted Content-Type)."""
    op = {"operationId": "ping", "parameters": []}
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            route = r.post("/api/v1/ping").respond(200, json={"ok": True})
            await handler.call_operation(
                _op_meta("post", "/api/v1/ping", op), {}, {}, http, auth_ctx,
            )
            assert route.called
            # Verify no JSON body was sent
            assert route.calls.last.request.content == b""


async def test_post_body_built_from_declared_properties_excludes_none_and_unmatched(
    auth_ctx
):
    """When the body schema declares `properties`, only matching args ship — and
    None-valued matches are dropped (FastMCP fills None for omitted optionals).

    This covers the `if properties:` branch in _build_body, which the
    free-form-body tests above don't exercise. It's the path cancel_run and
    replay_run actually use in production."""
    op = {
        "operationId": "cancel",
        "parameters": [],
        "requestBody": {
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "externalIds": {"type": "array"},
                            "filter": {"type": "object"},
                        },
                    }
                }
            }
        },
    }
    async with httpx.AsyncClient(base_url="https://hatchet.test") as http:
        with respx.mock(base_url="https://hatchet.test") as r:
            # Body should contain ONLY externalIds: filter is None (omitted)
            # and untouched_extra is not in the schema's properties.
            route = r.post(
                "/api/v1/cancel", json={"externalIds": ["run-1"]}
            ).respond(200, json={"ok": True})
            await handler.call_operation(
                _op_meta("post", "/api/v1/cancel", op),
                {},
                {"externalIds": ["run-1"], "filter": None, "untouched_extra": "x"},
                http, auth_ctx,
            )
            assert route.called
