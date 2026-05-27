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
