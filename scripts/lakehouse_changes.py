"""Update, delete, merge, add a column, and vacuum the pulse Delta table."""
import pyarrow as pa
from deltalake import DeltaTable
from deltalake.schema import Field, PrimitiveType

DELTA = "s3://pulse-lake/delta/readings"
STORAGE = {
    "AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
    "AWS_ACCESS_KEY_ID": "test",
    "AWS_SECRET_ACCESS_KEY": "test",
    "AWS_REGION": "us-east-1",
    "AWS_ALLOW_HTTP": "true",
    "AWS_S3_ALLOW_UNSAFE_RENAME": "true",
}


def load() -> DeltaTable:
    return DeltaTable(DELTA, storage_options=STORAGE)


def rows_of(table: DeltaTable) -> list[dict]:
    return table.to_pyarrow_table(engine="datafusion").to_pylist()


def toronto_temps(rows: list[dict]) -> list[float]:
    return [row["temp_c"] for row in rows if row["city"] == "toronto"]


def main() -> None:
    dt = load()
    before = rows_of(dt)
    print(f"start version={dt.version()} rows={len(before)} toronto={toronto_temps(before)}")

    metrics = dt.update(predicate="city = 'toronto'", updates={"temp_c": "99"})
    dt = load()
    after = rows_of(dt)
    print(
        f"update version={dt.version()} rows={len(after)} "
        f"updated={metrics['num_updated_rows']} copied={metrics['num_copied_rows']} "
        f"toronto={toronto_temps(after)}"
    )
    earlier = DeltaTable(DELTA, version=1, storage_options=STORAGE)
    old_rows = rows_of(earlier)
    print(f"version 1 toronto={toronto_temps(old_rows)}")

    deleted = dt.delete("city = 'halifax'")
    dt = load()
    after_delete = rows_of(dt)
    cities = sorted({row["city"] for row in after_delete})
    print(
        f"delete version={dt.version()} rows={len(after_delete)} "
        f"deleted={deleted['num_deleted_rows']} cities={cities}"
    )

    sample = after_delete[0]
    incoming = pa.Table.from_pylist([
        {
            "city": sample["city"],
            "observed_at": sample["observed_at"],
            "ingested_at": sample["ingested_at"],
            "temp_c": float(sample["temp_c"]),
            "wind_kmh": float(sample["wind_kmh"]),
        },
        {
            "city": "toronto",
            "observed_at": "2026-12-31T00:00:00+00:00",
            "ingested_at": "2026-12-31T00:00:00+00:00",
            "temp_c": 4.0,
            "wind_kmh": 10.0,
        },
    ])
    for attempt in (1, 2):
        dt = load()
        result = (
            dt.merge(
                source=incoming,
                predicate="target.city = source.city AND target.observed_at = source.observed_at",
                source_alias="source",
                target_alias="target",
            )
            .when_matched_update_all()
            .when_not_matched_insert_all()
            .execute()
        )
        dt = load()
        print(
            f"merge attempt={attempt} version={dt.version()} rows={len(rows_of(dt))} "
            f"inserted={result.get('num_target_rows_inserted')} "
            f"updated={result.get('num_target_rows_updated')}"
        )

    dt = load()
    dt.alter.add_columns(Field("humidity_pct", PrimitiveType("double")))
    dt = load()
    with_col = rows_of(dt)
    print(
        f"add column version={dt.version()} rows={len(with_col)} "
        f"columns={list(with_col[0])} humidity={with_col[0]['humidity_pct']}"
    )
    print(f"files before vacuum={len(dt.file_uris())}")

    dry = dt.vacuum(retention_hours=0, dry_run=True, enforce_retention_duration=False)
    print(f"vacuum dry run would delete={len(dry)}")
    removed = dt.vacuum(retention_hours=0, dry_run=False, enforce_retention_duration=False)
    dt = load()
    print(f"vacuum deleted={len(removed)} version={dt.version()} files now={len(dt.file_uris())}")
    try:
        DeltaTable(DELTA, version=1, storage_options=STORAGE).to_pyarrow_table(engine="datafusion")
        print("version 1 still readable")
    except Exception as exc:
        print(f"version 1 unreadable: {type(exc).__name__}")


if __name__ == "__main__":
    main()
