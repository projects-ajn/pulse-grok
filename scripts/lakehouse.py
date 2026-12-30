"""Write pulse readings as Delta and Iceberg tables on LocalStack S3."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boto3
import pyarrow as pa
from botocore.config import Config
from deltalake import DeltaTable, write_deltalake
from pyiceberg.catalog.sql import SqlCatalog

DATA = Path("data")
CITIES = ("toronto", "montreal", "vancouver", "calgary", "halifax")
BUCKET = "pulse-lake"
DELTA = f"s3://{BUCKET}/delta/readings"
ENDPOINT = "http://127.0.0.1:4566"
STORAGE = {
    "AWS_ENDPOINT_URL": ENDPOINT,
    "AWS_ACCESS_KEY_ID": "test",
    "AWS_SECRET_ACCESS_KEY": "test",
    "AWS_REGION": "us-east-1",
    "AWS_ALLOW_HTTP": "true",
    "AWS_S3_ALLOW_UNSAFE_RENAME": "true",
}


def s3():
    return boto3.client(
        "s3",
        endpoint_url=ENDPOINT,
        aws_access_key_id="test",
        aws_secret_access_key="test",
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}),
    )


def clear_prefix(prefix: str) -> None:
    client = s3()
    listed = client.list_objects_v2(Bucket=BUCKET, Prefix=prefix)
    keys = [{"Key": obj["Key"]} for obj in listed.get("Contents", [])]
    if keys:
        client.delete_objects(Bucket=BUCKET, Delete={"Objects": keys})


def sample_rows(start: datetime, n: int) -> list[dict]:
    rows = []
    for i in range(n):
        city = CITIES[i % len(CITIES)]
        ts = (start + timedelta(minutes=15 * (i // len(CITIES)))).isoformat()
        rows.append({
            "city": city,
            "observed_at": ts,
            "ingested_at": ts,
            "temp_c": float(-2 + (i % 7)),
            "wind_kmh": float(8 + (i % 5)),
        })
    return rows


def load_rows() -> list[dict]:
    rows: list[dict] = []
    for city in CITIES:
        path = DATA / f"{city}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            row = json.loads(line)
            rows.append({
                "city": row["city"],
                "observed_at": row.get("observed_at") or row["ingested_at"],
                "ingested_at": row["ingested_at"],
                "temp_c": float(row["temp_c"]),
                "wind_kmh": float(row["wind_kmh"]),
            })
    if rows:
        print(f"loaded {len(rows)} readings from data/")
        return rows
    print("no city files found, using sample readings")
    return sample_rows(datetime(2026, 12, 1, tzinfo=timezone.utc), 20)


def write_delta(first: pa.Table, second: pa.Table) -> None:
    clear_prefix("delta/readings/")
    write_deltalake(DELTA, first, mode="overwrite", storage_options=STORAGE)
    write_deltalake(DELTA, second, mode="append", storage_options=STORAGE)
    current = DeltaTable(DELTA, storage_options=STORAGE)
    earlier = DeltaTable(DELTA, version=0, storage_options=STORAGE)
    print(
        f"delta current version={current.version()} "
        f"rows={current.to_pyarrow_table(engine='datafusion').num_rows}"
    )
    print(f"delta version 0 rows={earlier.to_pyarrow_table(engine='datafusion').num_rows}")


def write_iceberg(first: pa.Table, second: pa.Table) -> None:
    clear_prefix("iceberg/")
    catalog_path = Path("pulse_iceberg_catalog.db")
    if catalog_path.exists():
        catalog_path.unlink()
    catalog = SqlCatalog(
        "pulse",
        uri="sqlite:///pulse_iceberg_catalog.db",
        warehouse=f"s3://{BUCKET}/iceberg",
        **{
            "s3.endpoint": ENDPOINT,
            "s3.access-key-id": "test",
            "s3.secret-access-key": "test",
            "s3.region": "us-east-1",
        },
    )
    catalog.create_namespace_if_not_exists("pulse")
    table = catalog.create_table("pulse.readings", schema=first.schema)
    table.append(first)
    table.append(second)
    table = catalog.load_table("pulse.readings")
    snapshots = table.metadata.snapshots
    print(f"iceberg snapshots={len(snapshots)} current rows={table.scan().to_arrow().num_rows}")
    print(f"iceberg first snapshot rows={table.scan(snapshot_id=snapshots[0].snapshot_id).to_arrow().num_rows}")
    print(f"iceberg metadata={table.metadata_location}")


def main() -> None:
    rows = load_rows()
    split = max(1, len(rows) // 2)
    first_rows, second_rows = rows[:split], rows[split:]
    if not second_rows:
        second_rows = sample_rows(datetime(2026, 12, 29, tzinfo=timezone.utc), 5)
    first = pa.Table.from_pylist(first_rows)
    second = pa.Table.from_pylist(second_rows)
    write_delta(first, second)
    write_iceberg(first, second)


if __name__ == "__main__":
    main()
