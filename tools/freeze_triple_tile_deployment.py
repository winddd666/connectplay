"""Create an immutable, auditable amax77 deployment for triple-tile ranks 41--470."""

import argparse
import gzip
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = (
    ROOT / "certificates/defense-wide-residual-audit-v1/source/wide-residual-control"
)
VENDOR = (
    ROOT / "certificates/defense-twelve-cell-frontier-v1/deployment-v4/source/vendor"
)
TOOLS = (
    "tools/audit_triple_tile_batch.py",
    "tools/audit_triple_tile_screen.py",
    "tools/prepare_triple_tile_batch.py",
    "tools/probe_triple_tile_defenses.py",
    "tools/run_triple_tile_case.py",
    "tools/run_triple_tile_manifest.py",
    "tools/screen_paired_tile_defenses.py",
    "tools/screen_triple_tile_defenses.py",
    "tools/verify_triple_tile_case.py",
)
EVIDENCE = (
    "certificates/defense-triple-tile-defense-v1/exploratory-screen-v1/screen.json",
    "certificates/defense-triple-tile-defense-v1/independent-audit-v1/audit.json",
    "certificates/defense-wide-residual-audit-v1/audit-result.json",
)
EVIDENCE_TREES = (
    "certificates/defense-triple-tile-defense-v1/exploratory-probes-v3",
    "certificates/defense-triple-tile-defense-v1/exploratory-probes-ranks13-40-v1",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def add_archive_file(archive, path, arcname):
    info = archive.gettarinfo(str(path), arcname=arcname)
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    with path.open("rb") as stream:
        archive.addfile(info, stream)


def write_archive(source, destination):
    with (
        destination.open("xb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped,
        tarfile.open(fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT) as archive,
    ):
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            add_archive_file(archive, path, f"source/{path.relative_to(source)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native", type=Path, default=NATIVE)
    args = parser.parse_args()
    prepared = args.prepared.resolve(strict=True)
    native = args.native.resolve(strict=True)
    output = args.output.resolve()
    if output.exists() or not (prepared / "manifest.json").is_file():
        parser.error("prepared input must exist and deployment output must be new")
    prepared_manifest = json.loads((prepared / "manifest.json").read_text())
    if (
        prepared_manifest.get("schema")
        != "connectplay-triple-tile-cover-manifest-v1"
        or prepared_manifest.get("cases_count") != 430
        or prepared_manifest.get("rank_first") != 41
        or prepared_manifest.get("rank_last") != 470
        or prepared_manifest.get("run_budget")
        != {
            "seconds": 15,
            "max_states": 5_000_000,
            "minimize_states": 100_000,
            "max_rounds": 100_000,
        }
        or prepared_manifest.get("native_sha256") != digest(native)
    ):
        raise ValueError("triple prepared manifest scope differs")
    for relative, expected in prepared_manifest["required_tool_sha256"].items():
        if digest(ROOT / relative) != expected:
            raise ValueError("triple prepared tool binding differs before freeze")

    output.mkdir(parents=True)
    source_root = output / "source"
    source_root.mkdir()
    sources = [
        path
        for path in (ROOT / "src/connectplay").rglob("*.py")
        if "__pycache__" not in path.parts
    ]
    sources.extend(ROOT / name for name in TOOLS)
    for source in sources:
        copy_file(source, source_root / source.relative_to(ROOT))
    for source in sorted(prepared.rglob("*")):
        if source.is_file():
            copy_file(source, source_root / "prepared" / source.relative_to(prepared))
    copy_file(native, source_root / "native/wide-residual-control")
    for relative in EVIDENCE:
        copy_file(ROOT / relative, source_root / relative)
    native_audit = (ROOT / prepared_manifest["native_audit"]).resolve(strict=True)
    if native_audit.is_relative_to(ROOT):
        copy_file(native_audit, source_root / native_audit.relative_to(ROOT))
    else:
        raise ValueError("native audit must be below the repository root")
    for relative in EVIDENCE_TREES:
        for source in sorted((ROOT / relative).rglob("*")):
            if source.is_file() and "__pycache__" not in source.parts:
                copy_file(source, source_root / source.relative_to(ROOT))
    for source in sorted(VENDOR.rglob("*")):
        if (
            source.is_file()
            and "__pycache__" not in source.parts
            and source.suffix != ".pyc"
        ):
            copy_file(source, source_root / "vendor" / source.relative_to(VENDOR))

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
        raise ValueError("frozen triple deployment differs immediately after creation")

    archive_path = output / "source.tar.gz"
    write_archive(source_root, archive_path)
    deployment = {
        "schema": "connectplay-triple-tile-deployment-v1",
        "authorized_host": "amax77",
        "authorized_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "authorized_uid": 1000,
        "remote_root": "/home/amax/xzq",
        "remote_source_must_be_below": "/home/amax/xzq",
        "remote_run_must_be_below": "/home/amax/xzq",
        "cases": 430,
        "ranks": [41, 470],
        "workers": 8,
        "nice": 19,
        "cpus_per_child": 1,
        "address_limit_bytes_per_child": 8 * 1024**3,
        "memory_floor_bytes": 256 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "seconds_per_case": 15,
        "max_states": 5_000_000,
        "minimize_states": 100_000,
        "native_format": prepared_manifest["native_format"],
        "native_sha256": prepared_manifest["native_sha256"],
        "screen_sha256": prepared_manifest["screen_sha256"],
        "source_audit_sha256": prepared_manifest["source_audit_sha256"],
        "prepared_manifest_sha256": digest(prepared / "manifest.json"),
        "source_manifest_sha256": digest(source_manifest_path),
        "archive": archive_path.name,
        "archive_sha256": digest(archive_path),
        "archive_bytes": archive_path.stat().st_size,
        "runner": "source/tools/run_triple_tile_manifest.py",
        "auditor": "source/tools/audit_triple_tile_batch.py",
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
