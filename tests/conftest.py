"""Shared fixtures for hatchet_mcp tests.

Imports are consolidated at the top. Later TDD tasks only append new
fixture definitions below — they do not re-import.
"""
import jwt
import pytest


def _make_jwt(payload: dict) -> str:
    """Encode an unsigned-looking JWT with the given payload. Decode happens
    with verify_signature=False so signature content is irrelevant."""
    return jwt.encode(payload, "irrelevant", algorithm="HS256")


@pytest.fixture
def synthetic_spec() -> dict:
    """Minimal OpenAPI spec exercising every shape build_input_schema handles."""
    return {
        "openapi": "3.1.0",
        "info": {"title": "synth", "version": "0"},
        "paths": {
            "/api/v1/things": {
                "get": {
                    "operationId": "thingList",
                    "summary": "List things",
                    "parameters": [
                        {
                            "name": "limit",
                            "in": "query",
                            "description": "Max things",
                            "schema": {"type": "integer", "default": 50},
                        },
                    ],
                    "responses": {"200": {"description": "ok"}},
                },
            },
            "/api/v1/tenants/{tenant}/things": {
                "get": {
                    "operationId": "tenantThingList",
                    "parameters": [
                        {
                            "name": "tenant",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                        },
                        {
                            "name": "since_hours",
                            "in": "query",
                            "schema": {"type": "integer"},
                        },
                    ],
                    "responses": {"200": {"description": "ok"}},
                },
            },
            "/api/v1/tenants/{tenant}/things/{thing_id}/cancel": {
                "post": {
                    "operationId": "thingCancel",
                    "parameters": [
                        {"name": "tenant", "in": "path", "required": True,
                         "schema": {"type": "string"}},
                        {"name": "thing_id", "in": "path", "required": True,
                         "schema": {"type": "string"}},
                    ],
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "reason": {
                                            "type": "string",
                                            "description": "Why cancel",
                                        },
                                    },
                                    "required": ["reason"],
                                },
                            },
                        },
                    },
                    "responses": {"200": {"description": "ok"}},
                },
            },
        },
    }


@pytest.fixture
def auth_ctx() -> dict:
    return {"token": "test-token", "tenant_id": "tenant-xyz"}


@pytest.fixture
def synthetic_curation() -> list[dict]:
    return [
        {
            "operationId": "thingList",
            "mcp_name": "list_things",
            "description": "List things.",
            "defaults": {"limit": 20},
        },
        {
            "operationId": "tenantThingList",
            "mcp_name": "list_tenant_things",
            "description": "List tenant things.",
            "derived_params": {"tenant": "${AUTH_TENANT_ID}"},
        },
        {
            "operationId": "thingCancel",
            "mcp_name": "cancel_thing",
            "description": "Cancel a thing.",
            "requires_write": True,
            "derived_params": {"tenant": "${AUTH_TENANT_ID}"},
        },
    ]


@pytest.fixture
def operations_index(synthetic_spec):
    from hatchet_mcp.spec import index_operations
    return index_operations(synthetic_spec)
