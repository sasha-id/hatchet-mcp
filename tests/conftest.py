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
