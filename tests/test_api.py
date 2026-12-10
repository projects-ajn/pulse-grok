import json
from datetime import datetime, timedelta, timezone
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


def use(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "settings", api.Settings(
        url="", out="", interval=60, cities=("toronto",), data_dir=str(tmp_path)))


def beat(tmp_path: Path, seconds_ago: int) -> None:
    at = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)
    (tmp_path / "_heartbeat.json").write_text(json.dumps({"beat_at": at.isoformat()}))


def test_ready_503_without_heartbeat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use(tmp_path, monkeypatch)
    r = TestClient(api.app).get("/health/ready")
    assert r.status_code == 503 and r.json() == {"status": "no_heartbeat"}


def test_ready_ok_when_heartbeat_fresh_even_if_data_old(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use(tmp_path, monkeypatch)
    beat(tmp_path, 10)                      # heartbeat 10 s old: fresh
    (tmp_path / "toronto.jsonl").write_text(json.dumps({"ingested_at": "2020-01-01T00:00:00+00:00",
                                                        "city": "toronto", "temp_c": 1.0, "wind_kmh": 1.0}) + "\n")
    r = TestClient(api.app).get("/health/ready")   # old data, but ready should still be 200
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_ready_503_when_heartbeat_stale(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use(tmp_path, monkeypatch)
    beat(tmp_path, 1000)                    # heartbeat 1000 s old, limit is 180
    r = TestClient(api.app).get("/health/ready")
    assert r.status_code == 503 and r.json()["status"] == "stale" and r.json()["max_age_s"] == 180


def test_latest_404_and_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "toronto.jsonl"
    rows = [
        {"ingested_at": "2026-12-02T01:00:00+00:00", "city": "toronto", "temp_c": -2.0, "wind_kmh": 10.0},
        {"ingested_at": "2026-12-02T02:00:00+00:00", "city": "toronto", "temp_c": -3.5, "wind_kmh": 12.0},
    ]
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(api, "settings", api.Settings(url="", out=str(out), interval=1, cities=("toronto",), data_dir=str(tmp_path)))
    client = TestClient(api.app)

    assert client.get("/cities/toronto/readings/latest").json()["temp_c"] == -3.5
    assert client.get("/cities/atlantis/readings").status_code == 404
    assert client.get("/cities/toronto/readings?limit=0").status_code == 422


def test_readings_come_from_own_city_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "settings", api.Settings(
        url="", out="", interval=60, cities=("toronto", "montreal"), data_dir=str(tmp_path)))
    rows = [{"ingested_at": "2026-12-07T00:00:00+00:00", "city": "toronto",
             "temp_c": float(i), "wind_kmh": 1.0} for i in range(50)]
    (tmp_path / "toronto.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    body = TestClient(api.app).get("/cities/toronto/readings?limit=3").json()
    assert [r["temp_c"] for r in body] == [49.0, 48.0, 47.0]


def write_rows(tmp_path: Path, observed: list[str]) -> None:
    rows = [{"ingested_at": "2026-12-10T00:00:00+00:00", "city": "toronto", "temp_c": 1.0,
             "wind_kmh": 2.0, "observed_at": o} for o in observed]
    (tmp_path / "toronto.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_latest_reports_data_age(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use(tmp_path, monkeypatch)
    ten_min_ago = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M")
    write_rows(tmp_path, [ten_min_ago])
    body = TestClient(api.app).get("/cities/toronto/readings/latest").json()
    assert body["observed_at"] == ten_min_ago
    assert 540 <= body["age_s"] <= 660


def test_old_rows_without_observed_at_have_no_age(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use(tmp_path, monkeypatch)
    (tmp_path / "toronto.jsonl").write_text(json.dumps({"ingested_at": "2026-12-02T01:00:00+00:00",
                                                        "city": "toronto", "temp_c": 1.0, "wind_kmh": 2.0}) + "\n")
    body = TestClient(api.app).get("/cities/toronto/readings/latest").json()
    assert body["observed_at"] is None and body["age_s"] is None


def test_min_observed_at_refuses_an_older_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use(tmp_path, monkeypatch)
    write_rows(tmp_path, ["2026-12-10T02:30"])
    r = TestClient(api.app).get("/cities/toronto/readings/latest?min_observed_at=2026-12-10T02:45")
    assert r.status_code == 409
    assert r.json()["detail"] == {"error": "behind", "have": "2026-12-10T02:30", "wanted": "2026-12-10T02:45"}


def test_min_observed_at_accepts_same_or_newer_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use(tmp_path, monkeypatch)
    write_rows(tmp_path, ["2026-12-10T02:30", "2026-12-10T02:45"])
    client = TestClient(api.app)
    assert client.get("/cities/toronto/readings/latest?min_observed_at=2026-12-10T02:45").status_code == 200
    assert client.get("/cities/toronto/readings/latest?min_observed_at=2026-12-10T02:00").status_code == 200


def test_min_observed_at_must_be_a_timestamp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use(tmp_path, monkeypatch)
    write_rows(tmp_path, ["2026-12-10T02:30"])
    r = TestClient(api.app).get("/cities/toronto/readings/latest?min_observed_at=yesterday")
    assert r.status_code == 422
