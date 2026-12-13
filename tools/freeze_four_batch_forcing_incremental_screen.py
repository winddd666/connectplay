"""Freeze a self-contained three-domain incremental screen for amax77."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import tarfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw)


def parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != UTC.utcoffset(parsed):
        raise ValueError("stop time must be an explicit UTC timestamp")
    return parsed.astimezone(UTC)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--remote-source", required=True)
    parser.add_argument("--remote-run", required=True)
    parser.add_argument("--candidate-physical-cores", required=True)
    parser.add_argument("--soft-stop-utc", required=True)
    parser.add_argument("--hard-stop-utc", required=True)
    parser.add_argument("--boot-id", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new deployment directory is required")
    job_path = args.job.resolve(strict=True)
    job = read_json(job_path)
    remote_root = Path("/home/amax/xzq")
    remote_source = Path(args.remote_source)
    remote_run = Path(args.remote_run)
    candidate_cores = tuple(
        int(item) for item in args.candidate_physical_cores.split(",") if item
    )
    soft_stop = parse_utc(args.soft_stop_utc)
    hard_stop = parse_utc(args.hard_stop_utc)
    if (
        job.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or not job.get("tasks")
        or job.get("scheduled_counts")
        != dict(sorted(Counter(row.get("domain") for row in job["tasks"]).items()))
        or any(row.get("domain") not in {"paired", "triple", "four"} for row in job["tasks"])
        or [row.get("task_index") for row in job["tasks"]]
        != list(range(len(job["tasks"])))
        or len(job.get("types", [])) != 518
        or len(job.get("prior_types", [])) != 267
        or not candidate_cores
        or len(set(candidate_cores)) != len(candidate_cores)
        or not set(candidate_cores) <= {1, 5, 6, 8, 9, 14}
        or remote_source.parent != remote_root
        or remote_run.parent != remote_root
        or remote_source == remote_run
        or hard_stop.timestamp() - soft_stop.timestamp() != 60
        or soft_stop <= datetime.now(UTC)
        or len(args.boot_id) != 36
    ):
        raise ValueError("incremental screen job identity differs")

    sources: dict[Path, Path] = {}

    def add(relative: str | Path, archive_relative: str | Path | None = None):
        source = (ROOT / relative).resolve(strict=True)
        if not source.is_relative_to(ROOT) or not source.is_file():
            raise ValueError(f"screen source path escaped project: {relative}")
        target = Path(archive_relative) if archive_relative else source.relative_to(ROOT)
        previous = sources.setdefault(target, source)
        if previous != source:
            raise ValueError(f"two source files map to {target}")

    def add_tree(relative: str | Path):
        root = (ROOT / relative).resolve(strict=True)
        if not root.is_relative_to(ROOT) or not root.is_dir():
            raise ValueError(f"screen source tree escaped project: {relative}")
        for path in sorted(root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                add(path.relative_to(ROOT))

    if not job_path.is_file():
        raise ValueError("incremental screen job is unavailable")
    sources[Path("prepared/job.json.gz")] = job_path
    add_tree("src/connectplay")
    for path in sorted((ROOT / "tools").glob("*.py")):
        add(path.relative_to(ROOT))
    for key, relative in job["dependencies"]["roots"].items():
        if key.endswith("_sha256"):
            continue
        candidate = ROOT / relative
        if candidate.is_dir():
            add_tree(relative)
        else:
            add(relative)
    for task in job["tasks"]:
        if task["domain"] == "four":
            add(task["exact_result"])
    for binding in (
        job["library"],
        job["dependencies"]["prior_screen"],
        job["dependencies"]["prior_screen"]["prior_library"],
        job["dependencies"]["four_exact"],
    ):
        for key, value in binding.items():
            if isinstance(value, str) and key in {
                "manifest",
                "audit",
                "catalog",
                "top12_manifest",
                "top12_audit",
                "ranks13_899_audit",
                "parent_audit",
            }:
                add(value)

    vendor = ROOT / ".venv/lib/python3.12/site-packages/z3"
    if not vendor.is_dir():
        vendor = ROOT / "vendor/z3"
    if not vendor.is_dir():
        raise ValueError("z3 vendor source is unavailable")
    for path in sorted(vendor.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            sources[Path("vendor") / path.relative_to(vendor.parent)] = path

    launch_spec = {
        "schema": "connectplay-four-batch-incremental-launch-spec-v1",
        "authorized_host": "amax77",
        "remote_source": str(remote_source),
        "remote_run": str(remote_run),
        "candidate_physical_cores": list(candidate_cores),
        "nice": 19,
        "address_limit_bytes": 4 * 1024**3,
        "memory_floor_bytes": 128 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "soft_stop_utc": soft_stop.isoformat().replace("+00:00", "Z"),
        "hard_stop_utc": hard_stop.isoformat().replace("+00:00", "Z"),
        "boot_id": args.boot_id,
        "job_sha256": digest(job_path),
        "no_delete_operations": True,
    }
    launch_spec_raw = (json.dumps(launch_spec, indent=2) + "\n").encode()
    generated = {Path("prepared/launch-spec.json"): launch_spec_raw}
    file_hashes = {
        str(relative): digest(source)
        for relative, source in sorted(sources.items())
    }
    file_hashes.update(
        (str(relative), hashlib.sha256(raw).hexdigest())
        for relative, raw in sorted(generated.items())
    )
    source_manifest_raw = (json.dumps(file_hashes, indent=2) + "\n").encode()
    source_manifest_sha = hashlib.sha256(source_manifest_raw).hexdigest()
    args.output.mkdir(parents=True)
    archive = args.output / "source.tar.gz"
    with (
        archive.open("xb") as raw_stream,
        gzip.GzipFile(
            filename="", mode="wb", compresslevel=9, mtime=0, fileobj=raw_stream
        ) as compressed_stream,
        tarfile.open(fileobj=compressed_stream, mode="w") as stream,
    ):
        for relative, source in sorted(sources.items()):
            info = stream.gettarinfo(str(source), arcname=f"source/{relative}")
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            with source.open("rb") as handle:
                stream.addfile(info, handle)
        for relative, raw in sorted(generated.items()):
            info = tarfile.TarInfo(f"source/{relative}")
            info.size = len(raw)
            info.mode = 0o644
            info.mtime = info.uid = info.gid = 0
            stream.addfile(info, io.BytesIO(raw))
        info = tarfile.TarInfo("source/source-manifest.json")
        info.size = len(source_manifest_raw)
        info.mode = 0o644
        info.mtime = info.uid = info.gid = 0
        stream.addfile(info, io.BytesIO(source_manifest_raw))

    record = {
        "schema": "connectplay-four-batch-incremental-deployment-v1",
        "authorized_host": "amax77",
        "remote_source": str(remote_source),
        "remote_run": str(remote_run),
        "job_sha256": digest(job_path),
        "library_manifest_sha256": job["library"]["manifest_sha256"],
        "library_audit_sha256": job["library"]["audit_sha256"],
        "types": len(job["types"]),
        "prior_types_cold_checked_per_case": len(job["prior_types"]),
        "scheduled_counts": job["scheduled_counts"],
        "minimum_workers": 1,
        "maximum_workers": len(candidate_cores),
        "candidate_physical_cores": list(candidate_cores),
        "excluded_physical_cores": [
            cpu for cpu in range(32) if cpu not in candidate_cores
        ],
        "dynamic_idle_physical_cores": f"1..{len(candidate_cores)}",
        "nice": 19,
        "address_limit_bytes": 4 * 1024**3,
        "memory_floor_bytes": 128 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "soft_stop_utc": launch_spec["soft_stop_utc"],
        "hard_stop_utc": launch_spec["hard_stop_utc"],
        "launch_spec_sha256": hashlib.sha256(launch_spec_raw).hexdigest(),
        "source_manifest_sha256": source_manifest_sha,
        "archive": archive.name,
        "archive_sha256": digest(archive),
        "archive_bytes": archive.stat().st_size,
        "no_delete_operations": True,
    }
    deployment = args.output / "deployment.json"
    deployment.write_text(json.dumps(record, indent=2) + "\n")
    print(
        json.dumps(
            {
                "files": len(file_hashes),
                "source_manifest_sha256": source_manifest_sha,
                "archive_sha256": record["archive_sha256"],
                "archive_bytes": record["archive_bytes"],
                "deployment_sha256": digest(deployment),
            }
        )
    )


if __name__ == "__main__":
    main()
