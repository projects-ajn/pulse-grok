"""Pull current Toronto weather and append it to a JSONL file."""
import os
import time
import httpx

from pulse.config import Settings
from pulse.models import Reading, SchemaError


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


def fetch(client: httpx.Client, url: str) -> Reading:
    resp = client.get(url)
    resp.raise_for_status()
    return Reading.from_api(resp.json())


def main() -> None:
    settings = Settings.from_env()
    os.makedirs(os.path.dirname(settings.out), exist_ok=True)
    print(f"pulse ingest started, pid={os.getpid()}", flush=True)
    with httpx.Client(timeout=httpx.Timeout(10, connect=3)) as client:
        while True:
            try:
                row = fetch(client, settings.url)
            except (httpx.HTTPError, SchemaError) as exc:
                print(f"fetch failed layer={classify(exc)} err={exc}", flush=True)
                time.sleep(settings.interval)
                continue
            with open(settings.out, "a") as f:
                f.write(row.to_json() + "\n")
            print(f"wrote {row}", flush=True)
            time.sleep(settings.interval)


if __name__ == "__main__":
    main()
