"""Check stored readings for repeats and attach city details."""
import json
from collections import deque
from datetime import datetime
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


def find_gaps(
    rows: list[dict[str, Any]], max_gap_min: float = 20
) -> list[tuple[str, str, float]]:
    """Pairs of neighbouring readings more than max_gap_min minutes apart."""
    timed = [r for r in rows if r.get("observed_at")]
    gaps: list[tuple[str, str, float]] = []
    for prev, cur in zip(timed, timed[1:]):
        minutes = (
            datetime.fromisoformat(cur["observed_at"])
            - datetime.fromisoformat(prev["observed_at"])
        ).total_seconds() / 60
        if minutes > max_gap_min:
            gaps.append((prev["observed_at"], cur["observed_at"], minutes))
    return gaps


def rolling_avg(values: list[float], k: int) -> list[float]:
    """Average of every run of k neighbouring values, sliding one step at a time."""
    if k < 1 or len(values) < k:
        return []
    total = sum(values[:k])
    out = [round(total / k, 2)]
    for right in range(k, len(values)):
        total += values[right] - values[right - k]
        out.append(round(total / k, 2))
    return out


def merge_by_time(
    a: list[dict[str, Any]], b: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Merge two lists already sorted by observed_at into one sorted list."""
    i = j = 0
    out: list[dict[str, Any]] = []
    while i < len(a) and j < len(b):
        if a[i].get("observed_at", "") <= b[j].get("observed_at", ""):
            out.append(a[i])
            i += 1
        else:
            out.append(b[j])
            j += 1
    return out + a[i:] + b[j:]


def readings_until_warmer(temps: list[float]) -> list[int]:
    """For each reading, how many later readings until a strictly warmer one. 0 if none."""
    out = [0] * len(temps)
    waiting: list[int] = []
    for i, temp in enumerate(temps):
        while waiting and temps[waiting[-1]] < temp:
            j = waiting.pop()
            out[j] = i - j
        waiting.append(i)
    return out


def sliding_max(values: list[float], k: int) -> list[float]:
    """Maximum of every run of k neighbouring values."""
    if k < 1 or len(values) < k:
        return []
    candidates: deque[int] = deque()
    out: list[float] = []
    for i, value in enumerate(values):
        while candidates and candidates[0] <= i - k:
            candidates.popleft()
        while candidates and values[candidates[-1]] <= value:
            candidates.pop()
        candidates.append(i)
        if i >= k - 1:
            out.append(values[candidates[0]])
    return out
