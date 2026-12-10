"""Time load() and ready() as the per-city files grow."""
import json, os, shutil, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ["PULSE_DATA_DIR"] = str(tmp)
from pulse import api  # import AFTER setting PULSE_DATA_DIR

CITIES = ["toronto", "montreal", "vancouver", "calgary", "halifax"]
now = datetime.now(timezone.utc).isoformat()
written = 0

def grow_to(n: int) -> None:
    global written
    files = {c: (tmp / f"{c}.jsonl").open("a") for c in CITIES}
    for i in range(written, n):
        c = CITIES[i % 5]
        files[c].write(json.dumps({"ingested_at": now, "city": c,
                                   "temp_c": -3.5, "wind_kmh": 12.0}) + "\n")
    for f in files.values():
        f.close()
    written = n

def best_ms(fn, reps: int = 3) -> float:
    best = float("inf")
    for _ in range(reps):
        t = time.perf_counter(); fn(); best = min(best, time.perf_counter() - t)
    return best * 1000

for n in (10_000, 100_000, 500_000):
    grow_to(n)
    print(f"{n:>9,} lines   load(): {best_ms(lambda: api.load('toronto', 10)):8.2f} ms"
          f"   ready(): {best_ms(api.ready):7.2f} ms")
shutil.rmtree(tmp)
