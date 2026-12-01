"""Pull current Toronto weather and append it to a JSONL file."""
import json
import os
import time
import httpx
from datetime import datetime, timezone

URL = os.environ.get(
    "PULSE_URL",
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=43.65&longitude=-79.38&current=temperature_2m,wind_speed_10m",
)
OUT = os.environ.get("PULSE_OUT", "data/weather.jsonl")
INTERVAL = int(os.environ.get("PULSE_INTERVAL", "60"))


class SchemaError(Exception):
    """The API answered, but not in the shape we expect."""


def classify(exc: Exception) -> str:
    if isinstance(exc, SchemaError):
        return "schema"
    msg = str(exc)
    if isinstance(exc, httpx.ConnectTimeout):
        return "tcp_timeout"
    if "CERTIFICATE_VERIFY_FAILED" in msg or "SSL" in msg:
        return "tls"
    if "Name or service not known" in msg or "name resolution" in msg:
        return "dns"
    if isinstance(exc, httpx.ConnectError):
        return "tcp_refused"
    if isinstance(exc, httpx.HTTPStatusError):
        return f"http_{exc.response.status_code}"
    return type(exc).__name__


def fetch(client: httpx.Client) -> dict:
    resp = client.get(URL)
    resp.raise_for_status()
    payload = resp.json()
    try:
        temp_c = payload["current"]["temperature_2m"]
        wind_kmh = payload["current"]["wind_speed_10m"]
    except (KeyError, TypeError) as exc:
        raise SchemaError(f"missing field {exc}") from exc
    return {
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "temp_c": temp_c,
        "wind_kmh": wind_kmh,
    }

def main() -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    print(f"pulse ingest started, pid={os.getpid()}", flush=True)
    with httpx.Client(timeout=httpx.Timeout(10, connect=3)) as client:
        while True:
            try:
                row = fetch(client)
            except (httpx.HTTPError, SchemaError) as exc:
                print(f"fetch failed layer={classify(exc)} err={exc}", flush=True)
                time.sleep(INTERVAL)
                continue
            with open(OUT, "a") as f:
                f.write(json.dumps(row) + "\n")
            print(f"wrote {row}", flush=True)
            time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
