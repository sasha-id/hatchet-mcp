"""Wrap API failures into a structured envelope the LLM can reason about."""
from __future__ import annotations

import httpx


def wrap_api_error(exc_or_response: httpx.Response | Exception) -> dict:
    """Return a {error, status, detail} envelope.

    For HTTP responses: status is the real HTTP status code.
    For exceptions (timeout, network, unexpected): status is 0 (sentinel).
    """
    if isinstance(exc_or_response, httpx.Response):
        status = exc_or_response.status_code
        detail = _extract_detail(exc_or_response)
        return {
            "error": f"Hatchet API returned {status}",
            "status": status,
            "detail": detail,
        }

    exc = exc_or_response
    return {
        "error": f"Network error: {exc.__class__.__name__}",
        "status": 0,
        "detail": exc.__class__.__name__,
    }


def _extract_detail(response: httpx.Response) -> str:
    """Pull a short, useful string out of an error response body."""
    try:
        data = response.json()
    except ValueError:
        text = (response.text or "").strip()
        return text[:200] if text else response.reason_phrase or "no body"

    for key in ("message", "error", "detail", "description"):
        value = data.get(key) if isinstance(data, dict) else None
        if isinstance(value, str) and value:
            return value
    return str(data)[:200]
