import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pulse import api


def test_redoc_pins_redoc_2_1_5() -> None:
    response = TestClient(api.app).get("/redoc")
    assert response.status_code == 200
    assert "redoc@2.1.5/bundles/redoc.standalone.js" in response.text
    assert "redoc@next" not in response.text


def test_live_reports_process_up() -> None:
    response = TestClient(api.app).get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_503_when_no_readings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    missing = tmp_path / "missing.jsonl"
    monkeypatch.setattr(api, "settings", api.Settings(url="", out=str(missing), interval=60, cities=("toronto",)))
    response = TestClient(api.app).get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "no_data"}


def test_ready_ok_when_newest_reading_is_fresh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import datetime, timedelta, timezone

    out = tmp_path / "weather.jsonl"
    fresh = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
    out.write_text(json.dumps({"ingested_at": fresh, "city": "toronto", "temp_c": 1.0, "wind_kmh": 2.0}) + "\n")
    monkeypatch.setattr(api, "settings", api.Settings(url="", out=str(out), interval=60, cities=("toronto",)))
    body = TestClient(api.app).get("/health/ready")
    assert body.status_code == 200
    assert body.json()["status"] == "ok"
    assert body.json()["max_age_s"] == 180
    assert 0 <= body.json()["newest_reading_age_s"] <= 180


def test_ready_503_when_newest_reading_is_stale(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "weather.jsonl"
    out.write_text(
        json.dumps({"ingested_at": "2020-01-01T00:00:00+00:00", "city": "toronto", "temp_c": 1.0, "wind_kmh": 2.0}) + "\n"
    )
    monkeypatch.setattr(api, "settings", api.Settings(url="", out=str(out), interval=60, cities=("toronto",)))
    body = TestClient(api.app).get("/health/ready")
    assert body.status_code == 503
    assert body.json()["status"] == "stale"
    assert body.json()["max_age_s"] == 180
    assert body.json()["newest_reading_age_s"] > 180


def test_ready_goes_stale(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "weather.jsonl"
    out.write_text(json.dumps({"ingested_at": "2020-01-01T00:00:00+00:00", "city": "toronto",
                               "temp_c": 1.0, "wind_kmh": 1.0}) + "\n")
    monkeypatch.setattr(api, "settings", api.Settings(url="", out=str(out), interval=10, cities=("toronto",)))
    client = TestClient(api.app)
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503
    assert client.get("/health/ready").json()["status"] == "stale"


def test_latest_404_and_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "weather.jsonl"
    rows = [
        {"ingested_at": "2026-12-02T01:00:00+00:00", "city": "toronto", "temp_c": -2.0, "wind_kmh": 10.0},
        {"ingested_at": "2026-12-02T02:00:00+00:00", "city": "toronto", "temp_c": -3.5, "wind_kmh": 12.0},
    ]
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(api, "settings", api.Settings(url="", out=str(out), interval=1, cities=("toronto",)))
    client = TestClient(api.app)

    assert client.get("/cities/toronto/readings/latest").json()["temp_c"] == -3.5
    assert client.get("/cities/atlantis/readings").status_code == 404
    assert client.get("/cities/toronto/readings?limit=0").status_code == 422
