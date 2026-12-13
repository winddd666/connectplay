"""Copy immutable research evidence to the attached disk, retaining all originals."""

import argparse
import hashlib
import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

MOUNTS = (Path("/mnt/tb4"), Path("/mnt/tb4-archive"))
RESERVE = 100 * 1024**3
FILESYSTEM_RESERVE = 8 * 1024**3


def free_space(target):
    filesystems = {path.stat().st_dev: path for path in MOUNTS}
    total = 0
    for path in filesystems.values():
        info = os.statvfs(path)
        total += info.f_bavail * info.f_frsize
    info = os.statvfs(target)
    return total, info.f_bavail * info.f_frsize


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-list", type=Path, required=True)
    parser.add_argument("--target", type=Path,
                        default=Path("/mnt/tb4-archive/xzq-connectplay-20260905"))
    args = parser.parse_args()
    target = args.target.resolve()
    if not target.is_relative_to("/mnt/tb4-archive"):
        raise ValueError("archive destination must be on the writable attached partition")
    project = Path(__file__).resolve().parents[1]
    paths = [Path(path).resolve(strict=True) for path in json.loads(args.source_list.read_text())]
    if any(not path.is_relative_to(project) for path in paths):
        raise ValueError("only explicitly listed project evidence may be archived")
    if any(not path.is_file() for path in paths):
        raise ValueError("source list must contain files, not directories")
    for name in ("objects", "incoming", "manifests"):
        (target / name).mkdir(parents=True, exist_ok=True)
    manifest = {"utc": datetime.now(UTC).isoformat(), "source_root": str(project),
                "reserve_bytes": RESERVE, "filesystem_reserve_bytes": FILESYSTEM_RESERVE,
                "originals_retained": True, "files": []}
    for source in sorted(set(paths)):
        before = source.stat()
        expected = digest(source)
        object_path = target / "objects" / expected[:2] / expected
        if object_path.exists():
            if object_path.stat().st_size != before.st_size or digest(object_path) != expected:
                raise ValueError("existing archived object failed verification")
        else:
            whole_free, partition_free = free_space(target)
            if (whole_free - before.st_size < RESERVE
                    or partition_free - before.st_size < FILESYSTEM_RESERVE):
                raise RuntimeError("archive reserve reached; originals and prior copies retained")
            pending = target / "incoming" / str(uuid.uuid4())
            copied = hashlib.sha256()
            with source.open("rb") as incoming, pending.open("xb") as outgoing:
                while data := incoming.read(4 * 1024**2):
                    whole_free, partition_free = free_space(target)
                    if whole_free - len(data) < RESERVE or (
                            partition_free - len(data) < FILESYSTEM_RESERVE):
                        raise RuntimeError("archive resource margin changed; partial copy retained")
                    outgoing.write(data)
                    copied.update(data)
                outgoing.flush()
                os.fsync(outgoing.fileno())
            after = source.stat()
            if (copied.hexdigest() != expected or after.st_size != before.st_size
                    or after.st_mtime_ns != before.st_mtime_ns):
                raise ValueError("source changed during copying; uncommitted copy retained")
            object_path.parent.mkdir(exist_ok=True)
            if object_path.exists():
                raise RuntimeError("concurrent archive object appeared; both copies retained")
            pending.rename(object_path)
        manifest["files"].append({"source": str(source.relative_to(project)),
                                  "object": str(object_path.relative_to(target)),
                                  "sha256": expected, "bytes": before.st_size})
    manifest["final_free_bytes"], manifest["final_partition_free_bytes"] = free_space(target)
    path = target / "manifests" / (datetime.now(UTC).strftime("%Y%m%dT%H%M%S") + ".json")
    with path.open("x") as stream:
        stream.write(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"manifest": str(path), "files": len(manifest["files"]),
                      "logical_bytes": sum(row["bytes"] for row in manifest["files"]),
                      "whole_disk_free_gib": manifest["final_free_bytes"] / 1024**3,
                      "partition_free_gib": manifest["final_partition_free_bytes"] / 1024**3}))


if __name__ == "__main__":
    main()
