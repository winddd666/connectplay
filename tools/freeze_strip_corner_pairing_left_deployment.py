"""Freeze the audited single-lane width-11 uniform-left amax77 deployment."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import tarfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BASE = (
    PROJECT
    / "certificates/defense-strip-corner-pairing-v1/deployment-amax77-r7/source"
)
OUTPUT = (
    PROJECT
    / "certificates/defense-strip-corner-pairing-v1/deployment-amax77-r8-left"
)
REPLACED = {
    "matrix.json",
    "tools/run_strip_corner_pairing_manifest.py",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_new(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as input_stream, destination.open("xb") as output_stream:
        shutil.copyfileobj(input_stream, output_stream)
    os.chmod(destination, source.stat().st_mode & 0o777)


def write_new(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def archive_new(source: Path, output: Path) -> None:
    with (
        output.open("xb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as archive,
    ):
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            relative = path.relative_to(source)
            info = archive.gettarinfo(str(path), arcname=str(Path("source") / relative))
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            with path.open("rb") as stream:
                archive.addfile(info, stream)


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    source = OUTPUT / "source"
    source.mkdir(parents=True)
    old_manifest = json.loads((BASE / "source-manifest.json").read_text())
    for relative, expected in sorted(old_manifest.items()):
        if relative in REPLACED:
            continue
        old = (BASE / relative).resolve(strict=True)
        if not old.is_relative_to(BASE) or digest(old) != expected:
            raise ValueError(f"base package differs: {relative}")
        copy_new(old, source / relative)

    copy_new(
        PROJECT / "tools/run_strip_corner_pairing_left_manifest.py",
        source / "tools/run_strip_corner_pairing_manifest.py",
    )
    matrix = {
        "schema": "connectplay-strip-corner-pairing-matrix-v1",
        "scope": (
            "width 11 uniform left corner family; first reflection-inequivalent "
            "successor to the excluded uniform-upper family"
        ),
        "cases": [
            {
                "name": "width11-left-nodes032-seed008",
                "width": 11,
                "corner": "left",
                "pairing_nodes": 32,
                "order_seed": 8,
                "max_states": 1_000_000_000,
                "seconds": 15_000,
            }
        ],
        "soft_stop_utc": "2026-09-06T22:03:00Z",
        "hard_stop_utc": "2026-09-06T22:08:00Z",
        "unknown_is_inconclusive": True,
        "resource_adaptation": (
            "single lane on initially idle physical CPU 23 after preferred CPU 21 "
            "was observed busy with an external training process"
        ),
    }
    write_new(source / "matrix.json", matrix)
    manifest = {
        str(path.relative_to(source)): digest(path)
        for path in sorted(item for item in source.rglob("*") if item.is_file())
    }
    write_new(source / "source-manifest.json", manifest)
    archive_new(source, OUTPUT / "source.tar.gz")
    archive_new(source, OUTPUT / "source-refreeze.tar.gz")
    if digest(OUTPUT / "source.tar.gz") != digest(OUTPUT / "source-refreeze.tar.gz"):
        raise ValueError("deterministic refreeze differs")
    print(
        json.dumps(
            {
                "files": len(manifest),
                "archive_sha256": digest(OUTPUT / "source.tar.gz"),
                "manifest_sha256": digest(source / "source-manifest.json"),
                "runner_sha256": digest(source / "tools/run_strip_corner_pairing_manifest.py"),
            }
        )
    )


if __name__ == "__main__":
    main()
