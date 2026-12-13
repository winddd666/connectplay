"""Freeze one-core compact-DFPN follow-up packages from the accepted r2 source."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import tarfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "certificates/defense-strip-diagonal-compact-v1/deployment-r2/source"
OUTPUT_ROOT = ROOT / "certificates/defense-strip-diagonal-compact-v1"
NATIVE_SHA256 = "2767ee091a7cfbe91aa7060ddd30d93a7390041c4493f6fb8de45db25ba6be82"
SOURCE_SHA256 = "28a8cf1de27e9431df05f2997c36653df453f9b7e990e3c234133d147b38acc7"
ACCEPTANCE_SHA256 = "22c686e616bfbeec3dc733f53eccd531e76c956a3e1904660258463abab73588"
RESERVED_CPUS = (
    1, 5, 6, 7, 9, 10, 11, 12, 13, 16, 17, 18, 19, 23, 24, 25, 26,
    27, 28, 29, 30, 31, 33, 37, 38, 39, 41, 42, 43, 44, 45, 48, 49,
    50, 51, 55, 56, 57, 58, 59, 60, 61, 62, 63,
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n")


def source_manifest(source: Path) -> dict[str, str]:
    return {
        str(path.relative_to(source)): digest(path)
        for path in sorted(source.rglob("*"))
        if path.is_file() and path.name != "source-manifest.json"
    }


def deterministic_archive(source: Path, output: Path) -> None:
    with (
        output.open("xb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as archive,
    ):
        for path in sorted((source, *source.rglob("*"))):
            relative = Path("source") / path.relative_to(source)
            info = archive.gettarinfo(str(path), arcname=str(relative))
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            info.mtime = 0
            if path.is_file():
                with path.open("rb") as stream:
                    archive.addfile(info, stream)
            else:
                archive.addfile(info)


def freeze(
    revision: str,
    width: int,
    seed: int,
    seconds: int,
    extra_free_physical: int | None = None,
    memory_floor_gib: int = 128,
    pairing_nodes: int = 32,
    soft_stop_utc: str = "2026-09-06T15:59:00Z",
    hard_deadline_utc: str = "2026-09-06T16:00:00Z",
    address_limit_gib: int = 256,
) -> dict:
    destination = OUTPUT_ROOT / f"deployment-{revision}"
    if destination.exists():
        raise FileExistsError(destination)
    source = destination / "source"
    shutil.copytree(TEMPLATE, source)

    name = (
        f"strip-{width:02d}-diagonal-a-nodes{pairing_nodes:03d}-seed{seed:03d}"
    )
    matrix = {
        "schema": "connectplay-strip-diagonal-wide-budget-v1",
        "purpose": (
            f"exact width-{width} diagonal A follow-up with pairing nodes "
            f"{pairing_nodes} and order seed {seed} "
            "using the independently differential-checked compact memo backend"
        ),
        "cases": [
            {
                "name": name,
                "width": width,
                "corner_class": "diagonal-a",
                "max_states": 1_000_000_000,
                "seconds": seconds,
                "pairing_nodes": pairing_nodes,
                "order_seed": seed,
            }
        ],
        "unknown_remains_inconclusive": True,
        "positive_requires_full_python_replay_and_geometric_coverage": True,
    }
    write_json(source / "matrix.json", matrix)

    runner_path = source / "tools/run_strip_diagonal_wide_manifest.py"
    runner = runner_path.read_text()
    reserved_cpus = tuple(
        cpu
        for cpu in RESERVED_CPUS
        if extra_free_physical is None
        or cpu not in (extra_free_physical, extra_free_physical + 32)
    )
    soft_stop_expression = (
        "SOFT_STOP_EPOCH = datetime.fromisoformat("
        f"{soft_stop_utc!r}.replace('Z', '+00:00')).timestamp()"
    )
    hard_deadline_expression = (
        "HARD_DEADLINE_EPOCH = datetime.fromisoformat("
        f"{hard_deadline_utc!r}.replace('Z', '+00:00')).timestamp()"
    )
    reserved_marker = (
        "RESERVED_CPUS = frozenset((1, 5, 6, 7, 9, 10, 11, 12, 13, 16, 17, "
        "18, 19, 23, 24, 25, 26, 27, 28, 29, 30, 31, 33, 37, 38, 39, 41, 42, "
        "43, 44, 45, 48, 49, 50, 51, 55, 56, 57, 58, 59, 60, 61, 62, 63))"
    )
    replacements = {
        '"""Run width-11/14 alternating-diagonal searches on spare amax77 CPUs."""':
            f'"""Run the compact width-{width}, seed-{seed} follow-up on one spare amax77 CPU."""',
        "SECONDS = 5400": f"SECONDS = {seconds}",
        "MEMORY_FLOOR = 256 * 1024**3":
            f"MEMORY_FLOOR = {memory_floor_gib} * 1024**3",
        "ADDRESS_LIMIT = 256 * 1024**3":
            f"ADDRESS_LIMIT = {address_limit_gib} * 1024**3",
        "SOFT_STOP_EPOCH = datetime(2026, 9, 6, 14, 59, tzinfo=UTC).timestamp()":
            soft_stop_expression,
        "HARD_DEADLINE_EPOCH = datetime(2026, 9, 6, 15, 0, tzinfo=UTC).timestamp()":
            hard_deadline_expression,
        'EXPECTED_CASES = (("strip-11-diagonal-a-nodes032-seed008", 11, 32, 8),)':
            f'EXPECTED_CASES = (("{name}", {width}, {pairing_nodes}, {seed}),)',
        "load_limit = max(24.0, 0.75 * len(os.sched_getaffinity(0)))":
            "load_limit = max(48.0, 0.95 * len(os.sched_getaffinity(0)))",
        'row.get("order_seed") not in (0, 8)':
            'row.get("order_seed") not in (0, 1, 8)',
        reserved_marker: f"RESERVED_CPUS = frozenset({reserved_cpus!r})",
        '"widths": [11],': f'"widths": [{width}],',
        '"order_seeds": [8],': f'"order_seeds": [{seed}],',
    }
    for old, new in replacements.items():
        if runner.count(old) != 1:
            raise ValueError(f"runner template marker count differs: {old!r}")
        runner = runner.replace(old, new)
    runner_path.write_text(runner)

    manifest_path = source / "source-manifest.json"
    manifest = source_manifest(source)
    write_json(manifest_path, manifest)
    source_manifest_sha = digest(manifest_path)
    if any(digest(source / relative) != expected for relative, expected in manifest.items()):
        raise AssertionError("new source manifest did not verify")
    if (
        digest(source / "native/pairing-dfpn-portfolio-static") != NATIVE_SHA256
        or digest(source / "tools/local_game_pairing_dfpn_v2.cpp") != SOURCE_SHA256
        or digest(source / "compact-acceptance.json") != ACCEPTANCE_SHA256
    ):
        raise ValueError("accepted compact inputs differ")

    archive_name = f"connectplay-strip-diagonal-compact-v1-20260906-{revision}.tar.gz"
    archive_path = destination / archive_name
    deterministic_archive(source, archive_path)
    archive_sha = digest(archive_path)
    remote_source = f"/home/amax/xzq/connectplay-strip-diagonal-compact-v1-20260906-{revision}"
    remote_run = f"/home/amax/xzq/connectplay-strip-diagonal-compact-v1-20260906-run-{revision}"
    deployment = {
        "schema": "connectplay-strip-diagonal-compact-deployment-v1",
        "authorized_host": "amax77",
        "remote_source": remote_source,
        "remote_run": remote_run,
        "widths": [width],
        "pairing_nodes": [pairing_nodes],
        "order_seeds": [seed],
        "workers": 1,
        "nice": 19,
        "reserved_cpus": list(reserved_cpus),
        "address_limit_bytes_per_child": address_limit_gib * 1024**3,
        "memory_floor_bytes": memory_floor_gib * 1024**3,
        "seconds_per_case": seconds,
        "max_states": 1_000_000_000,
        "soft_stop_utc": soft_stop_utc,
        "hard_deadline_utc": hard_deadline_utc,
        "native_sha256": NATIVE_SHA256,
        "native_source_sha256": SOURCE_SHA256,
        "compact_acceptance_sha256": ACCEPTANCE_SHA256,
        "source_manifest_sha256": source_manifest_sha,
        "matrix_sha256": digest(source / "matrix.json"),
        "runner_sha256": digest(runner_path),
        "archive": archive_name,
        "archive_sha256": archive_sha,
        "archive_bytes": archive_path.stat().st_size,
        "unknown_is_not_exclusion": True,
        "no_delete_operations": True,
    }
    write_json(destination / "deployment.json", deployment)
    return deployment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("--width", type=int, required=True, choices=range(11, 17))
    parser.add_argument("--seed", type=int, required=True, choices=(0, 1, 8))
    parser.add_argument("--seconds", type=int, default=3000)
    parser.add_argument("--extra-free-physical", type=int, choices=range(32))
    parser.add_argument("--memory-floor-gib", type=int, default=128, choices=range(128, 901))
    parser.add_argument("--pairing-nodes", type=int, default=32, choices=(0, 32))
    parser.add_argument("--soft-stop-utc", default="2026-09-06T15:59:00Z")
    parser.add_argument("--hard-deadline-utc", default="2026-09-06T16:00:00Z")
    parser.add_argument("--address-limit-gib", type=int, default=256, choices=range(64, 257))
    args = parser.parse_args()
    try:
        soft_stop = datetime.fromisoformat(args.soft_stop_utc.replace("Z", "+00:00"))
        hard_deadline = datetime.fromisoformat(
            args.hard_deadline_utc.replace("Z", "+00:00")
        )
    except ValueError:
        parser.error("deadline is not an ISO-8601 timestamp")
    authorization_stop = datetime(2026, 9, 6, 22, 8, tzinfo=UTC)
    if (
        not args.revision.startswith("r")
        or not 60 <= args.seconds <= 21_600
        or soft_stop.tzinfo is None
        or hard_deadline.tzinfo is None
        or not soft_stop < hard_deadline <= authorization_stop
        or (hard_deadline - soft_stop).total_seconds() > 120
    ):
        parser.error("revision or seconds is outside the accepted follow-up range")
    result = freeze(
        args.revision,
        args.width,
        args.seed,
        args.seconds,
        args.extra_free_physical,
        args.memory_floor_gib,
        args.pairing_nodes,
        args.soft_stop_utc,
        args.hard_deadline_utc,
        args.address_limit_gib,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
