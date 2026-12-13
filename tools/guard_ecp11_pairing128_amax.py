"""Independent PPID1 hard-stop and resource guardian for exact ECP11 lanes."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import socket
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from time import sleep, time

ROOT = Path("/home/amax/xzq/connectplay-ecp11-pairing128-r2")
RUN_ROOT = Path("/home/amax/xzq/connectplay-ecp11-pairing128-run-r2")
BINARY = ROOT / "pairing-dfpn128-static"
GATE = ROOT / "ecp11_lane_gate.py"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/"
    "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
PYTHON_SHA256 = "d778d0b551287fb5f06c4464f78b616c086f8d42e94d8cfc209b12324cf937a1"
HARD_STOP = datetime(2026, 9, 6, 22, 8, tzinfo=UTC).timestamp()
DEADLINE_TERM_CUTOFF = HARD_STOP - 5
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3
PHYSICAL_CPUS = (2, 3, 4, 15)
WATCHED_SIBLINGS = (32, 38, 34, 35, 36, 47)
SIBLING_BUSY_LIMIT = 0.20
HEARTBEAT_STALE_SECONDS = 30
EXPECTED_UID = 1000
EXPECTED_HOST = "amax"
EXPECTED_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"


def write_new(path: Path, value: object) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def event(name: str, **values) -> None:
    row = {"event": name, "utc": datetime.now(UTC).isoformat(), **values}
    with (RUN_ROOT / "guardian-events.jsonl").open("a") as stream:
        stream.write(json.dumps(row, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def process_fields(pid: int) -> tuple[int, int]:
    fields = Path(f"/proc/{pid}/stat").read_text().split()
    return int(fields[4]), int(fields[21])


def process_uid(pid: int) -> int:
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("Uid:"):
            values = list(map(int, line.split()[1:]))
            if len(set(values)) != 1:
                raise RuntimeError("lane uid transition observed")
            return values[0]
    raise RuntimeError("lane uid is unavailable")


def cmdline(pid: int) -> list[str]:
    raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    return [part.decode() for part in raw.rstrip(b"\0").split(b"\0")]


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def disk_available() -> int:
    stat = os.statvfs(RUN_ROOT)
    return stat.f_bavail * stat.f_frsize


def cpu_counters() -> dict[int, tuple[int, int]]:
    result = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:]))
            result[int(fields[0][3:])] = (
                sum(values[:8]),
                values[3] + values[4],
            )
    return result


def sample_busy(cpus: tuple[int, ...]) -> dict[int, float]:
    before = cpu_counters()
    sleep(1)
    after = cpu_counters()
    return {
        cpu: 1
        - (after[cpu][1] - before[cpu][1])
        / max(1, after[cpu][0] - before[cpu][0])
        for cpu in cpus
    }


def read_registration(path: Path) -> dict:
    row = json.loads(path.read_text())
    lane = row.get("lane")
    cpu = row.get("cpu")
    expected = {
        "schema": "connectplay-ecp11-lane-registration-v1",
        "pgid": row.get("pid"),
        "root": str(ROOT),
        "binary": str(BINARY),
        "expected_cmdline": [str(BINARY)],
        "lane": lane,
        "cpu": cpu,
        "nice": 19,
        "address_limit": 192 * 1024**3,
    }
    if (
        any(row.get(key) != value for key, value in expected.items())
        or lane not in range(4)
        or cpu != PHYSICAL_CPUS[lane]
        or path.name != f"lane-{lane:02d}.registration.json"
        or type(row.get("pid")) is not int
        or type(row.get("start_ticks")) is not int
    ):
        raise RuntimeError(f"invalid exact lane registration: {path}")
    return row


def exact_live(row: dict) -> bool:
    pid = row["pid"]
    try:
        pgid, ticks = process_fields(pid)
        if pgid != pid or ticks != row["start_ticks"]:
            return False
        if Path(f"/proc/{pid}/cwd").resolve() != ROOT:
            return False
        if process_uid(pid) != EXPECTED_UID:
            return False
        current = cmdline(pid)
        if current != [str(BINARY)]:
            return (
                current[:2] == [str(PYTHON), str(GATE)]
                and Path(f"/proc/{pid}/exe").resolve() == PYTHON.resolve()
            )
        return Path(f"/proc/{pid}/exe").resolve() == BINARY
    except (FileNotFoundError, ProcessLookupError):
        return False


def stop_exact(row: dict, reason: str) -> None:
    if not exact_live(row):
        return
    event(
        "guardian_term",
        reason=reason,
        lane=row["lane"],
        pid=row["pid"],
        start_ticks=row["start_ticks"],
    )
    with suppress(ProcessLookupError):
        os.killpg(row["pid"], signal.SIGTERM)
    sleep(0.25)
    if exact_live(row):
        with suppress(ProcessLookupError):
            os.killpg(row["pid"], signal.SIGKILL)
        event(
            "guardian_kill",
            reason=reason,
            lane=row["lane"],
            pid=row["pid"],
            start_ticks=row["start_ticks"],
        )


def kill_exact(row: dict, reason: str) -> None:
    if not exact_live(row):
        return
    with suppress(ProcessLookupError):
        os.killpg(row["pid"], signal.SIGKILL)
    event(
        "guardian_kill",
        reason=reason,
        lane=row["lane"],
        pid=row["pid"],
        start_ticks=row["start_ticks"],
    )


def daemonize() -> None:
    first = os.fork()
    if first:
        os.waitpid(first, 0)
        raise SystemExit(0)
    os.setsid()
    second = os.fork()
    if second:
        raise SystemExit(0)
    os.chdir(ROOT)
    null = os.open("/dev/null", os.O_RDWR)
    for descriptor in (0, 1, 2):
        os.dup2(null, descriptor)
    if null > 2:
        os.close(null)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daemonize", action="store_true")
    args = parser.parse_args()
    if args.daemonize:
        daemonize()
    for _ in range(50):
        if os.getppid() == 1:
            break
        sleep(0.1)
    if (
        os.getppid() != 1
        or os.getuid() != EXPECTED_UID
        or socket.gethostname() != EXPECTED_HOST
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        != EXPECTED_BOOT_ID
        or Path.cwd() != ROOT
        or not RUN_ROOT.is_dir()
        or Path(f"/proc/{os.getpid()}/exe").resolve() != PYTHON.resolve()
        or digest(PYTHON) != PYTHON_SHA256
    ):
        raise RuntimeError("guardian is not detached under PPID1 at frozen roots")
    write_new(
        RUN_ROOT / "guardian-ready.json",
        {
            "schema": "connectplay-ecp11-independent-guardian-v1",
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "start_ticks": process_fields(os.getpid())[1],
            "uid": os.getuid(),
            "host": socket.gethostname(),
            "boot_id": EXPECTED_BOOT_ID,
            "hard_stop_utc": "2026-09-06T22:08:00Z",
            "memory_floor": MEMORY_FLOOR,
            "disk_floor": DISK_FLOOR,
            "exact_root": str(ROOT),
            "exact_binary": str(BINARY),
        },
    )
    event("guardian_ready", pid=os.getpid(), ppid=os.getppid())
    known: dict[int, dict] = {}
    memory_streak = 0
    sibling_streak = {sibling: 0 for sibling in WATCHED_SIBLINGS}
    takeover_recorded = False
    stop_reason = None
    while time() < HARD_STOP:
        for path in sorted(RUN_ROOT.glob("lane-??.registration.json")):
            try:
                row = read_registration(path)
            except (json.JSONDecodeError, OSError):
                continue
            if row["lane"] not in known:
                known[row["lane"]] = row
                event(
                    "guardian_registered_lane",
                    lane=row["lane"],
                    pid=row["pid"],
                    start_ticks=row["start_ticks"],
                )
        if stop_reason is not None:
            for row in known.values():
                kill_exact(row, stop_reason)
            sleep(min(0.1, max(0, HARD_STOP - time())))
            continue
        if time() >= DEADLINE_TERM_CUTOFF:
            stop_reason = "hard_deadline_cutoff"
            latch = RUN_ROOT / "guardian-stop-latch.json"
            if not latch.exists():
                write_new(
                    latch,
                    {
                        "schema": "connectplay-ecp11-guardian-stop-latch-v1",
                        "utc": datetime.now(UTC).isoformat(),
                        "reason": stop_reason,
                    },
                )
            for row in known.values():
                stop_exact(row, stop_reason)
            continue
        memory = available_memory()
        disk = disk_available()
        memory_streak = memory_streak + 1 if memory < MEMORY_FLOOR else 0
        busy = sample_busy(WATCHED_SIBLINGS)
        for sibling in WATCHED_SIBLINGS:
            if not known or not any(exact_live(row) for row in known.values()):
                sibling_streak[sibling] = 0
            else:
                sibling_streak[sibling] = (
                    sibling_streak[sibling] + 1
                    if busy[sibling] > SIBLING_BUSY_LIMIT
                    else 0
                )
        heartbeat = RUN_ROOT / "controller-heartbeats.jsonl"
        if (
            known
            and not takeover_recorded
            and (
                not heartbeat.is_file()
                or time() - heartbeat.stat().st_mtime > HEARTBEAT_STALE_SECONDS
            )
        ):
            takeover_recorded = True
            event("guardian_controller_heartbeat_stale")
        if memory_streak >= 2:
            stop_reason = "continuous_global_memory_floor"
        elif disk < DISK_FLOOR:
            stop_reason = "disk_floor"
        else:
            for sibling, streak in sibling_streak.items():
                if streak >= 2:
                    stop_reason = f"smt_sibling_{sibling}_guard"
                    break
        if stop_reason:
            latch = RUN_ROOT / "guardian-stop-latch.json"
            if not latch.exists():
                write_new(
                    latch,
                    {
                        "schema": "connectplay-ecp11-guardian-stop-latch-v1",
                        "utc": datetime.now(UTC).isoformat(),
                        "reason": stop_reason,
                    },
                )
            for row in known.values():
                stop_exact(row, stop_reason)
        sleep(min(4, max(0, DEADLINE_TERM_CUTOFF - time())))
    stop_reason = stop_reason or "hard_deadline"
    for row in known.values():
        kill_exact(row, "hard_deadline")
    final = {
        "schema": "connectplay-ecp11-independent-guardian-final-v1",
        "utc": datetime.now(UTC).isoformat(),
        "reason": stop_reason or "all_lanes_exited_or_guardian_window_closed",
        "registered_lanes": sorted(known),
        "controller_takeover": takeover_recorded,
        "all_registered_lanes_stopped": all(
            not exact_live(row) for row in known.values()
        ),
    }
    write_new(RUN_ROOT / "guardian-final.json", final)
    event("guardian_final", **final)


if __name__ == "__main__":
    main()
