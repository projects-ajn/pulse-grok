"""Check stored readings for repeats and attach city details."""
import json
from pathlib import Path
from typing import Any

PROVINCES: dict[str, str] = {
    "toronto": "ON",
    "montreal": "QC",
    "vancouver": "BC",
    "calgary": "AB",
    "halifax": "NS",
}


def read_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def duplicate_observations(rows: list[dict[str, Any]]) -> dict[str, int]:
    """observed_at values that appear more than once, with how many times."""
    seen: set[str] = set()
    dupes: dict[str, int] = {}
    for row in rows:
        observed = row.get("observed_at")
        if not observed:
            continue  # rows from before Lesson 11 have no observed_at
        if observed in seen:
            dupes[observed] = dupes.get(observed, 1) + 1
        else:
            seen.add(observed)
    return dupes


def with_province(rows: list[dict[str, Any]], provinces: dict[str, str]) -> list[dict[str, Any]]:
    """Hash join: look each row's city up in the provinces dict."""
    return [{**row, "province": provinces.get(row["city"])} for row in rows]
