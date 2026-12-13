"""Archive one stopped amax77 novel full-audit resume run without modifying it."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import socket
import tarfile
from pathlib import Path

AMAX_ROOT = Path("/home/amax/xzq")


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("supervisor_log", type=Path)
    parser.add_argument("output_root", type=Path)
    parser.add_argument("label")
    args = parser.parse_args()
    run_root = args.run_root.resolve(strict=True)
    supervisor_log = args.supervisor_log.resolve(strict=True)
    output_root = args.output_root.resolve()
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or not run_root.is_relative_to(AMAX_ROOT)
        or not supervisor_log.is_relative_to(AMAX_ROOT)
        or not output_root.is_relative_to(AMAX_ROOT)
        or output_root.exists()
        or "/" in args.label
    ):
        raise RuntimeError("resume archive identity, path, or output differs")
    summary, summary_sha = (
        json.loads((run_root / "run-summary.json").read_text()),
        digest(run_root / "run-summary.json"),
    )
    if (
        summary.get("direct_child_reaped") is not True
        or summary.get("source_unchanged") is not True
        or summary.get("audit_sha256") is not None
        or summary.get("successful") is not False
        or summary.get("stop_reason") not in {"soft_stop", "resource_floor"}
    ):
        raise ValueError("stopped resume summary differs")
    entries = [
        (path, f"run/{path.relative_to(run_root)}")
        for path in sorted(item for item in run_root.rglob("*") if item.is_file())
    ]
    entries.append((supervisor_log, "supervisor.log"))
    output_root.mkdir()
    archive_path = output_root / f"{args.label}.tar.gz"
    with archive_path.open("xb") as raw, gzip.GzipFile(
        filename="", mode="wb", fileobj=raw, mtime=0
    ) as zipped, tarfile.open(
        fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT
    ) as archive:
        for path, arcname in sorted(entries, key=lambda row: row[1]):
            add_file(archive, path, arcname)
    manifest = {
        "schema": "connectplay-novel-full-audit-resume-archive-v1",
        "label": args.label,
        "members": len(entries),
        "archive": archive_path.name,
        "archive_bytes": archive_path.stat().st_size,
        "archive_sha256": digest(archive_path),
        "run_summary_sha256": summary_sha,
        "completed_case_records": len(list(run_root.rglob("case-records/triple-*.json"))),
        "source_unchanged_after_archive": summary["source_unchanged"],
        "no_delete_operations": True,
    }
    manifest_path = output_root / "archive-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({**manifest, "manifest_sha256": digest(manifest_path)}), flush=True)


if __name__ == "__main__":
    main()
