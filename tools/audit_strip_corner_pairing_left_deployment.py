"""Cold-audit the frozen width-11 uniform-left amax77 deployment package."""

from __future__ import annotations

import argparse
import hashlib
import json
import tarfile
from datetime import UTC, datetime
from pathlib import Path

from connectplay.immutable_records import write_record

PROJECT = Path(__file__).resolve().parents[1]
BASE = (
    PROJECT
    / "certificates/defense-strip-corner-pairing-v1/deployment-amax77-r7/source"
)
REPLACED = {"matrix.json", "tools/run_strip_corner_pairing_manifest.py"}


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return digest_bytes(path.read_bytes())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deployment", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.deployment.resolve(strict=True)
    source = root / "source"
    manifest_path = source / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    actual = {
        str(path.relative_to(source)): digest(path)
        for path in sorted(item for item in source.rglob("*") if item.is_file())
        if path != manifest_path
    }
    if actual != manifest:
        raise ValueError("source directory differs from manifest")

    base_manifest = json.loads((BASE / "source-manifest.json").read_text())
    if set(manifest) != set(base_manifest):
        raise ValueError("frozen dependency closure changed")
    changed = sorted(key for key in manifest if manifest[key] != base_manifest[key])
    if changed != sorted(REPLACED):
        raise ValueError(f"unexpected change from accepted r7 package: {changed}")

    archive_path = root / "source.tar.gz"
    refreeze_path = root / "source-refreeze.tar.gz"
    if archive_path.read_bytes() != refreeze_path.read_bytes():
        raise ValueError("deterministic refreeze differs")
    archived = {}
    with tarfile.open(archive_path, "r:gz") as archive:
        members = [member for member in archive.getmembers() if member.isfile()]
        for member in members:
            if not member.name.startswith("source/"):
                raise ValueError("archive path escapes frozen source")
            relative = member.name.removeprefix("source/")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("archive member cannot be read")
            archived[relative] = digest_bytes(stream.read())
    expected_archived = {**manifest, "source-manifest.json": digest(manifest_path)}
    if archived != expected_archived:
        raise ValueError("archive contents differ from frozen source")

    matrix = json.loads((source / "matrix.json").read_text())
    expected_case = {
        "name": "width11-left-nodes032-seed008",
        "width": 11,
        "corner": "left",
        "pairing_nodes": 32,
        "order_seed": 8,
        "max_states": 1_000_000_000,
        "seconds": 15_000,
    }
    if (
        matrix.get("cases") != [expected_case]
        or matrix.get("soft_stop_utc") != "2026-09-06T22:03:00Z"
        or matrix.get("hard_stop_utc") != "2026-09-06T22:08:00Z"
        or matrix.get("unknown_is_inconclusive") is not True
    ):
        raise ValueError("left matrix differs")

    runner_path = source / "tools/run_strip_corner_pairing_manifest.py"
    runner = runner_path.read_text()
    required = (
        'AMAX_ROOT = Path("/home/amax/xzq")',
        "CANDIDATE_PHYSICAL_CPUS = (23,)",
        "MEMORY_FLOOR = 128 * 1024**3",
        "DISK_FLOOR = 100 * 1024**3",
        '"corner": "left"',
        '"max_states": 10_000_000',
        'row.get("corner") != "left"',
        'row.get("seconds") != 15_000',
        '"PYTHONNOUSERSITE": "1"',
        '"PYTHONDONTWRITEBYTECODE": "1"',
        '"/usr/bin/nice"',
        '"19"',
        '"/usr/bin/taskset"',
        '"--as={ADDRESS_LIMIT}:{ADDRESS_LIMIT}"',
    )
    if any(token not in runner for token in required):
        raise ValueError("required guard or left identity missing")
    forbidden = (".unlink(", "rmtree(", "os.remove(", "shutil.move(", "rm -")
    if any(token in runner for token in forbidden):
        raise ValueError("runner contains a destructive operation")

    report = {
        "schema": "connectplay-strip-corner-left-deployment-acceptance-v1",
        "created_utc": datetime.now(UTC).isoformat(),
        "verified": True,
        "deployment": str(root.relative_to(PROJECT)),
        "archive_sha256": digest(archive_path),
        "refreeze_sha256": digest(refreeze_path),
        "manifest_sha256": digest(manifest_path),
        "matrix_sha256": digest(source / "matrix.json"),
        "runner_sha256": digest(runner_path),
        "archive_file_count": len(archived),
        "manifest_file_count": len(manifest),
        "changed_from_r7": changed,
        "case": expected_case,
        "resource_guards": {
            "physical_cpu": 23,
            "smt_sibling": 55,
            "nice": 19,
            "memory_floor_gib": 128,
            "disk_floor_gib": 100,
            "address_limit_gib": 160,
        },
        "auditor_sha256": digest(Path(__file__)),
        "boundary": (
            "This accepts the immutable package before launch. Terminal safe or unsafe "
            "still requires a separate cold proof replay; unknown is inconclusive."
        ),
    }
    print(json.dumps({"sha256": write_record(args.output, report)}))


if __name__ == "__main__":
    main()
