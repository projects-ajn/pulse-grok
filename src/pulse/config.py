"""Runtime settings, read once from the environment."""
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=43.65&longitude=-79.38&current=temperature_2m,wind_speed_10m"
)

BASE_URL = "https://api.open-meteo.com/v1/forecast?current=temperature_2m,wind_speed_10m"

CITIES: dict[str, tuple[float, float]] = {
    "toronto": (43.65, -79.38),
    "montreal": (45.50, -73.57),
    "vancouver": (49.28, -123.12),
    "calgary": (51.05, -114.07),
    "halifax": (44.65, -63.57),
}


def city_url(city: str) -> str:
    lat, lon = CITIES[city]
    return f"{BASE_URL}&latitude={lat}&longitude={lon}"


@dataclass(frozen=True)
class Settings:
    url: str
    out: str
    interval: int
    cities: tuple[str, ...]
    data_dir: str = "data"

    def city_path(self, city: str) -> Path:
        return Path(self.data_dir) / f"{city}.jsonl"

    def heartbeat_path(self) -> Path:
        return Path(self.data_dir) / "_heartbeat.json"  # one definition both services share

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            url=os.environ.get("PULSE_URL", DEFAULT_URL),
            out=os.environ.get("PULSE_OUT", "data/weather.jsonl"),
            interval=int(os.environ.get("PULSE_INTERVAL", "60")),
            cities=tuple(os.environ.get("PULSE_CITIES", ",".join(CITIES)).split(",")),
            data_dir=os.environ.get("PULSE_DATA_DIR", "data"),
        )
