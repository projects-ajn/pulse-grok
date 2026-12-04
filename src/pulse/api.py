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


def load(city: str) -> list[ReadingOut]:
    path = Path(settings.out)
    if not path.exists():
        return []
    rows: list[ReadingOut] = []
    with path.open() as f:
        for line in f:
            row = json.loads(line)
            if row.get("city") == city:  # lines from before Lesson 7 have no city, so they're skipped
                rows.append(ReadingOut(**row))
    return rows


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
    return load(city)[-limit:][::-1]  # newest first


@app.get(
    "/cities/{city}/readings/latest",
    tags=["readings"],
    summary="Latest reading for one city",
    description="The most recently ingested reading for this city.",
    responses={404: {"description": "Unknown city, or no readings yet"}},
)
def latest(city: str) -> ReadingOut:
    require_city(city)
    rows = load(city)
    if not rows:
        raise HTTPException(status_code=404, detail=f"no readings yet for {city}")
    return rows[-1]


@app.get("/health/live", tags=["health"], summary="Is the process up?")
def live() -> dict[str, str]:
    return {"status": "ok"}


def last_line(path: Path, block: int = 4096) -> str | None:
    """Read backwards from the end in small chunks until one full line is found."""
    with path.open("rb") as f:
        pos = f.seek(0, 2)          # jump to the end; returns the file size
        buf = b""
        while pos > 0:
            step = min(block, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
            lines = buf.rstrip(b"\n").split(b"\n")
            if len(lines) > 1 or pos == 0:
                return lines[-1].decode() or None
    return None


@app.get(
    "/health/ready",
    tags=["health"],
    summary="Is the data fresh enough to serve?",
    responses={503: {"description": "No data yet, or data is stale"}},
)
def ready() -> JSONResponse:
    path = Path(settings.out)
    line = last_line(path) if path.exists() else None
    if not line:
        return JSONResponse(status_code=503, content={"status": "no_data"})
    ts = json.loads(line)["ingested_at"]
    age_s = (datetime.now(timezone.utc) - datetime.fromisoformat(ts)).total_seconds()
    max_age_s = settings.interval * 3
    body = {"status": "ok" if age_s <= max_age_s else "stale",
            "newest_reading_age_s": round(age_s), "max_age_s": max_age_s}
    return JSONResponse(status_code=200 if age_s <= max_age_s else 503, content=body)
