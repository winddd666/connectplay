"""Run the frozen four-lane ECP11 portfolio under amax resource guards."""

from __future__ import annotations

import hashlib
import json
import os
import signal
import socket
import subprocess
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from time import sleep, time

from pairing_residual128 import (
    FORMAT128,
    raw_targets_sha256,
    replay_pairing_residual128,
)

ROOT = Path("/home/amax/xzq/connectplay-ecp11-pairing128-r2")
RUN_ROOT = Path("/home/amax/xzq/connectplay-ecp11-pairing128-run-r2")
PYTHON = Path(
    "/home/amax/.local/share/uv/python/"
    "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
PYTHON_SHA256 = "d778d0b551287fb5f06c4464f78b616c086f8d42e94d8cfc209b12324cf937a1"
EXPECTED_HOST = "amax"
EXPECTED_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
HARD_STOP = datetime(2026, 9, 6, 22, 8, tzinfo=UTC).timestamp()
SOFT_STOP = datetime(2026, 9, 6, 22, 7, tzinfo=UTC).timestamp()
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3
ADDRESS_LIMIT = 192 * 1024**3
PHYSICAL_CPUS = (2, 3, 4, 15)
CONTROL_CPUS = (0, 6)
ORDER_SEEDS = (0, 1, 8, 2**64 - 1)
MAX_STATES = 1_000_000_000
PAIRING_NODES = 32
PREFLIGHT_BUSY_LIMIT = 0.10
SIBLING_BUSY_LIMIT = 0.20


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path: Path, value: object) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def append_event(value: object) -> None:
    with (RUN_ROOT / "events.jsonl").open("a") as stream:
        stream.write(json.dumps(value, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def heartbeat(**values) -> None:
    row = {"utc": datetime.now(UTC).isoformat(), **values}
    with (RUN_ROOT / "controller-heartbeats.jsonl").open("a") as stream:
        stream.write(json.dumps(row, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def disk_available(path: Path) -> int:
    stat = os.statvfs(path)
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


def sample_busy(cpus: tuple[int, ...], seconds: float) -> dict[int, float]:
    before = cpu_counters()
    sleep(seconds)
    after = cpu_counters()
    return {
        cpu: 1
        - (after[cpu][1] - before[cpu][1])
        / max(1, after[cpu][0] - before[cpu][0])
        for cpu in cpus
    }


def sibling(cpu: int) -> int:
    path = Path(
        f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list"
    )
    members = tuple(sorted(map(int, path.read_text().strip().split(","))))
    expected = (cpu, cpu + 32)
    if members != expected:
        raise RuntimeError(f"unexpected SMT topology for CPU {cpu}: {members}")
    return cpu + 32


def process_identity(pid: int) -> dict:
    fields = Path(f"/proc/{pid}/stat").read_text().split()
    uid_line = next(
        line
        for line in Path(f"/proc/{pid}/status").read_text().splitlines()
        if line.startswith("Uid:")
    )
    return {
        "ppid": int(fields[3]),
        "pgrp": int(fields[4]),
        "start_ticks": int(fields[21]),
        "uid": tuple(map(int, uid_line.split()[1:])),
        "cwd": Path(f"/proc/{pid}/cwd").resolve(),
        "exe": Path(f"/proc/{pid}/exe").resolve(),
        "cmdline": [
            part.decode()
            for part in Path(f"/proc/{pid}/cmdline")
            .read_bytes()
            .rstrip(b"\0")
            .split(b"\0")
        ],
    }


def verify_guardian_ready() -> dict:
    ready = RUN_ROOT / "guardian-ready.json"
    for _ in range(50):
        try:
            guardian = json.loads(ready.read_text())
            break
        except (FileNotFoundError, json.JSONDecodeError):
            sleep(0.1)
    else:
        raise RuntimeError("independent PPID1 guardian readiness is incomplete")
    pid = guardian.get("pid")
    if type(pid) is not int:
        raise RuntimeError("independent guardian pid is invalid")
    identity = process_identity(pid)
    expected_cmdline = [
        str(PYTHON),
        str(ROOT / "guard_ecp11_pairing128_amax.py"),
        "--daemonize",
    ]
    if (
        guardian.get("ppid") != 1
        or guardian.get("start_ticks") != identity["start_ticks"]
        or guardian.get("uid") != os.getuid()
        or guardian.get("host") != EXPECTED_HOST
        or guardian.get("boot_id") != EXPECTED_BOOT_ID
        or identity["ppid"] != 1
        or identity["uid"] != (os.getuid(),) * 4
        or identity["cwd"] != ROOT
        or identity["exe"] != PYTHON.resolve()
        or identity["cmdline"] != expected_cmdline
    ):
        raise RuntimeError("independent PPID1 guardian live identity differs")
    return guardian


def verify_deployment() -> dict:
    if (
        socket.gethostname() != EXPECTED_HOST
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        != EXPECTED_BOOT_ID
        or Path.cwd() != ROOT
        or not str(ROOT).startswith("/home/amax/xzq/")
        or not str(RUN_ROOT).startswith("/home/amax/xzq/")
        or time() >= SOFT_STOP
    ):
        raise RuntimeError("host, boot, path, or deadline guard failed")
    manifest = json.loads((ROOT / "manifest.json").read_text())
    for relative, expected in manifest["files"].items():
        if digest(ROOT / relative) != expected:
            raise RuntimeError(f"deployment hash differs: {relative}")
    sampled_physical = tuple((*CONTROL_CPUS, *PHYSICAL_CPUS))
    siblings = tuple(sibling(cpu) for cpu in sampled_physical)
    cpus = tuple((*sampled_physical, *siblings))
    busy_samples = [sample_busy(cpus, 3), sample_busy(cpus, 3)]
    if any(
        sample[cpu] > PREFLIGHT_BUSY_LIMIT
        for sample in busy_samples
        for cpu in cpus
    ):
        raise RuntimeError(
            f"physical CPU or SMT sibling is busy: {busy_samples}"
        )
    memory = available_memory()
    disk = disk_available(ROOT)
    if memory < MEMORY_FLOOR + len(PHYSICAL_CPUS) * ADDRESS_LIMIT:
        raise RuntimeError("initial memory cannot honor four caps plus the floor")
    if disk < DISK_FLOOR:
        raise RuntimeError("initial disk floor failed")
    return {
        "utc": datetime.now(UTC).isoformat(),
        "memory_available": memory,
        "disk_available": disk,
        "physical_cpus": list(PHYSICAL_CPUS),
        "control_cpus": list(CONTROL_CPUS),
        "sampled_sibling_cpus": list(siblings),
        "busy_fraction_samples": [
            {str(cpu): sample[cpu] for cpu in cpus} for sample in busy_samples
        ],
    }


def terminate(process: subprocess.Popen, grace: float) -> int:
    if process.poll() is not None:
        return process.returncode
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    try:
        return process.wait(timeout=max(0.01, min(grace, HARD_STOP - time())))
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        return process.wait()


def main() -> None:
    preflight = verify_deployment()
    if not RUN_ROOT.is_dir():
        raise RuntimeError("independent PPID1 guardian is not ready")
    verify_guardian_ready()
    if time() >= HARD_STOP:
        raise RuntimeError("independent PPID1 guardian deadline has passed")
    write_new(RUN_ROOT / "preflight.json", preflight)
    append_event({"event": "preflight_passed", **preflight})
    heartbeat(event="controller_preflight_passed")
    config = json.loads((ROOT / "config.json").read_text())
    targets = config["targets"]
    if (
        config.get("size") != 88
        or config.get("raw_targets_sha256") != raw_targets_sha256(targets)
        or config.get("physical_cpus") != list(PHYSICAL_CPUS)
        or config.get("sibling_cpus")
        != [sibling(cpu) for cpu in PHYSICAL_CPUS]
        or config.get("guardian_cpu") != CONTROL_CPUS[0]
        or config.get("controller_cpu") != CONTROL_CPUS[1]
        or config.get("python") != str(PYTHON)
        or config.get("python_sha256") != PYTHON_SHA256
        or digest(PYTHON) != PYTHON_SHA256
        or config.get("order_seeds") != list(ORDER_SEEDS)
    ):
        raise RuntimeError("frozen ECP11 config identity differs")
    request = " ".join(
        map(str, (88, MAX_STATES, 2, len(targets), *targets))
    ) + "\n"
    binary = ROOT / "pairing-dfpn128-static"
    active: dict[int, dict] = {}
    runtime_rows = []
    stop_reason = None

    def request_stop(signum, _frame):
        nonlocal stop_reason
        stop_reason = stop_reason or f"signal_{signum}"

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    try:
        for lane, (cpu, seed) in enumerate(
            zip(PHYSICAL_CPUS, ORDER_SEEDS, strict=True)
        ):
            if (RUN_ROOT / "guardian-stop-latch.json").exists():
                raise RuntimeError("independent guardian has closed lane launch")
            name = f"lane-{lane:02d}-seed-{seed:020d}"
            stdout_path = RUN_ROOT / f"{name}.native.json"
            stderr_path = RUN_ROOT / f"{name}.stderr"
            stdout = stdout_path.open("x")
            stderr = stderr_path.open("x")
            command = [
                "/usr/bin/nice",
                "-n",
                "19",
                "/usr/bin/taskset",
                "-c",
                str(cpu),
                "/usr/bin/prlimit",
                f"--as={ADDRESS_LIMIT}:{ADDRESS_LIMIT}",
                "--",
                str(PYTHON),
                str(ROOT / "ecp11_lane_gate.py"),
                "--registration",
                str(RUN_ROOT / f"lane-{lane:02d}.registration.json"),
                "--binary",
                str(binary),
                "--root",
                str(ROOT),
                "--lane",
                str(lane),
                "--cpu",
                str(cpu),
                "--seed",
                str(seed),
            ]
            environment = {
                **os.environ,
                "CONNECTPLAY_ORDER_SEED": str(seed),
                "CONNECTPLAY_PAIRING_NODES": str(PAIRING_NODES),
            }
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                env=environment,
                stdin=subprocess.PIPE,
                stdout=stdout,
                stderr=stderr,
                text=True,
                start_new_session=True,
            )
            stdout.close()
            stderr.close()
            process.stdin.write(request)
            process.stdin.close()
            active[process.pid] = {
                "process": process,
                "lane": lane,
                "name": name,
                "cpu": cpu,
                "sibling": sibling(cpu),
                "seed": seed,
                "stdout": stdout_path,
                "stderr": stderr_path,
                "started": time(),
                "sibling_busy_streak": 0,
                "finish_reason": None,
            }
            runtime_rows.append(active[process.pid])
            append_event(
                {
                    "event": "lane_started",
                    "utc": datetime.now(UTC).isoformat(),
                    "lane": lane,
                    "pid": process.pid,
                    "cpu": cpu,
                    "sibling": sibling(cpu),
                    "seed": seed,
                    "nice": 19,
                    "address_limit": ADDRESS_LIMIT,
                }
            )
            heartbeat(event="lane_started", lane=lane)

        memory_below_streak = 0
        while active:
            heartbeat(event="controller_guard_loop", active=len(active))
            try:
                verify_guardian_ready()
            except (OSError, RuntimeError, StopIteration, ValueError):
                stop_reason = stop_reason or "guardian_liveness_failed"
            if time() >= SOFT_STOP:
                stop_reason = stop_reason or "soft_deadline"
            memory = available_memory()
            disk = disk_available(RUN_ROOT)
            memory_below_streak = (
                memory_below_streak + 1 if memory < MEMORY_FLOOR else 0
            )
            if memory_below_streak >= 2:
                stop_reason = stop_reason or "continuous_global_memory_floor"
            if disk < DISK_FLOOR:
                stop_reason = stop_reason or "disk_floor"
            if time() >= HARD_STOP:
                stop_reason = stop_reason or "hard_deadline"
            if stop_reason:
                for row in active.values():
                    terminate(row["process"], max(0.01, HARD_STOP - time()))
                break

            watched = tuple(row["sibling"] for row in active.values())
            sibling_busy = sample_busy(watched, 1)
            for row in active.values():
                value = sibling_busy[row["sibling"]]
                row["sibling_busy_streak"] = (
                    row["sibling_busy_streak"] + 1
                    if value > SIBLING_BUSY_LIMIT
                    else 0
                )
                if row["sibling_busy_streak"] >= 2:
                    append_event(
                        {
                            "event": "lane_smt_guard",
                            "lane": row["lane"],
                            "sibling": row["sibling"],
                            "busy_fraction": value,
                        }
                    )
                    row["finish_reason"] = "smt_sibling_guard"
                    terminate(row["process"], 30)
            sleep(4)
            for pid, row in list(active.items()):
                code = row["process"].poll()
                if code is None:
                    continue
                row["exit_code"] = code
                row["finish_reason"] = row["finish_reason"] or "completed"
                append_event(
                    {
                        "event": "lane_exited",
                        "lane": row["lane"],
                        "pid": pid,
                        "exit_code": code,
                    }
                )
                del active[pid]
    finally:
        for row in active.values():
            row["finish_reason"] = row["finish_reason"] or stop_reason or "exception"
            terminate(row["process"], max(0.01, HARD_STOP - time()))

    lanes = []
    for lane, (cpu, seed) in enumerate(
        zip(PHYSICAL_CPUS, ORDER_SEEDS, strict=True)
    ):
        name = f"lane-{lane:02d}-seed-{seed:020d}"
        runtime = next(row for row in runtime_rows if row["lane"] == lane)
        stdout_path = RUN_ROOT / f"{name}.native.json"
        stderr_path = RUN_ROOT / f"{name}.stderr"
        answer = None
        checked_states = None
        if stdout_path.is_file() and stdout_path.stat().st_size:
            with suppress(json.JSONDecodeError):
                answer = json.loads(stdout_path.read_text())
        if answer and answer.get("status") in ("safe", "unsafe"):
            defender = answer["status"] == "safe"
            certificate = {
                "format": FORMAT128,
                "size": 88,
                "targets": targets,
                "raw_targets_sha256": raw_targets_sha256(targets),
                "defender": defender,
                "choices": answer["residual_choices"],
                "pairing_leaves": answer["residual_pairing_leaves"],
            }
            checked_states = replay_pairing_residual128(
                88, targets, certificate, defender
            )
        lane_record = {
            "lane": lane,
            "cpu": cpu,
            "sibling": sibling(cpu),
            "seed": seed,
            "pid": runtime["process"].pid,
            "nice": 19,
            "address_limit": ADDRESS_LIMIT,
            "exit_code": runtime["process"].returncode,
            "finish_reason": runtime["finish_reason"],
            "elapsed_seconds": round(time() - runtime["started"], 3),
            "native_sha256": digest(stdout_path)
            if stdout_path.is_file()
            else None,
            "stderr_sha256": digest(stderr_path)
            if stderr_path.is_file()
            else None,
            "native_result": answer,
            "proof_checked": checked_states is not None,
            "checked_states": checked_states,
        }
        write_new(RUN_ROOT / f"{name}.lifecycle.json", lane_record)
        lanes.append(lane_record)

    summary = {
        "schema": "connectplay-ecp11-pairing128-amax-portfolio-v1",
        "deployment_manifest_sha256": digest(ROOT / "manifest.json"),
        "preflight": preflight,
        "hard_stop_utc": "2026-09-06T22:08:00Z",
        "soft_stop_utc": "2026-09-06T22:07:00Z",
        "global_memory_floor": MEMORY_FLOOR,
        "disk_floor": DISK_FLOOR,
        "address_limit_per_lane": ADDRESS_LIMIT,
        "stop_reason": stop_reason,
        "lanes": lanes,
        "boundary": (
            "Unknown or interrupted lanes are inconclusive; terminal claims "
            "require the recorded Python-int replay."
        ),
    }
    write_new(RUN_ROOT / "summary.json", summary)


if __name__ == "__main__":
    main()
