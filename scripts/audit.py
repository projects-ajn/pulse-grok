"""Report repeated observations per city, then join the latest row to its province."""
from pulse.audit import PROVINCES, duplicate_observations, read_rows, with_province
from pulse.config import Settings

settings = Settings.from_env()
latest = []
for city in settings.cities:
    rows = read_rows(settings.city_path(city))
    dupes = duplicate_observations(rows)
    print(f"{city:<10} rows={len(rows):<6} duplicates={len(dupes)}")
    if rows:
        latest.append(rows[-1])

for row in with_province(latest, PROVINCES):
    print(f"{row['city']:<10} {row['province']}  observed_at={row.get('observed_at')}")
