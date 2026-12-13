"""Roll an amax77 screen through resumable, supervised immutable windows."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

AMAX_ROOT = Path("/home/amax/xzq")
BUILDER = Path(__file__).resolve().parents[1]
PYTHON = Path(
    "/home/amax/.local/share/uv/python/"
    "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
ALLOWED_CORES = {1, 5, 6, 8, 9, 14}
FINALIZATION_MARGIN = timedelta(minutes=5)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError("an explicit UTC timestamp is required")
    return parsed.astimezone(UTC)


def utc_text(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def stop_schedule(initial_hard: datetime, final_hard: datetime) -> list[datetime]:
    compute_final = final_hard - FINALIZATION_MARGIN
    answer = []
    current = initial_hard
    while current < compute_final:
        current = min(current + timedelta(hours=1), compute_final)
        answer.append(current)
    return answer


def read_json(path: Path) -> dict:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw)


def verify_source(source: Path, expected_manifest_sha: str) -> int:
    raw = (source / "source-manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_manifest_sha:
        raise ValueError("controller builder manifest differs")
    manifest = json.loads(raw)
    for relative, expected in manifest.items():
        candidate = (source / relative).resolve(strict=True)
        if not candidate.is_relative_to(source) or digest(candidate) != expected:
            raise ValueError(f"controller builder source differs: {relative}")
    return len(manifest)


def process_start_ticks(pid: int) -> int:
    fields = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return int(fields[19])


def process_matches(pid: int, start_ticks: int, run: Path) -> bool:
    try:
        command = (Path("/proc") / str(pid) / "cmdline").read_bytes()
        observed_start = process_start_ticks(pid)
    except (FileNotFoundError, ProcessLookupError):
        return False
    return observed_start == start_ticks and str(run).encode() in command


def run_checked(command: list[str], environment: dict[str, str]) -> str:
    completed = subprocess.run(
        command,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=environment,
    )
    return completed.stdout


def archive_snapshot(snapshot: Path) -> tuple[Path, str]:
    archive = snapshot.with_name(snapshot.name + "-complete.tar.gz")
    with archive.open("xb") as raw:
        with gzip.GzipFile(filename="", mode="wb", mtime=0, fileobj=raw) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as stream:
                for path in sorted(snapshot.rglob("*")):
                    if not path.is_file():
                        continue
                    info = stream.gettarinfo(
                        str(path), arcname=f"{snapshot.name}/{path.relative_to(snapshot)}"
                    )
                    info.uid = info.gid = info.mtime = 0
                    info.uname = info.gname = ""
                    with path.open("rb") as handle:
                        stream.addfile(info, handle)
    return archive, digest(archive)


def append_event(stream, event: dict) -> None:
    event = {"event_utc": utc_text(datetime.now(UTC)), **event}
    stream.write(json.dumps(event, sort_keys=True) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def assert_window_disposition(exit_record: dict, snapshot: dict) -> str:
    """Return complete/resume, rejecting an unfinished natural worker exit."""
    completed = snapshot.get("completed")
    tasks = snapshot.get("tasks")
    if not isinstance(completed, int) or not isinstance(tasks, int) or completed > tasks:
        raise ValueError("snapshot completion counts differ")
    reason = exit_record.get("reason")
    if reason not in {
        "time_window_elapsed", "worker_exited", "memory_guard", "disk_guard",
        "smt_sibling_guard",
    }:
        raise RuntimeError("supervised immutable run exit reason differs")
    if completed == tasks:
        return "complete"
    if reason == "worker_exited":
        raise RuntimeError("immutable worker exited before completing all tasks")
    return "resume"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stream", required=True, choices=("r9", "r10"))
    parser.add_argument("--controller-root", type=Path)
    parser.add_argument("--initial-source", type=Path)
    parser.add_argument("--initial-run", type=Path)
    parser.add_argument("--initial-job-sha256")
    parser.add_argument("--builder-manifest-sha256")
    parser.add_argument("--candidate-physical-cores", required=True)
    parser.add_argument("--four-rank-min", type=int)
    parser.add_argument("--four-rank-max", type=int)
    parser.add_argument("--four-rank-order", choices=("ascending", "descending"), required=True)
    parser.add_argument("--initial-hard-stop-utc", required=True)
    parser.add_argument("--final-hard-stop-utc", required=True)
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()
    cores = tuple(int(item) for item in args.candidate_physical_cores.split(","))
    initial_hard = parse_utc(args.initial_hard_stop_utc)
    final_hard = parse_utc(args.final_hard_stop_utc)
    schedule = stop_schedule(initial_hard, final_hard)
    expected = (1, 5, 6, 9) if args.stream == "r9" else (8, 14)
    expected_partition = (None, 749) if args.stream == "r9" else (750, None)
    compute_final = final_hard - FINALIZATION_MARGIN
    if (
        cores != expected
        or (args.four_rank_min, args.four_rank_max) != expected_partition
        or args.four_rank_order != "ascending"
        or not set(cores) <= ALLOWED_CORES
        or initial_hard >= final_hard
        or not schedule
    ):
        raise ValueError("controller core partition or stop schedule differs")
    if args.plan_only:
        print(json.dumps({"stream": args.stream, "stops": list(map(utc_text, schedule))}))
        return
    if any(
        value is None
        for value in (
            args.controller_root,
            args.initial_source,
            args.initial_run,
            args.initial_job_sha256,
            args.builder_manifest_sha256,
        )
    ):
        parser.error("controller paths and hashes are required outside plan-only mode")
    controller_root = args.controller_root
    current_source = args.initial_source
    current_run = args.initial_run
    if (
        os.getuid() != 1000
        or BUILDER.parent != AMAX_ROOT
        or controller_root.parent != AMAX_ROOT
        or current_source.parent != AMAX_ROOT
        or current_run.parent != AMAX_ROOT
        or controller_root.exists()
        or not PYTHON.is_file()
        or datetime.now(UTC) >= initial_hard
    ):
        raise RuntimeError("controller identity, path, or start time differs")
    files = verify_source(BUILDER, args.builder_manifest_sha256)
    current_job = current_source / "prepared/job.json.gz"
    current_job_sha = args.initial_job_sha256
    if digest(current_job) != current_job_sha:
        raise ValueError("initial controller job differs")
    initial_launch = read_json(current_run / "launch.json")
    initial_cpus = initial_launch.get("cpus", [])
    initial_start_ticks = initial_launch.get("pid_start_ticks")
    if (
        initial_launch.get("job_sha256") != current_job_sha
        or parse_utc(initial_launch["hard_stop_utc"]) != initial_hard
        or not initial_cpus
        or not isinstance(initial_start_ticks, int)
        or not set(initial_cpus) <= set(cores)
        or not process_matches(int(initial_launch["pid"]), initial_start_ticks, current_run)
    ):
        raise ValueError("initial controller launch differs")
    os.sched_setaffinity(0, {cores[0] + 32})

    controller_root.mkdir()
    checkpoints = controller_root / "checkpoints"
    jobs = controller_root / "jobs"
    deployments = controller_root / "deployments"
    checkpoints.mkdir()
    jobs.mkdir()
    deployments.mkdir()
    environment = dict(os.environ)
    environment.update(
        {
            "PYTHONPATH": os.pathsep.join(
                (str(BUILDER / "src"), str(BUILDER / "vendor"), str(BUILDER))
            ),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
        }
    )
    with (controller_root / "events.jsonl").open("x") as events:
        try:
            append_event(
                events,
                {
                    "event": "controller_started",
                    "stream": args.stream,
                    "pid": os.getpid(),
                    "builder": str(BUILDER),
                    "builder_manifest_sha256": args.builder_manifest_sha256,
                    "builder_files_verified": files,
                    "initial_job_sha256": current_job_sha,
                    "initial_hard_stop_utc": utc_text(initial_hard),
                    "final_hard_stop_utc": utc_text(final_hard),
                    "candidate_physical_cores": list(cores),
                    "four_rank_minimum": args.four_rank_min,
                    "four_rank_maximum": args.four_rank_max,
                    "four_rank_order": args.four_rank_order,
                },
            )
            current_hard = initial_hard
            generation = 0
            while True:
                launch = read_json(current_run / "launch.json")
                pid = int(launch["pid"])
                pid_start_ticks = int(launch["pid_start_ticks"])
                while datetime.now(UTC) < current_hard:
                    if not process_matches(pid, pid_start_ticks, current_run):
                        break
                    time.sleep(min(30, max(0.1, (current_hard - datetime.now(UTC)).total_seconds())))
                reap_deadline = current_hard + timedelta(seconds=15)
                while process_matches(pid, pid_start_ticks, current_run) and datetime.now(UTC) < reap_deadline:
                    time.sleep(1)
                if process_matches(pid, pid_start_ticks, current_run):
                    raise RuntimeError("prior immutable run remained live after hard stop")

                exit_path = current_run / "window-exit.json"
                if not exit_path.is_file():
                    raise RuntimeError("supervised immutable run exited without an exit record")
                exit_record = read_json(exit_path)
                if (
                    exit_record.get("schema")
                    != "connectplay-four-batch-incremental-window-exit-v2"
                    or exit_record.get("supervisor_pid") != pid
                    or exit_record.get("supervisor_start_ticks") != pid_start_ticks
                    or exit_record.get("job_sha256") != current_job_sha
                    or exit_record.get("source") != str(current_source)
                    or exit_record.get("output") != str(current_run / "screen-v1")
                    or exit_record.get("reason") not in {
                        "time_window_elapsed", "worker_exited", "memory_guard",
                        "disk_guard", "smt_sibling_guard",
                    }
                ):
                    raise RuntimeError("supervised immutable run exit record differs")

                tag = current_hard.strftime("%Y%m%dT%H%M%SZ")
                snapshot = checkpoints / f"{args.stream}-{tag}"
                snapshot_output = run_checked(
                    [
                        str(PYTHON),
                        str(BUILDER / "tools/snapshot_four_batch_incremental_partial.py"),
                        str(current_job),
                        str(current_run / "screen-v1"),
                        str(snapshot),
                        "--job-sha256",
                        current_job_sha,
                    ],
                    environment,
                )
                summary = snapshot / "summary.json"
                summary_sha = digest(summary)
                snapshot_record = read_json(summary)
                archive, archive_sha = archive_snapshot(snapshot)
                append_event(
                    events,
                    {
                        "event": "checkpoint_frozen",
                        "stream": args.stream,
                        "generation": generation,
                        "hard_stop_utc": utc_text(current_hard),
                        "source": str(current_source),
                        "run": str(current_run),
                        "job": str(current_job),
                        "job_sha256": current_job_sha,
                        "summary": str(summary),
                        "summary_sha256": summary_sha,
                        "completed": snapshot_record["completed"],
                        "failed_or_unfinished": snapshot_record["failed"],
                        "counts": snapshot_record["domain_result_status_counts"],
                        "snapshot_archive": str(archive),
                        "snapshot_archive_sha256": archive_sha,
                        "snapshot_command_output": snapshot_output.strip(),
                        "window_exit": str(exit_path),
                        "window_exit_sha256": digest(exit_path),
                        "window_exit_reason": exit_record["reason"],
                        "runner_returncode": exit_record["runner_returncode"],
                    },
                )
                disposition = assert_window_disposition(exit_record, snapshot_record)
                if current_hard >= compute_final or snapshot_record["completed"] == snapshot_record["tasks"]:
                    append_event(
                        events,
                        {
                            "event": "controller_complete",
                            "stream": args.stream,
                            "authorized_final_hard_stop_utc": utc_text(final_hard),
                            "window_disposition": disposition,
                        },
                    )
                    return

                next_hard = min(current_hard + timedelta(hours=1), compute_final)
                next_soft = next_hard - timedelta(minutes=1)
                generation += 1
                next_job = jobs / f"{args.stream}-g{generation:02d}-{next_hard.strftime('%H%M')}.json.gz"
                prepare_command = [
                        str(PYTHON),
                        str(BUILDER / "tools/prepare_four_batch_forcing_incremental_resume.py"),
                        str(current_job),
                        str(summary),
                        str(next_job),
                        "--parent-sha256",
                        current_job_sha,
                        "--snapshot-sha256",
                        summary_sha,
                        "--four-rank-order",
                        args.four_rank_order,
                    ]
                if args.four_rank_min is not None:
                    prepare_command.extend(("--four-rank-min", str(args.four_rank_min)))
                if args.four_rank_max is not None:
                    prepare_command.extend(("--four-rank-max", str(args.four_rank_max)))
                prepare_output = run_checked(prepare_command, environment)
                next_job_sha = digest(next_job)
                source_name = (
                    f"connectplay-four-batch-incremental-autoresume-v1-"
                    f"{args.stream}-g{generation:02d}-{next_hard.strftime('%Y%m%d-%H%M')}"
                )
                run_name = source_name + "-run"
                next_source = AMAX_ROOT / source_name
                next_run = AMAX_ROOT / run_name
                deployment = deployments / f"{args.stream}-g{generation:02d}-{next_hard.strftime('%H%M')}"
                freeze_output = run_checked(
                    [
                        str(PYTHON),
                        str(BUILDER / "tools/freeze_four_batch_forcing_incremental_screen.py"),
                        str(next_job),
                        str(deployment),
                        "--remote-source",
                        str(next_source),
                        "--remote-run",
                        str(next_run),
                        "--candidate-physical-cores",
                        ",".join(map(str, cores)),
                        "--soft-stop-utc",
                        utc_text(next_soft),
                        "--hard-stop-utc",
                        utc_text(next_hard),
                        "--boot-id",
                        Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                    ],
                    environment,
                )
                deployment_record = read_json(deployment / "deployment.json")
                if next_source.exists() or next_run.exists():
                    raise RuntimeError("next immutable source or run path already exists")
                next_source.mkdir()
                run_checked(
                    [
                        "tar",
                        "-xzf",
                        str(deployment / "source.tar.gz"),
                        "--strip-components=1",
                        "-C",
                        str(next_source),
                    ],
                    environment,
                )
                launch_output = run_checked(
                    [
                        str(PYTHON),
                        str(next_source / "tools/launch_four_batch_forcing_incremental_guarded_v2.py"),
                        "--source-manifest-sha256",
                        deployment_record["source_manifest_sha256"],
                    ],
                    environment,
                )
                next_launch = read_json(next_run / "launch.json")
                append_event(
                    events,
                    {
                        "event": "continuation_launched",
                        "stream": args.stream,
                        "generation": generation,
                        "parent_job_sha256": current_job_sha,
                        "checkpoint_summary_sha256": summary_sha,
                        "job": str(next_job),
                        "job_sha256": next_job_sha,
                        "source": str(next_source),
                        "run": str(next_run),
                        "source_manifest_sha256": deployment_record["source_manifest_sha256"],
                        "deployment_sha256": digest(deployment / "deployment.json"),
                        "archive_sha256": deployment_record["archive_sha256"],
                        "launch_spec_sha256": deployment_record["launch_spec_sha256"],
                        "launch_pid": next_launch["pid"],
                        "launch_pid_start_ticks": next_launch["pid_start_ticks"],
                        "cpus": next_launch["cpus"],
                        "soft_stop_utc": next_launch["soft_stop_utc"],
                        "hard_stop_utc": next_launch["hard_stop_utc"],
                        "prepare_command_output": prepare_output.strip(),
                        "freeze_command_output": freeze_output.strip(),
                        "launch_command_output": launch_output.strip(),
                    },
                )
                current_source = next_source
                current_run = next_run
                current_job = next_source / "prepared/job.json.gz"
                current_job_sha = next_job_sha
                current_hard = next_hard
        except BaseException as error:
            append_event(
                events,
                {
                    "event": "controller_failed",
                    "stream": args.stream,
                    "error_type": type(error).__name__,
                    "error": str(error),
                },
            )
            raise


if __name__ == "__main__":
    main()
