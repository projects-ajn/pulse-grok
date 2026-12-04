"""Time load() and ready() as the readings file grows."""
import json, os, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

tmp = Path(tempfile.mkdtemp()) / "weather.jsonl"
os.environ["PULSE_OUT"] = str(tmp)
from pulse import api  # import AFTER setting PULSE_OUT so settings picks it up

CITIES = ["toronto", "montreal", "vancouver", "calgary", "halifax"]
now = datetime.now(timezone.utc).isoformat()
written = 0

def grow_to(n: int) -> None:
    global written
    with tmp.open("a") as f:
        for i in range(written, n):
            f.write(json.dumps({"ingested_at": now, "city": CITIES[i % 5],
                                "temp_c": -3.5, "wind_kmh": 12.0}) + "\n")
    written = n

def best_ms(fn, reps: int = 3) -> float:
    best = float("inf")
    for _ in range(reps):
        t = time.perf_counter(); fn(); best = min(best, time.perf_counter() - t)
    return best * 1000

for n in (10_000, 100_000, 500_000):
    grow_to(n)
    print(f"{n:>9,} lines   load(): {best_ms(lambda: api.load('toronto')):8.1f} ms"
          f"   ready(): {best_ms(api.ready):7.2f} ms")
tmp.unlink()
