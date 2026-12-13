"""Preserve the stopped amax77 full-audit r4 evidence without modifying it."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import socket
import tarfile
from pathlib import Path

ROOT = Path("/home/amax/xzq")
RUN = ROOT / "connectplay-novel-full-audit-v4-20260906-run-r4"
GUARDS = tuple(
    ROOT / f"connectplay-novel-full-audit-v4-20260906-memory-guard-r{index}"
    for index in (1, 2, 3)
)
SUPERVISOR_LOG = ROOT / "connectplay-novel-full-audit-v4-20260906-r4-supervisor.log"
OUTPUT_ROOT = ROOT / "connectplay-novel-full-audit-v4-20260906-archive-r4-stopped"
OUTPUT = OUTPUT_ROOT / "remote-full-audit-r4-stopped.tar.gz"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def add_file(archive, path: Path, arcname: str):
    info = archive.gettarinfo(str(path), arcname=arcname)
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    info.mtime = 0
    with path.open("rb") as stream:
        archive.addfile(info, stream)


def main():
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or OUTPUT_ROOT.exists()
        or not (RUN / "run-summary.json").is_file()
        or not SUPERVISOR_LOG.is_file()
        or any(not guard.is_dir() for guard in GUARDS)
    ):
        raise RuntimeError("stopped r4 evidence identity or output differs")
    summary = json.loads((RUN / "run-summary.json").read_text())
    if (
        summary.get("schema") != "connectplay-novel-full-audit-run-v3"
        or summary.get("direct_child_reaped") is not True
        or summary.get("source_unchanged") is not True
        or summary.get("successful") is not False
        or summary.get("stop_reason") != "soft_stop"
        or summary.get("audit_sha256") is not None
    ):
        raise ValueError("stopped r4 run summary differs")
    entries = []
    for prefix, tree in (("run-r4", RUN),) + tuple(
        (f"memory-guard-r{index}", guard)
        for index, guard in enumerate(GUARDS, 1)
    ):
        entries.extend(
            (path, f"{prefix}/{path.relative_to(tree)}")
            for path in sorted(item for item in tree.rglob("*") if item.is_file())
        )
    entries.append((SUPERVISOR_LOG, "supervisor-r4.log"))
    OUTPUT_ROOT.mkdir()
    with OUTPUT.open("xb") as raw, gzip.GzipFile(
        filename="", mode="wb", fileobj=raw, mtime=0
    ) as zipped, tarfile.open(
        fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT
    ) as archive:
        for path, arcname in sorted(entries, key=lambda row: row[1]):
            add_file(archive, path, arcname)
    manifest = {
        "schema": "connectplay-novel-full-audit-r4-stopped-archive-v1",
        "members": len(entries),
        "archive": OUTPUT.name,
        "archive_bytes": OUTPUT.stat().st_size,
        "archive_sha256": digest(OUTPUT),
        "source_run_summary_sha256": digest(RUN / "run-summary.json"),
        "source_unchanged_after_archive": summary["source_unchanged"],
        "no_delete_operations": True,
    }
    manifest_path = OUTPUT_ROOT / "archive-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({**manifest, "manifest_sha256": digest(manifest_path)}), flush=True)


if __name__ == "__main__":
    main()
