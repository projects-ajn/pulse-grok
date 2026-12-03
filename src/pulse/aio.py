"""Fetch every city at once with one shared AsyncClient."""
import asyncio
import os
import sys
import time

import httpx

from pulse.config import Settings, city_url
from pulse.ingest import classify
from pulse.models import Reading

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


async def run(settings: Settings) -> None:
    os.makedirs(os.path.dirname(settings.out), exist_ok=True)
    print(f"pulse aio started, cities={','.join(settings.cities)}", flush=True)
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        while True:
            results = await fetch_all(client, settings.cities)
            with open(settings.out, "a") as f:
                for city, r in zip(settings.cities, results):
                    if isinstance(r, Reading):
                        f.write(r.to_json() + "\n")
                    elif isinstance(r, Exception):
                        print(f"fetch failed city={city} layer={classify(r)} err={r}", flush=True)
                    else:
                        raise r  # Ctrl+C or cancellation: never swallow these
            ok = sum(isinstance(r, Reading) for r in results)
            print(f"wrote {ok}/{len(results)} cities", flush=True)
            await asyncio.sleep(settings.interval)  # NOT time.sleep (see step 1)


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
    settings = Settings.from_env()
    if sys.argv[1:] == ["compare"]:
        asyncio.run(compare(settings.cities))
    else:
        asyncio.run(run(settings))


if __name__ == "__main__":
    main()
