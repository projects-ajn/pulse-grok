import httpx
import pytest

from pulse.ingest import classify, fetch
from pulse.models import SchemaError

REQ = httpx.Request("GET", "https://api.test/weather")

def status_error(code: int) -> httpx.HTTPStatusError:
    return httpx.HTTPStatusError("boom", request=REQ, response=httpx.Response(code, request=REQ))

@pytest.mark.parametrize("exc, expected", [
    (httpx.ConnectError("[Errno -2] Name or service not known"), "dns"),
    (httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"), "tls"),
    (httpx.ConnectTimeout("timed out"), "tcp_timeout"),
    (httpx.ConnectError("[Errno 111] Connection refused"), "tcp_refused"),
    (status_error(503), "http_503"),
    (SchemaError("missing field"), "schema"),
])
def test_classify(exc, expected):
    assert classify(exc) == expected

def fake_client(status: int, body: dict) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=body)
    return httpx.Client(transport=httpx.MockTransport(handler))

def test_fetch_happy_path():
    row = fetch(fake_client(200, {"current": {"temperature_2m": -3.5, "wind_speed_10m": 18.0, "time": "2026-12-09T02:30"}}), "https://api.test/weather")
    assert row.temp_c == -3.5
    assert row.wind_kmh == 18.0

def test_fetch_raises_on_503():
    with pytest.raises(httpx.HTTPStatusError) as info:
        fetch(fake_client(503, {}), "https://api.test/weather")
    assert classify(info.value) == "http_503"

def test_fetch_schema_change():
    with pytest.raises(SchemaError):
        fetch(fake_client(200, {"current": {"temp": -3.5}}), "https://api.test/weather")

def test_fetch_rejects_string_temperature():
    with pytest.raises(SchemaError):
        fetch(fake_client(200, {"current": {"temperature_2m": "n/a", "wind_speed_10m": 18.0}}),
              "https://api.test/weather")
