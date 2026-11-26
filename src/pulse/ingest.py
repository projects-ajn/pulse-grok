"""Pull current Toronto weather and append it to a JSONL file."""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=43.65&longitude=-79.38&current=temperature_2m,wind_speed_10m"
)
OUT = os.environ.get("PULSE_OUT", "data/weather.jsonl")
INTERVAL = int(os.environ.get("PULSE_INTERVAL", "60"))


def fetch() -> dict:
    with urllib.request.urlopen(URL, timeout=10) as resp:
        payload = json.load(resp)
    return {
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "temp_c": payload["current"]["temperature_2m"],
        "wind_kmh": payload["current"]["wind_speed_10m"],
    }


def main() -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    print(f"pulse ingest started, pid={os.getpid()}", flush=True)
    while True:
        row = fetch()
        with open(OUT, "a") as f:
            f.write(json.dumps(row) + "\n")
        print(f"wrote {row}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
