"""Open research logs, including losslessly compressed certificate archives."""

import gzip
from pathlib import Path


def open_records(directory: Path, mode: str = "r"):
    if mode not in ("r", "w", "a"):
        raise ValueError("record mode must be r, w, or a")
    plain = directory / "results.jsonl"
    compressed = directory / "results.jsonl.gz"
    if plain.exists() and compressed.exists():
        raise ValueError("ambiguous log: both plain and compressed versions exist")
    if compressed.exists():
        return gzip.open(compressed, mode + "t", encoding="ascii")
    return plain.open(mode, encoding="ascii")
