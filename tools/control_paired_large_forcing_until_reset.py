"""Run the checkpointed paired large-type miner until completion or reset."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import signal
import socket
import subprocess
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from time import sleep, time

AMAX_ROOT = Path("/home/amax/xzq")
AMAX77_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/"
    "python3.12"
)
PHYSICAL_CPUS = (29, 30)
LOGICAL_CPUS = PHYSICAL_CPUS
SMT_SIBLINGS = tuple(cpu + 32 for cpu in PHYSICAL_CPUS)
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3
ADDRESS_LIMIT = 8 * 1024**3
SOFT_STOP = datetime(2026, 9, 6, 22, 3, tzinfo=UTC).timestamp()
HARD_STOP = datetime(2026, 9, 6, 22, 8, tzinfo=UTC).timestamp()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path: Path, value: object) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def append_event(path: Path, value: object) -> None:
    with path.open("a") as stream:
        stream.write(json.dumps(value, separators=(",", ":")) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def available_disk() -> int:
    stats = os.statvfs(AMAX_ROOT)
    return stats.f_bavail * stats.f_frsize


def cpu_counters() -> dict[int, tuple[int, int]]:
    result = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:]))
            result[int(fields[0][3:])] = (sum(values[:8]), values[3] + values[4])
    return result


def busy_fractions(cpus: tuple[int, ...]) -> dict[int, float]:
    before = cpu_counters()
    sleep(2)
    after = cpu_counters()
    return {
        cpu: 1
        - (after[cpu][1] - before[cpu][1])
        / max(1, after[cpu][0] - before[cpu][0])
        for cpu in cpus
    }


def child_setup() -> None:
    os.sched_setaffinity(0, set(LOGICAL_CPUS))
    os.nice(19)
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))


def terminate_group(process: subprocess.Popen) -> str:
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        process.wait()
        return "already_reaped"
    try:
        process.wait(timeout=60)
        return "term_reaped"
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return "kill_reaped"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("tool", type=Path)
    parser.add_argument("survivors", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("state", type=Path)
    parser.add_argument("--tool-sha256", required=True)
    parser.add_argument("--survivors-sha256", required=True)
    args = parser.parse_args()

    snapshot = args.snapshot.resolve(strict=True)
    tool = args.tool.resolve(strict=True)
    survivors = args.survivors.resolve(strict=True)
    output = args.output.resolve()
    state = args.state.resolve()
    authorization = AMAX_ROOT / (
        "connectplay-goal-authorization-amendment-20260906-v1.json"
    )
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        != AMAX77_BOOT_ID
        or not all(
            path.is_relative_to(AMAX_ROOT)
            for path in (snapshot, tool, survivors, output, state)
        )
        or digest(tool) != args.tool_sha256
        or digest(survivors) != args.survivors_sha256
        or digest(authorization)
        != "f3dc9dd058891b5946bda5405fdaf73dc5a5231879a7f7ddeec3e43a236ef361"
        or time() >= HARD_STOP
        or state.exists()
    ):
        raise RuntimeError("identity, path, authorization or new-state check failed")
    state.mkdir()
    write_new(
        state / "launch.json",
        {
            "schema": "connectplay-paired-large-forcing-controller-launch-v1",
            "snapshot": str(snapshot),
            "tool": str(tool),
            "tool_sha256": args.tool_sha256,
            "survivors": str(survivors),
            "survivors_sha256": args.survivors_sha256,
            "output": str(output),
            "physical_cpus": list(PHYSICAL_CPUS),
            "logical_cpus": list(LOGICAL_CPUS),
            "excluded_smt_siblings": list(SMT_SIBLINGS),
            "nice": 19,
            "memory_floor_bytes": MEMORY_FLOOR,
            "disk_floor_bytes": DISK_FLOOR,
            "address_limit_bytes_per_process": ADDRESS_LIMIT,
            "soft_stop_utc": "2026-09-06T22:03:00Z",
            "hard_stop_utc": "2026-09-06T22:08:00Z",
            "no_delete_operations": True,
        },
    )
    events = state / "events.jsonl"
    attempt = 0
    final = None
    while time() < SOFT_STOP:
        manifest = output / "manifest.json"
        if manifest.is_file():
            final = {"status": "completed", "manifest_sha256": digest(manifest)}
            break
        memory = available_memory()
        disk = available_disk()
        busy = busy_fractions(LOGICAL_CPUS + SMT_SIBLINGS)
        if (
            memory < MEMORY_FLOOR
            or disk < DISK_FLOOR
            or any(fraction > 0.2 for fraction in busy.values())
        ):
            append_event(
                events,
                {
                    "event": "resource_wait",
                    "epoch": time(),
                    "memavailable_bytes": memory,
                    "disk_available_bytes": disk,
                    "cpu_busy": {str(key): value for key, value in busy.items()},
                },
            )
            sleep(30)
            continue
        attempt += 1
        window = min(3300, max(1, int(SOFT_STOP - time())))
        stdout_path = state / f"attempt-{attempt:03d}.stdout"
        stderr_path = state / f"attempt-{attempt:03d}.stderr"
        command = [
            str(PYTHON),
            str(tool),
            str(snapshot),
            str(survivors),
            str(output),
            "--survivors-sha256",
            args.survivors_sha256,
            "--workers",
            str(len(LOGICAL_CPUS)),
            "--maximum-maker-moves",
            "8",
        ]
        append_event(
            events,
            {
                "event": "attempt_started",
                "attempt": attempt,
                "epoch": time(),
                "window_seconds": window,
                "memavailable_bytes": memory,
                "disk_available_bytes": disk,
                "cpu_busy": {str(key): value for key, value in busy.items()},
            },
        )
        environment = dict(os.environ)
        environment["PYTHONPATH"] = f"{snapshot / 'src'}:{snapshot}"
        with stdout_path.open("x") as stdout, stderr_path.open("x") as stderr:
            process = subprocess.Popen(
                command,
                cwd=snapshot,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
                preexec_fn=child_setup,
            )
            timed_out = False
            try:
                returncode = process.wait(timeout=window)
                reaping = "normal_reap"
            except subprocess.TimeoutExpired:
                timed_out = True
                reaping = terminate_group(process)
                returncode = process.returncode
        append_event(
            events,
            {
                "event": "attempt_finished",
                "attempt": attempt,
                "epoch": time(),
                "returncode": returncode,
                "timed_out": timed_out,
                "reaping": reaping,
                "manifest_exists": manifest.is_file(),
            },
        )
        if returncode == 0 and manifest.is_file():
            final = {"status": "completed", "manifest_sha256": digest(manifest)}
            break
        if not timed_out:
            final = {"status": "failed", "returncode": returncode}
            break
    if final is None:
        final = {"status": "authorization_window_exhausted"}
    write_new(
        state / "final.json",
        {
            "schema": "connectplay-paired-large-forcing-controller-final-v1",
            **final,
            "attempts": attempt,
            "finished_epoch": time(),
            "all_direct_children_reaped": True,
        },
    )


if __name__ == "__main__":
    main()
