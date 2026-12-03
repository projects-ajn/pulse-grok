"""Runtime settings, read once from the environment."""
import os
from dataclasses import dataclass

DEFAULT_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=43.65&longitude=-79.38&current=temperature_2m,wind_speed_10m"
)


@dataclass(frozen=True)
class Settings:
    url: str
    out: str
    interval: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            url=os.environ.get("PULSE_URL", DEFAULT_URL),
            out=os.environ.get("PULSE_OUT", "data/weather.jsonl"),
            interval=int(os.environ.get("PULSE_INTERVAL", "60")),
        )
