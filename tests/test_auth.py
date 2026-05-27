import pytest

from hatchet_mcp import auth

from .conftest import _make_jwt


def test_get_tenant_id_from_jwt_sub_claim():
    token = _make_jwt({"sub": "tenant-abc", "exp": 9999999999})
    assert auth.get_tenant_id(token, env_fallback=None) == "tenant-abc"


def test_get_tenant_id_falls_back_to_env_when_sub_missing():
    token = _make_jwt({"exp": 9999999999})
    assert auth.get_tenant_id(token, env_fallback="env-tenant") == "env-tenant"


def test_get_tenant_id_falls_back_to_env_on_malformed_token():
    assert auth.get_tenant_id("not-a-jwt", env_fallback="env-tenant") == "env-tenant"


def test_get_tenant_id_raises_when_both_missing():
    token = _make_jwt({"exp": 9999999999})
    with pytest.raises(RuntimeError, match="tenant"):
        auth.get_tenant_id(token, env_fallback=None)


def test_get_tenant_id_raises_on_malformed_and_no_fallback():
    with pytest.raises(RuntimeError, match="tenant"):
        auth.get_tenant_id("not-a-jwt", env_fallback=None)


def test_auth_headers_returns_bearer():
    assert auth.auth_headers("my-token") == {"Authorization": "Bearer my-token"}
