"""Freeze the accepted width-10 alternating-diagonal search for amax77."""

import argparse
import gzip
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE_EVIDENCE = ROOT / "certificates/defense-pairing-dfpn-portfolio-v2"
NATIVE_ACCEPTANCE = NATIVE_EVIDENCE / "acceptance.json"
NATIVE = NATIVE_EVIDENCE / "pairing-dfpn-portfolio-static"
GEOMETRY_EVIDENCE = ROOT / "certificates/defense-strip-geometry-v1"
GEOMETRY_ACCEPTANCE = GEOMETRY_EVIDENCE / "diagonal-wrapper-acceptance-v1.json"
VENDOR = (
    ROOT / "certificates/defense-twelve-cell-frontier-v1/deployment-v4/source/vendor"
)
TOOLS = (
    "tools/audit_strip_diagonal_batch.py",
    "tools/freeze_strip_diagonal_deployment.py",
    "tools/local_game_pairing_dfpn_v2.cpp",
    "tools/residual_pairing.hpp",
    "tools/run_strip_diagonal_manifest.py",
    "tools/solve_strip_diagonal_periodic.py",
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
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error("deployment output must be new")
    native_acceptance = json.loads(NATIVE_ACCEPTANCE.read_text())
    geometry_acceptance = json.loads(GEOMETRY_ACCEPTANCE.read_text())
    if (
        native_acceptance.get("accepted") is not True
        or native_acceptance.get("build", {}).get("binary_sha256")
        != "b6fe59509c2bb1412d2bbb17fa1a72c5e786ca62eb2ab98928284855cd7888db"
        or digest(NATIVE) != native_acceptance["build"]["binary_sha256"]
        or any(
            digest(ROOT / name) != row["sha256"]
            for name, row in native_acceptance["sources"].items()
        )
        or geometry_acceptance.get("accepted") is not True
        or any(
            digest(ROOT / name) != expected
            for name, expected in geometry_acceptance["sources"].items()
        )
    ):
        raise ValueError("accepted native or diagonal geometry evidence differs")
    output.mkdir(parents=True)
    source_root = output / "source"
    source_root.mkdir()
    for source in sorted((ROOT / "src/connectplay").glob("*.py")):
        copy_file(source, source_root / source.relative_to(ROOT))
    for relative in native_acceptance["sources"]:
        source = ROOT / relative
        copy_file(source, source_root / source.relative_to(ROOT))
    for relative in TOOLS:
        copy_file(ROOT / relative, source_root / relative)
    for source in sorted(VENDOR.rglob("*")):
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
            copy_file(source, source_root / "vendor" / source.relative_to(VENDOR))
    copy_file(NATIVE_ACCEPTANCE, source_root / "native-acceptance.json")
    copy_file(GEOMETRY_ACCEPTANCE, source_root / "geometry-acceptance.json")
    copy_file(NATIVE, source_root / "native/pairing-dfpn-portfolio-static")
    matrix = {
        "schema": "connectplay-strip-diagonal-budget-v1",
        "purpose": "decide the unique surviving width-10 periodic maximal-corner assignment",
        "cases": [
            {
                "name": f"strip-10-diagonal-a-nodes{nodes:03d}-seed{seed:03d}",
                "width": 10,
                "corner_class": "diagonal-a",
                "max_states": 1_000_000_000,
                "seconds": 7200,
                "pairing_nodes": nodes,
                "order_seed": seed,
            }
            for nodes in (0, 32)
            for seed in (0, 8)
        ],
        "unknown_remains_inconclusive": True,
        "positive_requires_full_python_replay_and_geometric_coverage": True,
    }
    matrix_path = source_root / "matrix.json"
    matrix_path.write_text(json.dumps(matrix, indent=2) + "\n")
    files = sorted(path for path in source_root.rglob("*") if path.is_file())
    source_manifest = {
        str(path.relative_to(source_root)): digest(path) for path in files
    }
    manifest_path = source_root / "source-manifest.json"
    manifest_path.write_text(json.dumps(source_manifest, indent=2, sort_keys=True) + "\n")
    if any(
        digest(source_root / relative) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen strip deployment differs after creation")
    archive_path = output / "source.tar.gz"
    write_archive(source_root, archive_path)
    deployment = {
        "schema": "connectplay-strip-diagonal-budget-deployment-v2",
        "authorized_host": "amax77",
        "authorized_hostname": "amax",
        "authorized_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "authorized_uid": 1000,
        "remote_source_must_be_below": "/home/amax/xzq",
        "remote_run_must_be_below": "/home/amax/xzq",
        "widths": [10],
        "corner_allocations": ["alternating-diagonal-a-b"],
        "cases": 4,
        "workers": 4,
        "nice": 19,
        "cpus_per_child": 1,
        "address_limit_bytes_per_child": 64 * 1024**3,
        "memory_floor_bytes": 256 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "load_limit_fraction": 0.75,
        "maximum_selected_cpu_busy_fraction": 0.2,
        "seconds_per_case": 7200,
        "max_states": 1_000_000_000,
        "pairing_nodes": [0, 32],
        "order_seeds": [0, 8],
        "reserved_cpus": [
            0, 1, 2, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15, 16, 17,
            18, 20, 21, 22, 23, 26, 31,
        ],
        "soft_stop_utc": "2026-09-06T11:59:00Z",
        "hard_deadline_utc": "2026-09-06T12:00:00Z",
        "native_sha256": digest(NATIVE),
        "native_source_sha256": digest(
            ROOT / "tools/local_game_pairing_dfpn_v2.cpp"
        ),
        "native_acceptance_sha256": digest(NATIVE_ACCEPTANCE),
        "geometry_acceptance_sha256": digest(GEOMETRY_ACCEPTANCE),
        "source_manifest_sha256": digest(manifest_path),
        "matrix_sha256": digest(matrix_path),
        "archive": archive_path.name,
        "archive_sha256": digest(archive_path),
        "archive_bytes": archive_path.stat().st_size,
        "runner": "source/tools/run_strip_diagonal_manifest.py",
        "cold_auditor": "source/tools/audit_strip_diagonal_batch.py",
        "unknown_is_not_exclusion": True,
        "no_delete_operations": True,
    }
    deployment_path = output / "deployment.json"
    deployment_path.write_text(json.dumps(deployment, indent=2) + "\n")
    print(
        json.dumps(
            {
                "files": len(source_manifest),
                "archive_sha256": deployment["archive_sha256"],
                "archive_bytes": deployment["archive_bytes"],
                "source_manifest_sha256": deployment["source_manifest_sha256"],
                "matrix_sha256": deployment["matrix_sha256"],
                "deployment_sha256": digest(deployment_path),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
