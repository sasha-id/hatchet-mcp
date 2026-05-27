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
