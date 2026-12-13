"""Freeze the autonomous amax77 novel full-audit rolling controller."""

import argparse
import gzip
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSEMBLED = ROOT / "certificates/defense-novel-structural-forcing-v1/assembled-complete-r1"
BASE = ROOT / "certificates/defense-novel-structural-forcing-v1/remote-full-audit-r4-stopped"
EXTERNAL = ROOT / "certificates/defense-novel-structural-forcing-v1/remote-triple-unsat-audit-r2-extended"
VENDOR = ROOT / "certificates/defense-twelve-cell-frontier-v1/deployment-v4/source/vendor"
TOOLS = (
    "tools/audit_novel_structural_forcing_screen.py",
    "tools/audit_novel_structural_forcing_resume.py",
    "tools/audit_novel_structural_forcing_rolling_resume.py",
    "tools/audit_paired_structural_forcing.py",
    "tools/audit_triple_structural_forcing.py",
    "tools/build_novel_full_audit_rolling_checkpoint.py",
    "tools/control_novel_full_audit_until_reset.py",
    "tools/freeze_novel_full_audit_controller.py",
)
TREES = (
    "certificates/defense-structural-forcing-depth7-v1/proofs-v1",
    "certificates/defense-paired-structural-forcing-depth6-v1/proofs-v2",
    "certificates/defense-paired-structural-forcing-depth5-v1/proofs-v1",
    "certificates/defense-paired-structural-forcing-v2/proofs-v1",
    "certificates/defense-triple-structural-forcing-depth6-v1/proofs-v1",
    "certificates/defense-novel-structural-forcing-v1/proofs-v1",
    "certificates/defense-novel-structural-forcing-v1/assembled-complete-r1",
)
FILES = (
    "certificates/defense-structural-forcing-depth7-v1/independent-audit-v1/audit.json",
    "certificates/defense-novel-structural-forcing-v1/independent-audit-v1/audit.json",
    "certificates/defense-triple-structural-forcing-v1/exploratory-screen-v1/screen.json",
    "certificates/defense-triple-tile-defense-v1/exploratory-screen-v1/screen.json",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def copy_tree(source_root, destination_root):
    for source in sorted(source_root.rglob("*")):
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
            copy_file(source, destination_root / source.relative_to(source_root))


def add_archive_file(archive, path, arcname):
    info = archive.gettarinfo(str(path), arcname=arcname)
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    info.mtime = 0
    with path.open("rb") as stream:
        archive.addfile(info, stream)


def write_archive(source, destination):
    with destination.open("xb") as raw, gzip.GzipFile(
        filename="", mode="wb", fileobj=raw, mtime=0
    ) as zipped, tarfile.open(
        fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT
    ) as archive:
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            add_archive_file(archive, path, f"source/{path.relative_to(source)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error("controller deployment output must be new")
    if (
        digest(ASSEMBLED / "manifest.json")
        != "66637e5b7eca5af0ad8c10aa03cba5556aaeee420b1408c89a260d8ab6b625ec"
        or digest(BASE / "checkpoint.json")
        != "65703f862eabf5ce169d787999b8fd1b8fecc6cb9cf225d468da69120bcaa00c"
        or digest(EXTERNAL / "acceptance-v1.json")
        != "7d1f4b6e22c9b66fe1d67664b774764071a1fdefa151ca224f04645e3ca9c54f"
    ):
        raise ValueError("controller seed evidence differs")
    output.mkdir(parents=True)
    source_root = output / "source"
    source_root.mkdir()
    for source in sorted((ROOT / "src/connectplay").glob("*.py")):
        copy_file(source, source_root / source.relative_to(ROOT))
    for relative in TOOLS + FILES:
        copy_file(ROOT / relative, source_root / relative)
    for relative in TREES:
        copy_tree(ROOT / relative, source_root / relative)
    for source in sorted(VENDOR.rglob("*")):
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
            copy_file(source, source_root / "vendor" / source.relative_to(VENDOR))
    copy_tree(BASE, source_root / "controller-seed/base")
    copy_tree(EXTERNAL, source_root / "controller-seed/external-unsat-audit")
    files = sorted(path for path in source_root.rglob("*") if path.is_file())
    source_manifest = {str(path.relative_to(source_root)): digest(path) for path in files}
    manifest_path = source_root / "source-manifest.json"
    manifest_path.write_text(json.dumps(source_manifest, indent=2, sort_keys=True) + "\n")
    if any(
        digest(source_root / relative) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen controller source differs")
    archive_path = output / "source.tar.gz"
    write_archive(source_root, archive_path)
    controller = ROOT / "tools/control_novel_full_audit_until_reset.py"
    deployment = {
        "schema": "connectplay-novel-full-audit-controller-deployment-v1",
        "authorized_host": "amax77",
        "authorized_hostname": "amax",
        "authorized_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "authorized_uid": 1000,
        "remote_paths_must_be_below": "/home/amax/xzq",
        "authorized_physical_cores": [7, 10, 11, 12, 13, 27, 28, 31],
        "authorized_logical_cpus": [39, 42, 43, 44, 45, 59, 60, 63],
        "smt_siblings_excluded": [7, 10, 11, 12, 13, 27, 28, 31],
        "workers_min": 1,
        "workers_max": 8,
        "nice": 19,
        "address_limit_bytes_per_process": 8 * 1024**3,
        "memory_floor_bytes": 128 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "maximum_cpu_busy_fraction": 0.2,
        "final_hard_deadline_utc": "2026-09-06T22:08:00Z",
        "proof_manifest_sha256": digest(ASSEMBLED / "manifest.json"),
        "base_checkpoint_sha256": digest(BASE / "checkpoint.json"),
        "external_unsat_acceptance_sha256": digest(EXTERNAL / "acceptance-v1.json"),
        "rolling_auditor_sha256": digest(ROOT / "tools/audit_novel_structural_forcing_rolling_resume.py"),
        "checkpoint_builder_sha256": digest(ROOT / "tools/build_novel_full_audit_rolling_checkpoint.py"),
        "controller_sha256": digest(controller),
        "source_manifest_sha256": digest(manifest_path),
        "archive": archive_path.name,
        "archive_sha256": digest(archive_path),
        "archive_bytes": archive_path.stat().st_size,
        "hourly_immutable_paths": True,
        "no_delete_operations": True,
        "boundary": "The controller only composes hash-bound completed cases and "
        "recomputes missing finite structural-forcing audits within the user deadline.",
    }
    deployment_path = output / "deployment.json"
    deployment_path.write_text(json.dumps(deployment, indent=2) + "\n")
    print(
        json.dumps(
            {
                "files": len(source_manifest),
                "archive_sha256": deployment["archive_sha256"],
                "source_manifest_sha256": deployment["source_manifest_sha256"],
                "deployment_sha256": digest(deployment_path),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
