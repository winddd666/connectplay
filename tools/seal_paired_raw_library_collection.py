"""Seal completed paired experiments and their raw attacks with durable publication."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from time import time_ns

from connectplay.immutable_records import read_record
from tools.analyze_paired_full_union_survivors import BASE, ROOT


def publish(path, raw):
    """fsync a new temporary file, hard-link it into place, then fsync its directory."""
    temporary = path.with_name(f"{path.name}.partial-{os.getpid()}-{time_ns()}")
    with temporary.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, path)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(exist_ok=False)
    objects = args.output / "objects"
    objects.mkdir()
    files = set()
    for name in (
        "full-union-survivor-structure-v1",
        "full-union-raw24-refinement-v1",
        "full-raw1410-refinement-v1",
    ):
        files.update(
            path
            for path in (BASE / name).rglob("*")
            if path.is_file()
            and not path.is_relative_to(args.output)
            and ".partial-" not in path.name
        )
    library, library_sha = read_record(BASE / "full-raw1410-refinement-v1/raw739-library.json.gz")
    source_hashes = {}
    for row in library["types"]:
        replay, _ = read_record(ROOT / row["source_replay"], row["source_replay_sha256"])
        source = replay["binding"]["source"]
        path = ROOT / source["result_file"]
        source_hashes[path] = source["result_sha256"]
        files.add(path)
    for name in (
        "DEFENSE_PAIRED_FULL_RAW_LIBRARY_V1.md",
        "DEFENSE_PAIRED_LARGE_FORCING_COLD_V1.md",
        "DEFENSE_GOAL_RESULTS_20260906.md",
    ):
        files.add(ROOT / "docs" / name)
    for name in (
        "analyze_paired_survivor_geometry.py",
        "profile_paired_raw_attack_chains.py",
        "seal_paired_raw_library_collection.py",
    ):
        files.add(ROOT / "tools" / name)
    entries = []
    for path in sorted(files):
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if path in source_hashes and sha != source_hashes[path]:
            raise ValueError("raw attack source digest differs during collection")
        destination = objects / sha
        if not destination.exists():
            publish(destination, raw)
        elif destination.read_bytes() != raw:
            raise ValueError("object content differs")
        entries.append({"path": str(path.relative_to(ROOT)), "sha256": sha, "bytes": len(raw)})
    result = {
        "schema": "connectplay-paired-raw-library-sealed-collection-v1",
        "files": entries,
        "file_count": len(entries),
        "total_bytes": sum(row["bytes"] for row in entries),
        "raw_attack_sources": len(source_hashes),
        "raw_library_sha256": library_sha,
        "publication": (
            "exclusive temporary write + fsync + hard link + directory fsync; no deletion"
        ),
        "frontier": {
            "sat": 9,
            "unsat": 52,
            "old267_audited_unsat": 32,
            "new404_dependent_provisional_unsat": 20,
        },
        "boundary": "SAT is not LocalGame safety; the new404 full-library audit is separate.",
    }
    raw = (json.dumps(result, indent=2) + "\n").encode()
    sha = publish(args.output / "manifest.json", raw)
    print(
        {
            "manifest_sha256": sha,
            "file_count": len(entries),
            "total_bytes": result["total_bytes"],
            "raw_attack_sources": len(source_hashes),
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
