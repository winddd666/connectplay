"""Small immutable JSON/gzip record helpers without research-tool dependencies."""

import gzip
import hashlib
import json
from pathlib import Path


def read_record(path, expected_sha256=None):
    path = Path(path)
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and actual != expected_sha256:
        raise ValueError("record SHA256 differs")
    payload = gzip.decompress(raw) if path.suffix == ".gz" else raw
    return json.loads(payload), actual


def write_record(path, value):
    path = Path(path)
    raw = (json.dumps(value, indent=2) + "\n").encode()
    if path.suffix == ".gz":
        raw = gzip.compress(raw, mtime=0)
    with path.open("xb") as stream:
        stream.write(raw)
    return hashlib.sha256(raw).hexdigest()
