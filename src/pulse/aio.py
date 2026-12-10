"""Fetch every city at once with one shared AsyncClient."""
import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from pulse.config import Settings, city_url
from pulse.ingest import classify
from pulse.log import setup
from pulse.models import Reading
from pulse.store import last_line

log = logging.getLogger("pulse.ingest")

TIMEOUT = httpx.Timeout(10, connect=3)


async def fetch_city(client: httpx.AsyncClient, city: str) -> Reading:
    resp = await client.get(city_url(city))
    resp.raise_for_status()
    return Reading.from_api(resp.json(), city=city)


async def fetch_all(
    client: httpx.AsyncClient, cities: tuple[str, ...]
) -> list[Reading | BaseException]:
    # return_exceptions=True: a failed city comes back as its exception instead of cancelling the rest
    return await asyncio.gather(*(fetch_city(client, c) for c in cities), return_exceptions=True)


def write_new(data_dir: str, readings: list[Reading], last_seen: dict[str, str]) -> int:
    """Append only observations we haven't written yet. Safe to call twice."""
    written = 0
    for r in readings:
        if last_seen.get(r.city) == r.observed_at:
            continue  # same observation as last time: already on disk
        with (Path(data_dir) / f"{r.city}.jsonl").open("a") as f:
            f.write(r.to_json() + "\n")
        last_seen[r.city] = r.observed_at  # remember it only AFTER writing it
        written += 1
    return written


def seed_last_seen(settings: Settings) -> dict[str, str]:
    """Rebuild last_seen from the newest line of each city file (replay the log)."""
    seen: dict[str, str] = {}
    for city in settings.cities:
        path = settings.city_path(city)
        line = last_line(path) if path.exists() else None
        if line:
            row = json.loads(line)
            if "observed_at" in row:  # rows from before Lesson 11 don't have it
                seen[city] = row["observed_at"]
    return seen


def beat(settings: Settings) -> None:
    """Record 'the loop ran and the source answered', separate from 'data changed'."""
    path = settings.heartbeat_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"beat_at": datetime.now(timezone.utc).isoformat()}))
    tmp.replace(path)  # swap in one step, so the API never reads a half-written file


async def run(settings: Settings) -> None:
    os.makedirs(settings.data_dir, exist_ok=True)
    last_seen = seed_last_seen(settings)  # rebuild memory before the first batch
    log.info("ingest_started", extra={"cities": list(settings.cities),
                                      "interval_s": settings.interval, "seeded": len(last_seen)})
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        while True:
            t0 = time.perf_counter()
            results = await fetch_all(client, settings.cities)
            readings: list[Reading] = []
            for city, r in zip(settings.cities, results):
                if isinstance(r, Reading):
                    readings.append(r)
                elif isinstance(r, Exception):
                    log.warning("fetch_failed", extra={"city": city, "layer": classify(r), "error": str(r)})
                else:
                    raise r
            new = write_new(settings.data_dir, readings, last_seen)
            log.info("batch_written", extra={"new": new, "skipped": len(readings) - new,
                                             "failed": len(results) - len(readings),
                                             "duration_ms": round((time.perf_counter() - t0) * 1000)})
            if readings:  # at least one city answered this round
                beat(settings)
            await asyncio.sleep(settings.interval)


async def compare(cities: tuple[str, ...]) -> None:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        await fetch_city(client, cities[0])  # warm up DNS/TCP/TLS so it's fair (Lesson 4)
        t0 = time.perf_counter()
        for c in cities:
            await fetch_city(client, c)
        t1 = time.perf_counter()
        await fetch_all(client, cities)
        t2 = time.perf_counter()
    print(f"one at a time: {t1 - t0:.2f}s   all at once: {t2 - t1:.2f}s")


def main() -> None:
    setup(os.environ.get("PULSE_LOG_LEVEL", "INFO"))
    settings = Settings.from_env()
    if sys.argv[1:] == ["compare"]:
        asyncio.run(compare(settings.cities))
    else:
        asyncio.run(run(settings))


if __name__ == "__main__":
    main()
