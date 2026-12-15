"""Load each city's .jsonl readings into the Postgres readings table. Safe to run twice."""
import json
import os
from pathlib import Path
from typing import Any

from pulse.config import Settings

DSN = os.environ.get("PULSE_PG_DSN", "postgresql://pulse:pulse@127.0.0.1:5432/pulse")

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    city        text NOT NULL,
    observed_at timestamptz,
    ingested_at timestamptz NOT NULL,
    temp_c      double precision NOT NULL,
    wind_kmh    double precision NOT NULL
)
"""

INSERT = """
INSERT INTO readings (city, observed_at, ingested_at, temp_c, wind_kmh)
VALUES (%s, (%s::timestamp AT TIME ZONE 'UTC'), %s, %s, %s)
"""


def read_rows(data_dir: str, cities: tuple[str, ...]) -> list[tuple[Any, ...]]:
    """Every line of every city file, as tuples in INSERT column order."""
    rows: list[tuple[Any, ...]] = []
    for city in cities:
        path = Path(data_dir) / f"{city}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            if line:
                row = json.loads(line)
                rows.append((row["city"], row.get("observed_at"), row["ingested_at"],
                             row["temp_c"], row["wind_kmh"]))
    return rows


def main() -> None:
    import psycopg

    settings = Settings.from_env()
    rows = read_rows(settings.data_dir, settings.cities)
    with psycopg.connect(DSN) as conn:
        conn.execute(SCHEMA)
        conn.execute("TRUNCATE readings RESTART IDENTITY")  # reload from the files, never append twice
        with conn.cursor() as cur:
            cur.executemany(INSERT, rows)
        total = conn.execute("SELECT count(*) FROM readings").fetchone()
    assert total is not None
    print(f"loaded={len(rows)} total={total[0]}")


if __name__ == "__main__":
    main()
