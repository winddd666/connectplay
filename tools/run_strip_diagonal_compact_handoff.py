"""Start one frozen compact-DFPN successor after its predecessor is complete."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from time import sleep, time

AMAX_ROOT = Path("/home/amax/xzq")
AMAX77_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
AUTHORIZATION_SHA256 = (
    "f3dc9dd058891b5946bda5405fdaf73dc5a5231879a7f7ddeec3e43a236ef361"
)
AUTHORIZATION_STOP = datetime(2026, 9, 6, 22, 8, tzinfo=UTC).timestamp()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path: Path, value: object) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def append_event(path: Path, value: object) -> None:
    with path.open("a") as stream:
        stream.write(json.dumps(value, separators=(",", ":")) + "\n")


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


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
    sleep(1)
    after = cpu_counters()
    return {
        cpu: 1
        - (after[cpu][1] - before[cpu][1])
        / max(1, after[cpu][0] - before[cpu][0])
        for cpu in cpus
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()

    plan_path = args.plan.resolve(strict=True)
    authorization_path = AMAX_ROOT / "connectplay-goal-authorization-amendment-20260906-v1.json"
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        != AMAX77_BOOT_ID
        or not plan_path.is_relative_to(AMAX_ROOT)
        or digest(plan_path) != args.plan_sha256
        or digest(authorization_path) != AUTHORIZATION_SHA256
        or time() >= AUTHORIZATION_STOP
    ):
        raise RuntimeError("amax77 identity, authorization or frozen plan differs")

    plan = json.loads(plan_path.read_text())
    matches = [row for row in plan["cases"] if row["revision"] == args.revision]
    if (
        plan.get("schema")
        != "connectplay-strip-diagonal-compact-final-horizon-plan-v1"
        or plan.get("hard_stop_utc") != "2026-09-06T22:08:00Z"
        or len(matches) != 1
    ):
        raise ValueError("handoff plan identity differs")
    row = matches[0]
    revision = row["revision"]
    predecessor = row["start_after"]
    cpu = row["physical_cpu"]
    if cpu not in (0, 2, 3, 4, 15, 20):
        raise ValueError("successor CPU is outside the compact partition")
    source = AMAX_ROOT / f"connectplay-strip-diagonal-compact-v1-20260906-{revision}"
    run_root = AMAX_ROOT / f"connectplay-strip-diagonal-compact-v1-20260906-run-{revision}"
    predecessor_root = (
        AMAX_ROOT / f"connectplay-strip-diagonal-compact-v1-20260906-run-{predecessor}"
    )
    archive = AMAX_ROOT / f"connectplay-strip-diagonal-compact-v1-20260906-{revision}.tar.gz"
    runner = source / "source/tools/run_strip_diagonal_wide_manifest.py"
    evidence = AMAX_ROOT / f"connectplay-strip-diagonal-compact-handoff-{revision}-v1"
    if (
        evidence.exists()
        or run_root.exists()
        or not runner.is_file()
        or digest(archive) != row["archive_sha256"]
    ):
        raise RuntimeError("successor paths or archive differ before handoff")
    evidence.mkdir()
    write_new(
        evidence / "launch.json",
        {
            "schema": "connectplay-strip-diagonal-compact-handoff-launch-v1",
            "revision": revision,
            "predecessor": predecessor,
            "cpu": cpu,
            "sibling_cpu": cpu + 32,
            "plan_sha256": args.plan_sha256,
            "archive_sha256": row["archive_sha256"],
            "memory_floor_gib": row["memory_floor_gib"],
            "address_limit_gib": row["address_limit_gib"],
            "authorization_stop_utc": "2026-09-06T22:08:00Z",
            "no_delete_operations": True,
        },
    )
    events = evidence / "events.jsonl"
    summary_path = predecessor_root / "batch-summary.json"
    while time() < AUTHORIZATION_STOP:
        if not summary_path.is_file():
            sleep(15)
            continue
        summary = json.loads(summary_path.read_text())
        if not (
            summary.get("completed_cases") == 1
            and summary.get("all_exit_zero") is True
            and summary.get("all_children_reaped") is True
            and summary.get("source_unchanged") is True
        ):
            raise RuntimeError("predecessor batch did not close cleanly")
        if available_memory() < row["memory_floor_gib"] * 1024**3:
            sleep(30)
            continue
        busy = busy_fractions((cpu, cpu + 32))
        if any(value > 0.2 for value in busy.values()):
            sleep(30)
            continue
        append_event(
            events,
            {
                "event": "launch_attempt",
                "epoch": time(),
                "memavailable_bytes": available_memory(),
                "cpu_busy": {str(key): value for key, value in busy.items()},
                "predecessor_summary_sha256": digest(summary_path),
            },
        )
        attempt = sum(1 for _ in events.open())
        stdout_path = evidence / f"attempt-{attempt:03d}.stdout"
        stderr_path = evidence / f"attempt-{attempt:03d}.stderr"
        os.sched_setaffinity(0, {cpu})
        os.nice(19)
        with stdout_path.open("x") as stdout, stderr_path.open("x") as stderr:
            completed = subprocess.run(
                [str(PYTHON), str(runner), str(run_root)],
                cwd=source / "source",
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                check=False,
            )
        if run_root.exists() or completed.returncode == 0:
            write_new(
                evidence / "final.json",
                {
                    "schema": "connectplay-strip-diagonal-compact-handoff-final-v1",
                    "revision": revision,
                    "returncode": completed.returncode,
                    "run_root_created": run_root.exists(),
                    "batch_summary_exists": (run_root / "batch-summary.json").is_file(),
                    "finished_epoch": time(),
                    "direct_child_reaped": True,
                },
            )
            return
        append_event(
            events,
            {"event": "preflight_rejected", "epoch": time(), "returncode": completed.returncode},
        )
        sleep(30)
    write_new(
        evidence / "final.json",
        {
            "schema": "connectplay-strip-diagonal-compact-handoff-final-v1",
            "revision": revision,
            "authorization_expired_before_launch": True,
            "finished_epoch": time(),
            "direct_child_reaped": True,
        },
    )


if __name__ == "__main__":
    main()
