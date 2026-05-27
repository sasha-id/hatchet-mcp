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
from fastmcp.tools.tool_manager import Tool

from .auth import get_tenant_id
from .handler import call_operation
from .schema import build_input_schema
from .spec import index_operations, load_spec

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
    - duplicate mcp_name → second registration silently replaces the first
    - sentinel value not recognized → request-time crash
    - derived_params key not a real path/query param → value is silently dropped
    - defaults key not a real arg name → LLM is shown a phantom parameter
    - response_list_at without response_fields → per-row projection is undefined

    All categories are collected and reported in a single RuntimeError so the
    contributor sees every offense in one pass instead of fixing-and-rerunning.
    """
    errors_seen: list[str] = []

    missing = sorted(
        {e["operationId"] for e in curation if e["operationId"] not in operations}
    )
    if missing:
        errors_seen.append(
            f"operationIds not found in spec: {missing}. "
            "Re-run scripts/fetch-spec.sh and adjust mcp-tools.yaml if Hatchet renamed them."
        )

    name_counts: dict[str, int] = {}
    for entry in curation:
        name_counts[entry["mcp_name"]] = name_counts.get(entry["mcp_name"], 0) + 1
    duplicates = sorted(n for n, c in name_counts.items() if c > 1)
    if duplicates:
        errors_seen.append(
            f"duplicate mcp_name values: {duplicates}. "
            "FastMCP would silently let the later entry shadow the earlier one."
        )

    unknown_sentinels: list[tuple[str, str]] = []
    bad_derived_keys: list[tuple[str, str]] = []
    bad_default_keys: list[tuple[str, str]] = []
    list_at_without_fields: list[str] = []

    for entry in curation:
        op_id = entry["operationId"]
        if op_id not in operations:
            continue  # already reported in `missing`
        _, _, op = operations[op_id]
        op_param_names = {
            p["name"]
            for p in (op.get("parameters") or [])
            if isinstance(p, dict) and "name" in p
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
        errors_seen.append(
            f"unknown derived_params sentinel(s): {unknown_sentinels}. "
            f"Supported: {sorted(_KNOWN_SENTINELS)}."
        )
    if bad_derived_keys:
        errors_seen.append(
            f"derived_params keys not in op path/query params: {bad_derived_keys}. "
            "derived_params only substitutes path or query parameters, not body fields."
        )
    if bad_default_keys:
        errors_seen.append(
            f"defaults keys not in op params or body schema: {bad_default_keys}. "
            "A default for a non-existent param would be shown to the LLM but silently dropped."
        )
    if list_at_without_fields:
        errors_seen.append(
            f"response_list_at without response_fields on: {list_at_without_fields}. "
            "response_list_at projects each row by response_fields; both must be set together."
        )

    if errors_seen:
        raise RuntimeError("mcp-tools.yaml validation failed:\n  - " + "\n  - ".join(errors_seen))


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

    FastMCP 2's ``add_tool(tool)`` accepts a ``Tool`` object built via
    ``Tool.from_function``. We synthesize a wrapper whose signature and
    ``__annotations__`` mirror the JSON Schema we built, so the derived tool
    schema matches what the LLM should see.
    """
    wrapper = _make_signed_wrapper(input_schema, handler)
    tool = Tool.from_function(wrapper, name=name, description=description)
    mcp.add_tool(tool)


def _make_signed_wrapper(input_schema: dict, handler: Any) -> Any:
    """Build an async wrapper whose signature mirrors input_schema.

    FastMCP 2.x derives the tool's input schema from the registered function's
    signature (via Pydantic), so we build a wrapper whose params line up 1:1
    with our schema. Both ``__signature__`` and ``__annotations__`` must be set:
    inspect uses ``__signature__``, Pydantic uses ``__annotations__``.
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
    annotations: dict[str, Any] = {"return": Any}

    for prop_name, prop in properties.items():
        annotation = type_map.get(prop.get("type", ""), Any)
        annotations[prop_name] = annotation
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
    wrapper.__annotations__ = annotations  # type: ignore[attr-defined]
    return wrapper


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

    try:
        tenant_id = get_tenant_id(token, env_tenant)
    except RuntimeError as exc:
        sys.stderr.write(f"error: {exc}\n")
        sys.exit(2)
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
