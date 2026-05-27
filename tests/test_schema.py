from hatchet_mcp import schema


def _op(synthetic_spec, op_id):
    """Helper: pull an op object out of the synthetic spec by operationId."""
    for path_item in synthetic_spec["paths"].values():
        for _method, op in path_item.items():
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
