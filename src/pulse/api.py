"""Read-only HTTP API over pulse readings."""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.openapi.docs import get_redoc_html
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from pulse.config import CITIES, Settings

app = FastAPI(
    title="pulse",
    version="0.4.0",
    description="Weather readings for a handful of cities.",
    redoc_url=None,
)


@app.get("/redoc", include_in_schema=False)
def redoc() -> HTMLResponse:
    return get_redoc_html(
        openapi_url="/openapi.json",
        title="pulse - ReDoc",
        redoc_js_url="https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js",
    )

settings = Settings.from_env()


class ReadingOut(BaseModel):
    """The public contract. Change this on purpose, never by accident."""
    ingested_at: str = Field(description="When the reading was ingested, as an ISO-8601 timestamp", examples=["2026-12-02T02:00:00+00:00"])
    city: str = Field(description="City id, lowercase", examples=["toronto"])
    temp_c: float = Field(description="Temperature in °C", examples=[-3.5])
    wind_kmh: float = Field(description="Wind speed in km/h", examples=[12.0])


def tail_lines(path: Path, n: int, block: int = 4096) -> list[str]:
    """Last n lines, oldest first, reading backwards from the end."""
    with path.open("rb") as f:
        pos = f.seek(0, 2)
        buf = b""
        while pos > 0 and buf.count(b"\n") <= n:
            step = min(block, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
    return [line.decode() for line in buf.split(b"\n") if line][-n:]


def last_line(path: Path, block: int = 4096) -> str | None:
    lines = tail_lines(path, 1, block)
    return lines[0] if lines else None


def load(city: str, limit: int) -> list[ReadingOut]:
    path = settings.city_path(city)
    if not path.exists():
        return []
    return [ReadingOut(**json.loads(line)) for line in tail_lines(path, limit)]


def require_city(city: str) -> None:
    if city not in CITIES:
        raise HTTPException(status_code=404, detail=f"unknown city {city!r}")


@app.get(
    "/cities",
    tags=["cities"],
    summary="List known cities",
    description="City ids the API will accept, lowercase.",
)
def list_cities() -> list[str]:
    return sorted(CITIES)


@app.get(
    "/cities/{city}/readings",
    tags=["readings"],
    summary="List readings for one city",
    description="Newest first. Use limit to cap how many come back.",
    responses={404: {"description": "Unknown city"}},
)
def readings(city: str, limit: Annotated[int, Query(ge=1, le=500)] = 10) -> list[ReadingOut]:
    require_city(city)
    return load(city, limit)[::-1]  # newest first


@app.get(
    "/cities/{city}/readings/latest",
    tags=["readings"],
    summary="Latest reading for one city",
    description="The most recently ingested reading for this city.",
    responses={404: {"description": "Unknown city, or no readings yet"}},
)
def latest(city: str) -> ReadingOut:
    require_city(city)
    rows = load(city, 1)
    if not rows:
        raise HTTPException(status_code=404, detail=f"no readings yet for {city}")
    return rows[-1]


@app.get("/health/live", tags=["health"], summary="Is the process up?")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get(
    "/health/ready",
    tags=["health"],
    summary="Is the data fresh enough to serve?",
    responses={503: {"description": "No data yet, or data is stale"}},
)
def ready() -> JSONResponse:
    stamps = []
    for city in settings.cities:
        path = settings.city_path(city)
        line = last_line(path) if path.exists() else None
        if line:
            stamps.append(datetime.fromisoformat(json.loads(line)["ingested_at"]))
    if not stamps:
        return JSONResponse(status_code=503, content={"status": "no_data"})
    age_s = (datetime.now(timezone.utc) - max(stamps)).total_seconds()
    max_age_s = settings.interval * 3
    body = {"status": "ok" if age_s <= max_age_s else "stale",
            "newest_reading_age_s": round(age_s), "max_age_s": max_age_s}
    return JSONResponse(status_code=200 if age_s <= max_age_s else 503, content=body)
