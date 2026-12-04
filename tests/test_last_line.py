from pathlib import Path

from pulse.api import last_line


def test_last_line_empty(tmp_path: Path) -> None:
    path = tmp_path / "empty.jsonl"
    path.write_bytes(b"")
    assert last_line(path) is None


def test_last_line_one_line(tmp_path: Path) -> None:
    path = tmp_path / "one.jsonl"
    path.write_bytes(b"only\n")
    assert last_line(path) == "only"


def test_last_line_multi_line(tmp_path: Path) -> None:
    path = tmp_path / "many.jsonl"
    path.write_bytes(b"one\ntwo\nthree\n")
    assert last_line(path) == "three"


def test_last_line_longer_than_block(tmp_path: Path) -> None:
    path = tmp_path / "long.jsonl"
    line = "0123456789abcdef"
    path.write_bytes(f"ab\n{line}\n".encode())
    assert last_line(path, block=8) == line
