"""Frozen resource-guarded six-interval miner; immutable partial results only."""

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
from functools import partial
from pathlib import Path
from time import sleep, time

ROOT = Path("/home/amax/xzq")
PYTHON = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
SOFT = 1788732180.0  # 2026-09-06 22:03 UTC
HARD = 1788732480.0  # 2026-09-06 22:08 UTC
FLOOR = 128 * 1024**3
DISK = 100 * 1024**3
LIMIT = 24 * 1024**3
CPUS = (16, 17, 18, 19, 21, 22, 23, 24, 25, 26)
STOP_REQUESTED = False


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def event(path, **value):
    with path.open("a") as stream:
        stream.write(json.dumps({"epoch": time(), **value}) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def resources():
    memory = next(
        int(x.split()[1]) * 1024
        for x in Path("/proc/meminfo").read_text().splitlines()
        if x.startswith("MemAvailable:")
    )
    disk = os.statvfs(ROOT)
    return memory, disk.f_bavail * disk.f_frsize


def counters():
    cpus = {}
    for line in Path("/proc/stat").read_text().splitlines():
        row = line.split()
        if row[0].startswith("cpu") and row[0][3:].isdigit():
            numbers = list(map(int, row[1:9]))
            cpus[int(row[0][3:])] = (sum(numbers), sum(numbers) - numbers[3] - numbers[4])
    return cpus


def group_ticks(pgid):
    ticks = 0
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            fields = (path / "stat").read_text().rsplit(")", 1)[1].split()
            if int(fields[2]) == pgid:
                ticks += int(fields[11]) + int(fields[12])
        except (OSError, ValueError, IndexError):
            continue
    return ticks


def reap(process):
    # All signals target only the session created by this controller.
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=min(15, max(0.1, HARD - time() - 1)))
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
    # A parent can exit before a worker; ensure its whole owned group is gone.
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)


def setup(cpu):
    os.sched_setaffinity(0, {cpu})
    os.nice(19 - os.getpriority(os.PRIO_PROCESS, 0))
    resource.setrlimit(resource.RLIMIT_AS, (LIMIT, LIMIT))


def request_stop(_signum, _frame):
    global STOP_REQUESTED
    STOP_REQUESTED = True


def guarded_preflight(command, source, environment, candidates, root, index):
    """Give even input parsing a spare core, with the same live resource guards."""
    attempt = 0
    events = root / "preflight-events.jsonl"
    while time() < SOFT:
        before = counters()
        sleep(3)
        after = counters()
        busy = {c: (after[c][1] - before[c][1]) / max(1, after[c][0] - before[c][0]) for c in after}
        memory, disk = resources()
        idle = [c for c in candidates if busy[c] < 0.1 and busy[c + 32] < 0.1]
        if not idle or memory < FLOOR + 2 * LIMIT or disk < DISK + 2 * 1024**3:
            event(
                events,
                event="preflight_resource_wait",
                shard=index,
                memory=memory,
                disk=disk,
                idle=idle,
            )
            sleep(30)
            continue
        cpu = min(idle, key=lambda c: busy[c] + busy[c + 32])
        attempt += 1
        stem = root / f"preflight-shard-{index:02d}-attempt-{attempt:03d}"
        with (
            Path(str(stem) + ".stdout").open("x") as stdout,
            Path(str(stem) + ".stderr").open("x") as stderr,
        ):
            process = subprocess.Popen(
                [*command, "--plan-only"],
                cwd=source,
                env=environment,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
                preexec_fn=partial(setup, cpu),
            )
        event(events, event="preflight_started", shard=index, pid=process.pid, cpu=cpu)
        old = counters()
        old_ticks = group_ticks(process.pid)
        reason = None
        try:
            while process.poll() is None:
                sleep(5)
                memory, disk = resources()
                new = counters()
                ticks = group_ticks(process.pid)
                sibling = (new[cpu + 32][1] - old[cpu + 32][1]) / max(
                    1, new[cpu + 32][0] - old[cpu + 32][0]
                )
                external = (new[cpu][1] - old[cpu][1] - max(0, ticks - old_ticks)) / max(
                    1, new[cpu][0] - old[cpu][0]
                )
                if process.poll() is not None:
                    break
                if (
                    time() >= SOFT
                    or memory < FLOOR + 16 * 1024**3
                    or disk < DISK + 2 * 1024**3
                    or sibling > 0.15
                    or external > 0.15
                ):
                    reason = "preflight_guard"
                    break
                old, old_ticks = new, ticks
        finally:
            reap(process)
        event(
            events,
            event=reason or "preflight_finished",
            shard=index,
            pid=process.pid,
            returncode=process.returncode,
            cpu=cpu,
        )
        if reason is None:
            if process.returncode != 0:
                raise RuntimeError(f"shard {index} preflight failed")
            return
        sleep(30)
    raise RuntimeError("preflight authorization window exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    manifest_path = args.manifest.resolve(strict=True)
    if sha(manifest_path) != args.manifest_sha256:
        raise ValueError("manifest hash differs")
    config = json.loads(manifest_path.read_text())
    candidates = tuple(config["candidate_physical_cpus"])
    excluded = set(config["excluded_upper_physical_cpus"])
    if not candidates or not set(candidates).issubset(CPUS) or set(candidates) & excluded:
        raise ValueError("CPU reservations differ")
    for cpu in candidates:
        siblings = (
            Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
            .read_text()
            .strip()
        )
        if siblings != f"{cpu},{cpu + 32}":
            raise ValueError("SMT topology differs")
    source = manifest_path.parent
    paths = [
        source,
        *(
            Path(config[k]).resolve()
            for k in ("snapshot", "survivors", "screen_snapshot", "run_root")
        ),
    ]
    if (
        socket.gethostname().split(".")[0] != "amax"
        or os.getuid() != 1000
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        != "e54ff058-bbb3-49d4-baa4-a5be866519f4"
        or any(not p.is_relative_to(ROOT) for p in paths)
        or time() >= SOFT
        or sha(ROOT / "connectplay-goal-authorization-amendment-20260906-v1.json")
        != "f3dc9dd058891b5946bda5405fdaf73dc5a5231879a7f7ddeec3e43a236ef361"
    ):
        raise ValueError("authorization, path, time or host differs")
    for name, expected in config["files"].items():
        if sha(source / name) != expected:
            raise ValueError(f"frozen file differs: {name}")
    root = Path(config["run_root"])
    environment = dict(
        os.environ, PYTHONPATH=f"{source / 'src'}:{source}", PYTHONDONTWRITEBYTECODE="1"
    )
    root.mkdir(exist_ok=True)
    shards = []
    for index, (start, stop) in enumerate(config["ranges"]):
        output = root / f"shard-{index:02d}-output"
        command = [
            PYTHON,
            str(source / "tools/mine_paired_large_forcing_shard.py"),
            config["snapshot"],
            config["survivors"],
            config["screen_snapshot"],
            str(output),
            "--start",
            str(start),
            "--stop",
            str(stop),
            "--workers",
            "1",
        ]
        if args.preflight_only:
            memory, disk = resources()
            if memory < FLOOR + 2 * LIMIT or disk < DISK + 2 * 1024**3:
                raise RuntimeError("preflight resource margin unavailable")
            guarded_preflight(command, source, environment, candidates, root, index)
        identity = json.loads((output / "run.json").read_text())
        for key, expected in config["expected_identity"].items():
            if identity[key] != expected:
                raise ValueError(f"shard identity differs: {key}")
        if (identity["start_inclusive"], identity["stop_exclusive"]) != (start, stop):
            raise ValueError("shard interval differs")
        shards.append(
            {
                "index": index,
                "output": output,
                "command": command,
                "attempt": 0,
                "active": None,
                "done": False,
                "cooldown": 0,
            }
        )
    if args.preflight_only:
        record(
            root / "preflight.json",
            {
                "verified": True,
                "manifest_sha256": args.manifest_sha256,
                "epoch": time(),
                "shards": 6,
            },
        )
        return
    if json.loads((root / "preflight.json").read_text())["manifest_sha256"] != args.manifest_sha256:
        raise ValueError("preflight differs")
    state = root / "controller-state"
    state.mkdir()
    for shard in shards:
        shard["state"] = root / f"shard-{shard['index']:02d}-state"
        shard["state"].mkdir()
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    record(
        state / "launch.json",
        {
            "manifest_sha256": args.manifest_sha256,
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "epoch": time(),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
        },
    )
    events = state / "events.jsonl"
    before = counters()
    try:
        while time() < SOFT and not STOP_REQUESTED and not all(x["done"] for x in shards):
            sleep(min(10, max(0.1, SOFT - time())))
            after = counters()
            busy = {
                c: (after[c][1] - before[c][1]) / max(1, after[c][0] - before[c][0]) for c in after
            }
            memory, disk = resources()
            occupied = set()
            for shard in shards:
                process = shard["active"]
                if process is None:
                    continue
                cpu = shard["cpu"]
                ticks = group_ticks(process.pid)
                own_fraction = max(0, ticks - shard["ticks"]) / max(
                    1, after[cpu][0] - before[cpu][0]
                )
                shard["ticks"] = ticks
                external_fraction = max(0, busy[cpu] - own_fraction)
                reason = None
                if process.poll() is not None:
                    reason = (
                        "completed"
                        if process.returncode == 0
                        and (shard["output"] / "partial-summary.json").is_file()
                        else "failed"
                    )
                    shard["done"] = True
                elif memory < FLOOR + 16 * 1024**3 or disk < DISK + 2 * 1024**3:
                    reason = "resource_guard"
                elif busy[cpu + 32] > 0.15 or external_fraction > 0.15:
                    reason = "cpu_yield"
                if reason:
                    reap(process)
                    event(
                        events,
                        event=reason,
                        shard=shard["index"],
                        pid=process.pid,
                        cpu=cpu,
                        returncode=process.returncode,
                        memory=memory,
                        disk=disk,
                        sibling_busy=busy[cpu + 32],
                        external_busy=external_fraction,
                    )
                    shard["active"] = None
                    shard["cooldown"] = time() + 60
                else:
                    occupied.add(cpu)
            for shard in shards:
                if len(occupied) >= 4:
                    break
                if shard["done"] or shard["active"] is not None or time() < shard["cooldown"]:
                    continue
                memory, disk = resources()
                available = [
                    c
                    for c in candidates
                    if c not in occupied and busy[c] < 0.1 and busy[c + 32] < 0.1
                ]
                if (
                    memory < FLOOR + 2 * LIMIT + 16 * 1024**3
                    or disk < DISK + 2 * 1024**3
                    or not available
                ):
                    event(
                        events,
                        event="preflight_wait",
                        shard=shard["index"],
                        memory=memory,
                        disk=disk,
                        cpu_busy={str(c): busy[c] for c in candidates},
                    )
                    continue
                cpu = min(available, key=lambda c: busy[c] + busy[c + 32])
                shard["attempt"] += 1
                stem = shard["state"] / f"attempt-{shard['attempt']:03d}"
                with (
                    Path(str(stem) + ".stdout").open("x") as stdout,
                    Path(str(stem) + ".stderr").open("x") as stderr,
                ):
                    process = subprocess.Popen(
                        shard["command"],
                        cwd=source,
                        env=environment,
                        stdin=subprocess.DEVNULL,
                        stdout=stdout,
                        stderr=stderr,
                        start_new_session=True,
                        preexec_fn=partial(setup, cpu),
                    )
                shard.update(active=process, cpu=cpu, ticks=group_ticks(process.pid))
                occupied.add(cpu)
                event(
                    events,
                    event="started",
                    shard=shard["index"],
                    attempt=shard["attempt"],
                    pid=process.pid,
                    cpu=cpu,
                    excluded_smt=cpu + 32,
                    memory=memory,
                    disk=disk,
                )
                # Budget each new parent and worker before the next sample.
                break
            before = after
    finally:
        for shard in shards:
            if shard["active"] is not None:
                reap(shard["active"])
                event(events, event="final_reap", shard=shard["index"], pid=shard["active"].pid)
        record(
            state / "final.json",
            {
                "epoch": time(),
                "all_owned_groups_reaped": True,
                "completed_or_failed_shards": [s["index"] for s in shards if s["done"]],
                "manifest_sha256": args.manifest_sha256,
            },
        )


if __name__ == "__main__":
    main()
