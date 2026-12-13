"""Freeze the audited 450-case forcing-tree resume for amax77."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = (
    "tools/run_four_batch_forcing_resume.py",
    "tools/run_four_batch_forcing_type.py",
)
MODULES = (
    "src/connectplay/__init__.py",
    "src/connectplay/game.py",
    "src/connectplay/immutable_records.py",
    "src/connectplay/short_forcing.py",
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def add_archive_file(archive: tarfile.TarFile, path: Path, arcname: str) -> None:
    info = archive.gettarinfo(str(path), arcname=arcname)
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    with path.open("rb") as stream:
        archive.addfile(info, stream)


def write_archive(source: Path, destination: Path) -> None:
    with (
        destination.open("xb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped,
        tarfile.open(fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT) as archive,
    ):
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            add_archive_file(archive, path, f"source/{path.relative_to(source)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepared = args.prepared.resolve(strict=True)
    output = args.output.resolve()
    if output.exists() or not (prepared / "manifest.json").is_file():
        parser.error("prepared input must exist and deployment output must be new")
    manifest = json.loads((prepared / "manifest.json").read_text())
    if (
        manifest.get("schema")
        != "connectplay-four-batch-forcing-resume-manifest-v1"
        or manifest.get("completed_cases") != 281
        or manifest.get("remaining_cases") != 450
        or manifest.get("remaining_input_type_counts") != {"7": 75, "8": 375}
    ):
        raise ValueError("prepared forcing manifest scope differs")
    for relative, expected in manifest["required_tool_sha256"].items():
        if digest(ROOT / relative) != expected:
            raise ValueError("prepared forcing tool binding differs before freeze")
    output.mkdir(parents=True)
    source_root = output / "source"
    source_root.mkdir()
    for relative in (*TOOLS, *MODULES):
        copy_file(ROOT / relative, source_root / relative)
    for source in sorted(prepared.rglob("*")):
        if source.is_file():
            copy_file(source, source_root / "prepared" / source.relative_to(prepared))
    files = sorted(path for path in source_root.rglob("*") if path.is_file())
    source_manifest = {
        str(path.relative_to(source_root)): digest(path) for path in files
    }
    source_manifest_path = source_root / "source-manifest.json"
    source_manifest_path.write_text(
        json.dumps(source_manifest, indent=2, sort_keys=True) + "\n"
    )
    if any(
        digest(source_root / relative) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen forcing source differs after creation")
    archive_path = output / "source.tar.gz"
    write_archive(source_root, archive_path)
    deployment = {
        "schema": "connectplay-four-batch-forcing-resume-deployment-v1",
        "authorized_host": "amax77",
        "authorized_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "authorized_uid": 1000,
        "remote_source_must_be_below": "/home/amax/xzq",
        "remote_run_must_be_below": "/home/amax/xzq",
        "cases": 450,
        "completed_parent_cases": 281,
        "remaining_input_type_counts": manifest["remaining_input_type_counts"],
        "workers": 4,
        "lanes": 4,
        "nice": 19,
        "cpus_per_child": 1,
        "cpu_selection": "four <=20% busy CPUs within launcher affinity",
        "reserved_cpus": [0, 1, 4, 5],
        "address_limit_bytes_per_child": 1024**3,
        "memory_floor_bytes": 256 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "child_timeout_seconds": 1800,
        "load_limit": "max(24.0, 0.75 * allowed CPU count)",
        "soft_stop_utc": "2026-09-06T11:59:00Z",
        "hard_stop_utc": "2026-09-06T12:00:00Z",
        "single_task_failure_policy": "record unknown and continue its lane",
        "prepared_manifest_sha256": digest(prepared / "manifest.json"),
        "parent_prepared_manifest_sha256": manifest[
            "parent_prepared_manifest_sha256"
        ],
        "partial_audit_file_sha256": manifest["partial_audit_file_sha256"],
        "source_manifest_sha256": digest(source_manifest_path),
        "archive": archive_path.name,
        "archive_sha256": digest(archive_path),
        "archive_bytes": archive_path.stat().st_size,
        "runner": "source/tools/run_four_batch_forcing_resume.py",
        "output": "connectplay-four-batch-forcing-v1-20260906-resume-r3",
        "no_delete_operations": True,
    }
    deployment_path = output / "deployment.json"
    deployment_path.write_text(json.dumps(deployment, indent=2) + "\n")
    print(
        json.dumps(
            {
                "files": len(source_manifest),
                "source_bytes": sum(path.stat().st_size for path in files),
                "source_manifest_sha256": deployment["source_manifest_sha256"],
                "archive_sha256": deployment["archive_sha256"],
                "archive_bytes": deployment["archive_bytes"],
                "deployment_sha256": digest(deployment_path),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
