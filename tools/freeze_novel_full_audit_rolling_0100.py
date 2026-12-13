"""Freeze a checkpoint-bound novel structural-forcing audit resume for amax77."""

import argparse
import gzip
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSEMBLED = ROOT / "certificates/defense-novel-structural-forcing-v1/assembled-complete-r1"
VENDOR = ROOT / "certificates/defense-twelve-cell-frontier-v1/deployment-v4/source/vendor"
TOOLS = (
    "tools/audit_novel_structural_forcing_screen.py",
    "tools/audit_novel_structural_forcing_resume.py",
    "tools/audit_novel_structural_forcing_rolling_resume.py",
    "tools/audit_paired_structural_forcing.py",
    "tools/audit_triple_structural_forcing.py",
    "tools/build_novel_full_audit_rolling_checkpoint.py",
    "tools/freeze_novel_full_audit_rolling_0100.py",
    "tools/run_novel_full_audit_rolling_0100_guarded.py",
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
ALLOWED_CPUS = [39, 42, 43, 44, 45, 59, 60, 63]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def copy_tree(source_root, destination_root):
    for source in sorted(source_root.rglob("*")):
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
            copy_file(source, destination_root / source.relative_to(source_root))


def copy_repo_tree(relative, destination):
    copy_tree(ROOT / relative, destination / relative)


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
    parser.add_argument("checkpoint_evidence", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    checkpoint_evidence = args.checkpoint_evidence.resolve(strict=True)
    if output.exists():
        parser.error("deployment output must be new")
    checkpoint = json.loads((checkpoint_evidence / "rolling-checkpoint.json").read_text())
    if (
        checkpoint.get("schema")
        != "connectplay-novel-full-audit-rolling-checkpoint-v1"
        or checkpoint.get("paired_prefix") != 61
        or checkpoint.get("triple_prefix") != 90
        or not 0 <= checkpoint.get("remaining_cases", -1) <= 84
    ):
        raise ValueError("resume checkpoint differs")
    assembled = json.loads((ASSEMBLED / "manifest.json").read_text())
    if (
        len(assembled["cases"]) != 235
        or digest(ASSEMBLED / "manifest.json")
        != "66637e5b7eca5af0ad8c10aa03cba5556aaeee420b1408c89a260d8ab6b625ec"
    ):
        raise ValueError("assembled complete proof set differs")
    output.mkdir(parents=True)
    source_root = output / "source"
    source_root.mkdir()
    for source in sorted((ROOT / "src/connectplay").glob("*.py")):
        copy_file(source, source_root / source.relative_to(ROOT))
    for relative in TOOLS + FILES:
        copy_file(ROOT / relative, source_root / relative)
    for relative in TREES:
        copy_repo_tree(relative, source_root)
    for source in sorted(VENDOR.rglob("*")):
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
            copy_file(source, source_root / "vendor" / source.relative_to(VENDOR))
    copy_tree(checkpoint_evidence, source_root / "checkpoint-evidence")
    files = sorted(path for path in source_root.rglob("*") if path.is_file())
    source_manifest = {str(path.relative_to(source_root)): digest(path) for path in files}
    manifest_path = source_root / "source-manifest.json"
    manifest_path.write_text(json.dumps(source_manifest, indent=2, sort_keys=True) + "\n")
    if any(
        digest(source_root / relative) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen resume source differs")
    archive_path = output / "source.tar.gz"
    write_archive(source_root, archive_path)
    runner = ROOT / "tools/run_novel_full_audit_rolling_0100_guarded.py"
    auditor = ROOT / "tools/audit_novel_structural_forcing_rolling_resume.py"
    remaining = checkpoint["remaining_cases"]
    deployment = {
        "schema": "connectplay-novel-full-audit-rolling-deployment-v1",
        "authorized_host": "amax77",
        "authorized_hostname": "amax",
        "authorized_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "authorized_uid": 1000,
        "remote_paths_must_be_below": "/home/amax/xzq",
        "proof_cases": 235,
        "checkpoint_verified_cases": 235 - remaining,
        "remaining_cases": remaining,
        "workers": 8,
        "nice": 19,
        "address_limit_bytes_per_process": 8 * 1024**3,
        "memory_floor_bytes": 128 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "maximum_selected_cpu_busy_fraction": 0.2,
        "allowed_cpus": ALLOWED_CPUS,
        "authorized_physical_cores": [7, 10, 11, 12, 13, 27, 28, 31],
        "selected_logical_cpus": ALLOWED_CPUS,
        "smt_siblings_excluded": [7, 10, 11, 12, 13, 27, 28, 31],
        "soft_stop_utc": "2026-09-06T16:59:00Z",
        "hard_deadline_utc": "2026-09-06T17:00:00Z",
        "assembled_manifest_sha256": digest(ASSEMBLED / "manifest.json"),
        "checkpoint_sha256": digest(source_root / "checkpoint-evidence/rolling-checkpoint.json"),
        "auditor_sha256": digest(auditor),
        "runner_sha256": digest(runner),
        "source_manifest_sha256": digest(manifest_path),
        "archive": archive_path.name,
        "archive_sha256": digest(archive_path),
        "archive_bytes": archive_path.stat().st_size,
        "no_delete_operations": True,
        "boundary": "The original prefix plus prior immutable case records attest the rolling checkpoint; "
        "this deployment independently recomputes every remaining finite case.",
    }
    deployment_path = output / "deployment.json"
    deployment_path.write_text(json.dumps(deployment, indent=2) + "\n")
    print(
        json.dumps(
            {
                "files": len(source_manifest),
                "remaining_cases": remaining,
                "archive_sha256": deployment["archive_sha256"],
                "source_manifest_sha256": deployment["source_manifest_sha256"],
                "deployment_sha256": digest(deployment_path),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
