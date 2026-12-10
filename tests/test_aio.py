import asyncio

import httpx

from pulse.aio import fetch_all


def handler(request: httpx.Request) -> httpx.Response:
    if "latitude=45.5" in str(request.url):  # montreal is down
        return httpx.Response(503)
    return httpx.Response(200, json={"current": {"temperature_2m": -3.5, "wind_speed_10m": 18.0, "time": "2026-12-09T02:30"}})


def test_one_city_failing_does_not_sink_the_batch():
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await fetch_all(client, ("toronto", "montreal", "vancouver"))

    results = asyncio.run(go())
    assert [type(r).__name__ for r in results] == ["Reading", "HTTPStatusError", "Reading"]
    assert results[0].city == "toronto"
