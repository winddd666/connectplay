"""Supervise one immutable screen window and record why it stopped."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

AMAX_ROOT = Path("/home/amax/xzq")


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def start_ticks(pid: int) -> int:
    # comm may contain spaces and parentheses; everything after the final ')' is stable.
    fields = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return int(fields[19])


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def free_bytes(path: Path) -> int:
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def cpu_counters(cpus: tuple[int, ...]) -> dict[int, tuple[int, int]]:
    wanted = set(cpus)
    answer = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            cpu = int(fields[0][3:])
            if cpu in wanted:
                values = list(map(int, fields[1:]))
                answer[cpu] = (sum(values), values[3] + values[4])
    return answer


def busy_fraction(before, after, cpu: int) -> float:
    total = after[cpu][0] - before[cpu][0]
    idle = after[cpu][1] - before[cpu][1]
    return 1 - idle / max(1, total)


def write_new(path: Path, payload: dict) -> None:
    raw = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def stop_group(process: subprocess.Popen, grace: float = 30.0) -> None:
    if process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGTERM)
    deadline = time.monotonic() + grace
    while process.poll() is None and time.monotonic() < deadline:
        time.sleep(0.2)
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--workers", type=int, required=True)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--soft-stop-epoch", type=float, required=True)
    parser.add_argument("--watched-siblings", required=True)
    parser.add_argument("--memory-floor-bytes", type=int, required=True)
    parser.add_argument("--disk-floor-bytes", type=int, required=True)
    parser.add_argument("--exit-record", type=Path, required=True)
    args = parser.parse_args()
    siblings = tuple(int(item) for item in args.watched_siblings.split(",") if item)
    if (
        os.getuid() != 1000
        or args.source.parent != AMAX_ROOT
        or args.output.parent.parent != AMAX_ROOT
        or args.exit_record.parent.parent != AMAX_ROOT
        or not args.python.is_file()
        or not 1 <= args.workers <= 8
        or not siblings
        or args.exit_record.exists()
        or hashlib.sha256(args.job.read_bytes()).hexdigest() != args.job_sha256
    ):
        raise RuntimeError("supervisor identity or immutable input differs")
    command = [
        str(args.python),
        str(args.source / "tools/run_four_batch_forcing_incremental_manifest.py"),
        str(args.job),
        str(args.output),
        "--job-sha256",
        args.job_sha256,
        "--workers",
        str(args.workers),
    ]
    log = (args.output.parent / "run.log")
    environment = dict(os.environ)
    with log.open("xb") as stream:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=stream,
            stderr=subprocess.STDOUT,
            env=environment,
            start_new_session=True,
        )
        runner_start_ticks = start_ticks(process.pid)
        reason = "worker_exited"
        observations = []
        sibling_busy_streak = 0
        before = cpu_counters(siblings)
        while process.poll() is None:
            remaining = args.soft_stop_epoch - time.time()
            if remaining <= 0:
                reason = "time_window_elapsed"
                stop_group(process)
                break
            time.sleep(min(5.0, remaining))
            memory = available_memory()
            disk = free_bytes(AMAX_ROOT)
            after = cpu_counters(siblings)
            busy = {str(cpu): busy_fraction(before, after, cpu) for cpu in siblings}
            before = after
            observations.append(
                {"utc": utc_now(), "memory_available_bytes": memory,
                 "disk_free_bytes": disk, "sibling_busy_fraction": busy}
            )
            observations = observations[-12:]
            sibling_busy_streak = sibling_busy_streak + 1 if any(
                value > 0.20 for value in busy.values()
            ) else 0
            if memory < args.memory_floor_bytes:
                reason = "memory_guard"
                stop_group(process)
                break
            if disk < args.disk_floor_bytes:
                reason = "disk_guard"
                stop_group(process)
                break
            if sibling_busy_streak >= 2:
                reason = "smt_sibling_guard"
                stop_group(process)
                break
        returncode = process.poll()
    record = {
        "schema": "connectplay-four-batch-incremental-window-exit-v2",
        "supervisor_pid": os.getpid(),
        "supervisor_start_ticks": start_ticks(os.getpid()),
        "runner_pid": process.pid,
        "runner_start_ticks": runner_start_ticks,
        "runner_returncode": returncode,
        "reason": reason,
        "job_sha256": args.job_sha256,
        "source": str(args.source),
        "output": str(args.output),
        "soft_stop_epoch": args.soft_stop_epoch,
        "recorded_utc": utc_now(),
        "recent_resource_observations": observations,
    }
    write_new(args.exit_record, record)


if __name__ == "__main__":
    main()
