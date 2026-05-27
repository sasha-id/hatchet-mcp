import httpx

from hatchet_mcp import errors


def test_wraps_httpx_response_4xx_with_body():
    request = httpx.Request("GET", "https://example/api/x")
    response = httpx.Response(
        404, json={"message": "workflow run not found"}, request=request
    )
    result = errors.wrap_api_error(response)
    assert result["status"] == 404
    assert "404" in result["error"]
    assert "workflow run not found" in result["detail"]


def test_wraps_httpx_response_5xx_without_useful_body():
    request = httpx.Request("GET", "https://example/api/x")
    response = httpx.Response(500, text="<html>oops</html>", request=request)
    result = errors.wrap_api_error(response)
    assert result["status"] == 500
    assert "500" in result["error"]
    # Detail should not be empty even when body is non-JSON
    assert result["detail"]


def test_wraps_timeout_with_sentinel_zero_status():
    exc = httpx.ReadTimeout("read timed out")
    result = errors.wrap_api_error(exc)
    assert result["status"] == 0
    assert "Network" in result["error"] or "timed" in result["error"].lower()
    assert result["detail"] == "ReadTimeout"


def test_wraps_connection_error_with_sentinel_zero_status():
    exc = httpx.ConnectError("conn refused")
    result = errors.wrap_api_error(exc)
    assert result["status"] == 0
    assert result["detail"] == "ConnectError"


def test_wraps_unexpected_exception():
    exc = RuntimeError("something else")
    result = errors.wrap_api_error(exc)
    assert result["status"] == 0
    assert result["detail"] == "RuntimeError"
