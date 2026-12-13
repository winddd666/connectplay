"""Freeze the 17-case novel triple-UNSAT cold audit for amax77."""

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
    "tools/audit_novel_triple_unsat_shard.py",
    "tools/audit_paired_structural_forcing.py",
    "tools/audit_triple_structural_forcing.py",
    "tools/freeze_novel_triple_unsat_audit_deployment.py",
    "tools/run_novel_triple_unsat_audit_guarded.py",
)
TREES = (
    "certificates/defense-structural-forcing-depth7-v1/proofs-v1",
    "certificates/defense-triple-structural-forcing-depth6-v1/proofs-v1",
    "certificates/defense-novel-structural-forcing-v1/proofs-v1",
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


def copy_tree(relative, destination):
    source_root = ROOT / relative
    for source in sorted(source_root.rglob("*")):
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
            copy_file(source, destination / relative / source.relative_to(source_root))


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
    ) as zipped, tarfile.open(fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT) as archive:
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            add_archive_file(archive, path, f"source/{path.relative_to(source)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error("deployment output must be new")
    manifest = json.loads((ASSEMBLED / "manifest.json").read_text())
    selected = [
        case for case in manifest["cases"]
        if case["domain"] == "triple" and case["status"] == "novel_unsat"
    ]
    if len(selected) != 17 or digest(ASSEMBLED / "manifest.json") != "66637e5b7eca5af0ad8c10aa03cba5556aaeee420b1408c89a260d8ab6b625ec":
        raise ValueError("assembled 17-case shard differs")
    output.mkdir(parents=True)
    source_root = output / "source"
    source_root.mkdir()
    for source in sorted((ROOT / "src/connectplay").glob("*.py")):
        copy_file(source, source_root / source.relative_to(ROOT))
    for relative in TOOLS + FILES:
        copy_file(ROOT / relative, source_root / relative)
    for relative in TREES:
        copy_tree(relative, source_root)
    copy_file(ASSEMBLED / "manifest.json", source_root / ASSEMBLED.relative_to(ROOT) / "manifest.json")
    for case in selected:
        copy_file(ASSEMBLED / case["proof_file"], source_root / ASSEMBLED.relative_to(ROOT) / case["proof_file"])
    for source in sorted(VENDOR.rglob("*")):
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
            copy_file(source, source_root / "vendor" / source.relative_to(VENDOR))
    files = sorted(path for path in source_root.rglob("*") if path.is_file())
    source_manifest = {str(path.relative_to(source_root)): digest(path) for path in files}
    manifest_path = source_root / "source-manifest.json"
    manifest_path.write_text(json.dumps(source_manifest, indent=2, sort_keys=True) + "\n")
    if any(digest(source_root / relative) != expected for relative, expected in source_manifest.items()):
        raise ValueError("frozen source differs")
    archive_path = output / "source.tar.gz"
    write_archive(source_root, archive_path)
    deployment = {
        "schema": "connectplay-novel-triple-unsat-audit-deployment-v1",
        "authorized_host": "amax77",
        "authorized_hostname": "amax",
        "authorized_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "authorized_uid": 1000,
        "remote_paths_must_be_below": "/home/amax/xzq",
        "cases": 17,
        "workers": 12,
        "nice": 19,
        "address_limit_bytes_per_process": 8 * 1024**3,
        "memory_floor_bytes": 256 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "maximum_selected_cpu_busy_fraction": 0.2,
        "reserved_cpus": [0, 1, 2, 3, 5, 6, 7, 8, 9, 13, 20, 21, 22, 24, 28, 29],
        "soft_stop_utc": "2026-09-06T13:59:00Z",
        "hard_deadline_utc": "2026-09-06T14:00:00Z",
        "assembled_manifest_sha256": digest(ASSEMBLED / "manifest.json"),
        "base_auditor_sha256": digest(ROOT / TOOLS[0]),
        "shard_auditor_sha256": digest(ROOT / TOOLS[1]),
        "runner_sha256": digest(ROOT / TOOLS[-1]),
        "source_manifest_sha256": digest(manifest_path),
        "archive": archive_path.name,
        "archive_sha256": digest(archive_path),
        "archive_bytes": archive_path.stat().st_size,
        "no_delete_operations": True,
        "boundary": "UNSAT is a strict exclusion under the frozen finite structural forcing system.",
    }
    deployment_path = output / "deployment.json"
    deployment_path.write_text(json.dumps(deployment, indent=2) + "\n")
    print(json.dumps({
        "files": len(source_manifest),
        "archive_sha256": deployment["archive_sha256"],
        "source_manifest_sha256": deployment["source_manifest_sha256"],
        "deployment_sha256": digest(deployment_path),
    }), flush=True)


if __name__ == "__main__":
    main()
