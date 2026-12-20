"""Report repeats, gaps and a rolling average per city, then join provinces."""
import sys

from pulse.audit import (
    PROVINCES,
    duplicate_observations,
    find_gaps,
    merge_by_time,
    read_rows,
    rolling_avg,
    with_province,
)
from pulse.config import Settings

settings = Settings.from_env()
latest = []
for city in settings.cities:
    rows = read_rows(settings.city_path(city))
    dupes = duplicate_observations(rows)
    gaps = find_gaps(rows)
    print(f"{city:<10} rows={len(rows):<6} duplicates={len(dupes)} gaps={len(gaps)}")
    for start, end, minutes in gaps:
        print(f"  gap {start} -> {end} ({minutes:.0f} min)")
    temps = [r["temp_c"] for r in rows if r.get("observed_at")]
    avgs = rolling_avg(temps, 4)
    if avgs:
        print(f"  last 4-reading avg temp: {avgs[-1]} C")
    if rows:
        latest.append(rows[-1])

for row in with_province(latest, PROVINCES):
    print(f"{row['city']:<10} {row['province']}  observed_at={row.get('observed_at')}")

if len(sys.argv) == 3:
    a = [r for r in read_rows(settings.city_path(sys.argv[1])) if r.get("observed_at")]
    b = [r for r in read_rows(settings.city_path(sys.argv[2])) if r.get("observed_at")]
    merged = merge_by_time(a[-5:], b[-5:])
    print(f"merged last 5 of {sys.argv[1]} and {sys.argv[2]}:")
    for r in merged:
        print(f"  {r['observed_at']}  {r['city']:<10} {r['temp_c']}")
