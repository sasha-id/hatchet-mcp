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

    schema: dict[str, Any] = {"type": "object", "properties": properties, "required": required}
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
