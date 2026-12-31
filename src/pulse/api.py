"""Read-only HTTP API over pulse readings."""
import json
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.openapi.docs import get_redoc_html
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from pulse import cache
from pulse.config import CITIES, Settings
from pulse.store import last_line, tail_lines  # keeps tests/test_last_line.py's "from pulse.api import last_line" working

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
    observed_at: str | None = Field(default=None, description="When the weather was measured (UTC); null on rows from before Lesson 11", examples=["2026-12-02T02:00"])
    age_s: int | None = Field(default=None, description="Seconds between the measurement and this response", examples=[240])


def as_utc(stamp: str) -> datetime:
    """Parse an ISO timestamp; one with no zone (like observed_at) is UTC."""
    at = datetime.fromisoformat(stamp)
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def to_reading(row: dict[str, Any]) -> ReadingOut:
    observed = row.get("observed_at")
    age = round((datetime.now(timezone.utc) - as_utc(observed)).total_seconds()) if observed else None
    return ReadingOut(**row, age_s=age)


def load(city: str, limit: int) -> list[ReadingOut]:
    path = settings.city_path(city)
    if not path.exists():
        return []
    return [to_reading(json.loads(line)) for line in tail_lines(path, limit)]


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
    description="The most recently ingested reading for this city. Pass min_observed_at (a timestamp you have already seen) to refuse anything older.",
    responses={
        404: {"description": "Unknown city, or no readings yet"},
        409: {"description": "This copy is older than min_observed_at"},
    },
)
def latest(city: str, response: Response, min_observed_at: str | None = None) -> ReadingOut:
    require_city(city)
    cached, status = cache.get_latest(city)
    if cached is not None:
        row = to_reading(cached)  # age_s is recomputed now, never cached
    else:
        rows = load(city, 1)
        if not rows:
            raise HTTPException(status_code=404, detail=f"no readings yet for {city}")
        row = rows[-1]
        if status == "miss":
            cache.put_latest(city, row.model_dump(exclude={"age_s"}))
    response.headers["X-Cache"] = status
    if min_observed_at is not None:
        try:
            wanted = as_utc(min_observed_at)
        except ValueError:
            raise HTTPException(status_code=422, detail="min_observed_at must be an ISO timestamp")
        if row.observed_at is None or as_utc(row.observed_at) < wanted:
            raise HTTPException(status_code=409, detail={
                "error": "behind", "have": row.observed_at, "wanted": min_observed_at})
    return row


@app.get("/health/live", tags=["health"], summary="Is the process up?")
def live() -> dict[str, str]:
    return {"status": "broken"}


@app.get(
    "/health/ready",
    tags=["health"],
    summary="Is the data fresh enough to serve?",
    responses={503: {"description": "No heartbeat yet, or ingest has stopped"}},
)
def ready() -> JSONResponse:
    hb = settings.heartbeat_path()
    if not hb.exists():
        return JSONResponse(status_code=503, content={"status": "no_heartbeat"})
    beat_at = datetime.fromisoformat(json.loads(hb.read_text())["beat_at"])
    age_s = (datetime.now(timezone.utc) - beat_at).total_seconds()
    max_age_s = settings.interval * 3
    ok = age_s <= max_age_s
    body = {"status": "ok" if ok else "stale", "heartbeat_age_s": round(age_s), "max_age_s": max_age_s}
    return JSONResponse(status_code=200 if ok else 503, content=body)
