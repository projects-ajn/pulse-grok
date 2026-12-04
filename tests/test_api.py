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
