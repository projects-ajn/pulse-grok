from pathlib import Path


def tail_lines(path: Path, n: int, block: int = 4096) -> list[str]:
    """Last n lines, oldest first, reading backwards from the end."""
    with path.open("rb") as f:
        pos = f.seek(0, 2)
        buf = b""
        while pos > 0 and buf.count(b"\n") <= n:
            step = min(block, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
    return [line.decode() for line in buf.split(b"\n") if line][-n:]


def last_line(path: Path, block: int = 4096) -> str | None:
    lines = tail_lines(path, 1, block)
    return lines[0] if lines else None
