from pathlib import Path

from pulse.aio import seed_last_seen, write_new
from pulse.config import Settings
from pulse.models import Reading


def reading(city: str, observed_at: str) -> Reading:
    return Reading("2026-12-09T02:31:00+00:00", city, 3.9, 13.9, observed_at)


def test_same_batch_twice_writes_once(tmp_path: Path) -> None:
    batch = [reading("toronto", "2026-12-09T02:30"), reading("montreal", "2026-12-09T02:30")]
    seen: dict[str, str] = {}
    assert write_new(str(tmp_path), batch, seen) == 2
    assert write_new(str(tmp_path), batch, seen) == 0  # the "retry"
    assert len((tmp_path / "toronto.jsonl").read_text().splitlines()) == 1
    assert len((tmp_path / "montreal.jsonl").read_text().splitlines()) == 1


def test_next_observation_is_written(tmp_path: Path) -> None:
    seen: dict[str, str] = {}
    write_new(str(tmp_path), [reading("toronto", "2026-12-09T02:30")], seen)
    assert write_new(str(tmp_path), [reading("toronto", "2026-12-09T02:45")], seen) == 1


def test_restart_does_not_rewrite(tmp_path: Path) -> None:
    batch = [reading("toronto", "2026-12-09T02:30")]
    write_new(str(tmp_path), batch, {})  # first life of the process
    settings = Settings(url="", out="", interval=60, cities=("toronto", "montreal"), data_dir=str(tmp_path))
    seen = seed_last_seen(settings)     # second life: rebuild memory from the file (montreal has none yet)
    assert seen == {"toronto": "2026-12-09T02:30"}
    assert write_new(str(tmp_path), batch, seen) == 0  # same observation, nothing written
