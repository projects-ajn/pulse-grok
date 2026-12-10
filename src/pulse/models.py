"""What a pulse reading is, and how to build one from the API."""
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any


class SchemaError(Exception):
    """The API answered, but not in the shape we expect."""


@dataclass(frozen=True)
class Reading:
    ingested_at: str
    city: str
    temp_c: float
    wind_kmh: float
    observed_at: str

    @classmethod
    def from_api(cls, payload: Any, city: str = "toronto") -> "Reading":
        try:
            temp = payload["current"]["temperature_2m"]
            wind = payload["current"]["wind_speed_10m"]
            observed = payload["current"]["time"]
        except (KeyError, TypeError) as exc:
            raise SchemaError(f"missing field {exc}") from exc
        for name, value in (("temperature_2m", temp), ("wind_speed_10m", wind)):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise SchemaError(f"{name} is {type(value).__name__}, expected a number")
        return cls(datetime.now(timezone.utc).isoformat(), city, float(temp), float(wind), str(observed))

    def to_json(self) -> str:
        return json.dumps(asdict(self))
