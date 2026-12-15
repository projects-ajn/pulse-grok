"""Export the readings table as CSV, JSONL and Parquet, then compare size and read speed."""
import csv
import json
import os
import time
from pathlib import Path

import psycopg
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

DSN = os.environ.get("PULSE_PG_DSN", "postgresql://pulse:pulse@127.0.0.1:5432/pulse")
OUT = Path("out_formats")
COLS = ["city", "observed_at", "ingested_at", "temp_c", "wind_kmh"]
SMALL_GROUPS = 65536


def fetch() -> list[tuple]:
    # sorted by city so equal values sit together, which helps compression
    with psycopg.connect(DSN) as conn:
        return conn.execute(
            f"SELECT {', '.join(COLS)} FROM readings ORDER BY city, observed_at"
        ).fetchall()


def iso(value):
    return value.isoformat() if value is not None else None


def write_csv(rows, path: Path) -> None:
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for c, o, i, t, wk in rows:
            w.writerow([c, iso(o) or "", iso(i), t, wk])


def write_jsonl(rows, path: Path) -> None:
    with path.open("w") as f:
        for r in rows:
            rec = dict(zip(COLS, r))
            rec["observed_at"] = iso(rec["observed_at"])
            rec["ingested_at"] = iso(rec["ingested_at"])
            f.write(json.dumps(rec) + "\n")


def write_parquet(rows, path: Path) -> None:
    columns = list(zip(*rows))
    table = pa.table({name: pa.array(col) for name, col in zip(COLS, columns)})
    pq.write_table(table, path)
    pq.write_table(table, OUT / "readings_small_groups.parquet", row_group_size=SMALL_GROUPS)


def avg_csv(path: Path) -> float:
    with path.open(newline="") as f:
        vals = [float(r["temp_c"]) for r in csv.DictReader(f)]
    return sum(vals) / len(vals)


def avg_jsonl(path: Path) -> float:
    with path.open() as f:
        vals = [json.loads(line)["temp_c"] for line in f]
    return sum(vals) / len(vals)


def avg_parquet(path: Path) -> float:
    # only the temp_c column is read from disk
    return pc.mean(pq.read_table(path, columns=["temp_c"])["temp_c"]).as_py()


def timed(fn, path: Path):
    start = time.perf_counter()
    result = fn(path)
    return result, time.perf_counter() - start


def print_city_ranges(path: Path) -> None:
    md = pq.ParquetFile(path).metadata
    idx = md.schema.names.index("city")
    print(f"{path.name}: {md.num_row_groups} row group(s)")
    for g in range(md.num_row_groups):
        s = md.row_group(g).column(idx).statistics
        print(f"  group {g}: city {s.min} .. {s.max}")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    rows = fetch()
    print(f"{len(rows):,} rows")
    targets = [
        ("csv", OUT / "readings.csv", write_csv, avg_csv),
        ("jsonl", OUT / "readings.jsonl", write_jsonl, avg_jsonl),
        ("parquet", OUT / "readings.parquet", write_parquet, avg_parquet),
    ]
    print(f"{'format':8} {'size MB':>8} {'avg temp':>9} {'read s':>7}")
    for name, path, write, read in targets:
        write(rows, path)
        avg, secs = timed(read, path)
        print(f"{name:8} {path.stat().st_size / 1e6:8.1f} {avg:9.3f} {secs:7.2f}")

    print_city_ranges(OUT / "readings.parquet")
    print_city_ranges(OUT / "readings_small_groups.parquet")


if __name__ == "__main__":
    main()
