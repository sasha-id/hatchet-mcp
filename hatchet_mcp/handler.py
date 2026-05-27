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
        body = _build_body_for(op, args, method)
        headers = auth_headers(auth_ctx["token"])
    except RuntimeError:
        raise  # unknown sentinel etc. — fail loud at request time

    try:
        response = await http_client.request(
            method.upper(),
            path,
            params=query or None,
            json=body,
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
    `_sanitize`. None-valued args are dropped: FastMCP/Pydantic binds every
    parameter in the wrapper signature and fills `None` for omitted optionals,
    so without this check we'd ship `?offset=&statuses=&…` to Hatchet, which
    rejects them as malformed.
    """
    out: dict[str, Any] = {}
    for param in op.get("parameters") or []:
        if param.get("in") != "query":
            continue
        name = param.get("name")
        if not name:
            continue
        arg_key = _sanitize(name)
        if arg_key in args and args[arg_key] is not None:
            out[name] = args.pop(arg_key)
    return out


def _build_body_for(op: dict, args: dict, method: str) -> dict | None:
    """Return the JSON body dict for the request, or None if no body is appropriate.

    Returns None when (a) the method doesn't take a body, or (b) the op has no
    `application/json` requestBody. Returns an empty dict `{}` when the op
    declares a JSON body but the LLM provided no matching args — some Hatchet
    write endpoints (e.g. cancel/replay with optional filter) require an
    explicit empty JSON body for the wire to be a valid POST.
    """
    if method.lower() not in {"post", "put", "patch"}:
        return None
    body = op.get("requestBody")
    if not isinstance(body, dict):
        return None
    json_body = (body.get("content") or {}).get("application/json")
    if not isinstance(json_body, dict):
        return None
    return _build_body(op, args)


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
            if arg_key in args and args[arg_key] is not None:
                out[name] = args.pop(arg_key)
        return out

    # Free-form body — drain args into the body. Drop None values for the same
    # reason as _build_query: FastMCP binds every wrapper param with a default.
    out = {k: v for k, v in args.items() if v is not None}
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
