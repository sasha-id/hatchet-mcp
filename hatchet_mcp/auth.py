"""JWT tenant extraction and Authorization header builder."""
from __future__ import annotations

import jwt


def get_tenant_id(token: str, env_fallback: str | None) -> str:
    """Return the Hatchet tenant ID for a Bearer token.

    Decodes the JWT payload without signature verification (Hatchet itself
    verifies on the server). Reads the `sub` claim. Falls back to
    `env_fallback` if the claim is missing or the token is malformed.
    Raises RuntimeError if neither source yields a tenant ID.
    """
    sub: str | None = None
    try:
        payload = jwt.decode(token, options={"verify_signature": False})
        if isinstance(payload, dict):
            sub_val = payload.get("sub")
            if isinstance(sub_val, str) and sub_val:
                sub = sub_val
    except jwt.InvalidTokenError:
        sub = None

    if sub is not None:
        return sub
    if env_fallback:
        return env_fallback
    raise RuntimeError(
        "Could not resolve tenant ID: JWT `sub` claim missing/malformed and "
        "HATCHET_TENANT_ID env var unset. Set HATCHET_TENANT_ID or use a "
        "token whose `sub` claim is the tenant ID."
    )


def auth_headers(token: str) -> dict[str, str]:
    """Build the Authorization header dict for a Bearer token."""
    return {"Authorization": f"Bearer {token}"}
