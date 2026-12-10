import json
from pathlib import Path

src = Path("data/weather.jsonl")
with src.open() as f:
    for line in f:
        city = json.loads(line).get("city")
        if city:  # rows from before Lesson 7 have no city
            with Path(f"data/{city}.jsonl").open("a") as out:
                out.write(line)
src.rename("data/weather.jsonl.bak")
