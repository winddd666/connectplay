"""Deterministically freeze the additive six-shard paired forcing experiment."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path


def build(excluded: list[int]) -> tuple[dict[str, bytes], dict]:
    root = Path(__file__).resolve().parents[1]
    names = [
        "tools/control_paired_large_shards_v1.py",
        "tools/mine_paired_large_forcing_shard.py",
        "tools/mine_paired_large_forcing_survivors.py",
        "src/connectplay/__init__.py",
        "src/connectplay/game.py",
        "src/connectplay/short_forcing.py",
        "src/connectplay/immutable_records.py",
    ]
    files = {name: (root / name).read_bytes() for name in names}
    files["tools/__init__.py"] = b'"""Frozen paired shard tool package."""\n'
    remote = "/home/amax/xzq"
    plan = json.loads(
        (
            root / "certificates/defense-paired-safe-transport-v1/large-type-followup-v1/"
            "shard-plan-local-r1/run.json"
        ).read_text()
    )
    fields = (
        "source_run_sha256",
        "screen_hashes_sha256",
        "base_miner_sha256",
        "shard_tool_sha256",
        "tasks_sha256",
        "total_raw_classes",
    )
    manifest = {
        "schema": "connectplay-paired-large-shard-deployment-manifest-v1",
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())},
        "snapshot": remote + "/connectplay-paired-retry-forcing-mining-v1-20260906-r1",
        "survivors": remote
        + "/connectplay-paired-large-shards-v1-20260906-source-r1/survivors.json",
        "screen_snapshot": remote
        + "/connectplay-paired-large-forcing-survivors-v1-20260906-run-r3",
        "run_root": remote + "/connectplay-paired-large-shards-v1-20260906-run-r1",
        "ranges": [[5, 128], [128, 250], [250, 373], [373, 495], [495, 617], [617, 739]],
        "expected_identity": {key: plan[key] for key in fields},
        "candidate_physical_cpus": [
            cpu for cpu in [16, 17, 18, 19, 21, 22, 23, 24, 25, 26] if cpu not in excluded
        ],
        "excluded_upper_physical_cpus": sorted(excluded),
        "maximum_active_shards": 4,
        "workers_per_shard": 1,
        "nice": 19,
        "address_space_limit_per_process": 24 * 1024**3,
        "memory_floor_bytes": 128 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "soft_stop_utc": "2026-09-06T22:03:00Z",
        "hard_stop_utc": "2026-09-06T22:08:00Z",
        "scope": (
            "Additive partial intervals. Existing run-r3 is read only and continues "
            "independently; any later overlapping results must be merged by canonical "
            "index, candidate_sha256 and raw_key_sha256."
        ),
        "checkpoint_policy": (
            "Completed items resume with candidate and raw key binding. "
            "Partial files preserved. No delete commands."
        ),
    }
    survivor = (
        root
        / "certificates/defense-paired-safe-transport-v1/large-type-followup-v1"
        / "combined-survivor-models-v1.json"
    )
    files["survivors.json"] = survivor.read_bytes()
    manifest["files"]["survivors.json"] = hashlib.sha256(files["survivors.json"]).hexdigest()
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return files, manifest


def archive(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
    return gzip.compress(buffer.getvalue(), mtime=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--excluded-upper-cpus", required=True)
    args = parser.parse_args()
    excluded = [int(value) for value in args.excluded_upper_cpus.split(",")]
    files, manifest = build(excluded)
    first = archive(files)
    second_files, second_manifest = build(excluded)
    if first != archive(second_files) or manifest != second_manifest:
        raise RuntimeError("deterministic refreeze differs")
    args.output.mkdir()
    for name, data in files.items():
        path = args.output / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    with (args.output / "source.tar.gz").open("xb") as stream:
        stream.write(first)
    acceptance = {
        "schema": "connectplay-paired-large-shard-refreeze-v1",
        "deterministic_refreeze_equal": True,
        "archive_sha256": hashlib.sha256(first).hexdigest(),
        "manifest_sha256": hashlib.sha256(files["manifest.json"]).hexdigest(),
        "controller_sha256": manifest["files"]["tools/control_paired_large_shards_v1.py"],
        "shard_sha256": manifest["files"]["tools/mine_paired_large_forcing_shard.py"],
    }
    with (args.output / "acceptance.json").open("x") as stream:
        json.dump(acceptance, stream, indent=2)
        stream.write("\n")
    print(json.dumps(acceptance, indent=2))


if __name__ == "__main__":
    main()
