"""Run a frozen uniform-corner strip portfolio within the amax77 guardrails."""

from __future__ import annotations

import hashlib
import json
import os
import signal
import socket
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep, time

AMAX_ROOT = Path("/home/amax/xzq")
AMAX77_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
AUTHORIZATION_SHA256 = (
    "f3dc9dd058891b5946bda5405fdaf73dc5a5231879a7f7ddeec3e43a236ef361"
)
SOFT_STOP = datetime(2026, 9, 6, 22, 3, tzinfo=UTC).timestamp()
HARD_STOP = datetime(2026, 9, 6, 22, 8, tzinfo=UTC).timestamp()
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3
ADDRESS_LIMIT = 160 * 1024**3
CANDIDATE_PHYSICAL_CPUS = (16, 17, 18, 19, 21, 22, 23, 24, 25, 26)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path: Path, value: object) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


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


def select_idle_physical(count: int) -> tuple[list[int], dict[str, float]]:
    sampled = tuple(
        cpu
        for physical in CANDIDATE_PHYSICAL_CPUS
        for cpu in (physical, physical + 32)
    )
    busy = busy_fractions(sampled)
    eligible = [
        physical
        for physical in CANDIDATE_PHYSICAL_CPUS
        if busy[physical] <= 0.2 and busy[physical + 32] <= 0.2
    ]
    if len(eligible) < count:
        raise RuntimeError("insufficient idle physical cores and SMT siblings")
    chosen = eligible[:count]
    return chosen, {
        str(cpu): busy[cpu]
        for physical in chosen
        for cpu in (physical, physical + 32)
    }


def terminate_group(process: subprocess.Popen, grace: float = 30) -> int:
    if process.poll() is not None:
        return process.returncode
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    remaining = max(0.0, HARD_STOP - time())
    if remaining <= 0:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        return process.wait()
    try:
        return process.wait(timeout=max(0.01, min(grace, remaining)))
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        return process.wait()


def group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def clear_group(pgid: int, grace: float = 30) -> bool:
    """Ensure a wrapper's own process group has no surviving descendants."""
    if not group_alive(pgid):
        return True
    with suppress(ProcessLookupError):
        os.killpg(pgid, signal.SIGTERM)
    allowed_grace = min(grace, max(0.0, HARD_STOP - time()))
    deadline = monotonic() + allowed_grace
    while monotonic() < deadline:
        if not group_alive(pgid):
            return True
        sleep(0.1)
    with suppress(ProcessLookupError):
        os.killpg(pgid, signal.SIGKILL)
    deadline = monotonic() + min(5, max(0.0, HARD_STOP - time()))
    while monotonic() < deadline:
        if not group_alive(pgid):
            return True
        sleep(0.1)
    return not group_alive(pgid)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    run_root = args.run_root.resolve()
    authorization = AMAX_ROOT / "connectplay-goal-authorization-amendment-20260906-v1.json"
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        != AMAX77_BOOT_ID
        or not source.is_relative_to(AMAX_ROOT)
        or not run_root.is_relative_to(AMAX_ROOT)
        or run_root.exists()
        or not run_root.parent.is_dir()
        or not PYTHON.is_file()
        or digest(authorization) != AUTHORIZATION_SHA256
        or time() >= SOFT_STOP
        or available_memory() < MEMORY_FLOOR
        or disk_available(run_root.parent) < DISK_FLOOR
    ):
        raise RuntimeError("amax77 identity, path, authorization or resource preflight failed")

    manifest_path = source / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for relative, expected in manifest.items():
        path = (source / relative).resolve(strict=True)
        if not path.is_relative_to(source) or digest(path) != expected:
            raise ValueError(f"frozen source differs: {relative}")
    matrix = json.loads((source / "matrix.json").read_text())
    cases = matrix.get("cases", [])
    expected_configs = {(32, 8)}
    actual_configs = {
        (row.get("pairing_nodes"), row.get("order_seed")) for row in cases
    }
    if (
        matrix.get("schema") != "connectplay-strip-corner-pairing-matrix-v1"
        or len(cases) != 1
        or actual_configs != expected_configs
        or any(
            row.get("width") != 11
            or row.get("corner") != "upper"
            or row.get("max_states") != 1_000_000_000
            or row.get("seconds") != 19_800
            or Path(row.get("name", "")).name != row.get("name")
            for row in cases
        )
    ):
        raise ValueError("frozen width-11 upper matrix differs")

    wrapper = source / "tools/solve_strip_corner_pairing.py"
    native = source / "native/pairing-dfpn-compact-bytes-static"
    native_source = source / "tools/local_game_pairing_dfpn_compact_bytes.cpp"
    run_root.mkdir()
    import_environment = dict(os.environ)
    import_environment.update(
        {
            "PYTHONPATH": ":".join((str(source / "src"), str(source / "vendor"))),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
        }
    )
    import_check = subprocess.run(
        [
            str(PYTHON),
            "-c",
            "import z3; import connectplay.pairing_residual; print(z3.get_version_string())",
        ],
        cwd=source,
        env=import_environment,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    import_record = {
        "schema": "connectplay-strip-corner-runtime-import-v1",
        "returncode": import_check.returncode,
        "stdout": import_check.stdout,
        "stderr": import_check.stderr,
        "expected_z3_version": "4.16.0",
    }
    write_new(run_root / "runtime-import.json", import_record)
    if import_check.returncode != 0 or import_check.stdout.strip() != "4.16.0":
        raise RuntimeError("frozen z3/pairing-residual runtime import failed")
    events = run_root / "events.jsonl"
    stop = threading.Event()
    active: dict[int, subprocess.Popen] = {}
    active_lock = threading.Lock()

    def append_event(value: object) -> None:
        with events.open("a") as stream:
            stream.write(json.dumps(value, separators=(",", ":")) + "\n")

    def request_stop(_signum, _frame) -> None:
        stop.set()
        with active_lock:
            processes = list(active.values())
        for process in processes:
            if process.poll() is None:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGTERM)

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, request_stop)

    def resources_ok() -> bool:
        return (
            available_memory() >= MEMORY_FLOOR
            and disk_available(run_root) >= DISK_FLOOR
        )

    def run_one(cpu: int, row: dict) -> dict:
        if stop.is_set() or time() >= SOFT_STOP or not resources_ok():
            raise RuntimeError("resource or time guard stopped a launch")
        name = row["name"]
        output = run_root / name
        temporary = run_root / f"{name}-supervisor-tmp"
        temporary.mkdir()
        environment = dict(os.environ)
        environment.update(
            {
                "PYTHONPATH": ":".join((str(source / "src"), str(source / "vendor"))),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1",
                "TMPDIR": str(temporary),
                "TMP": str(temporary),
                "TEMP": str(temporary),
            }
        )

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
            str(wrapper),
            str(output),
            "--width",
            str(row["width"]),
            "--corner",
            row["corner"],
            "--native",
            str(native),
            "--native-source",
            str(native_source),
            "--max-states",
            str(row["max_states"]),
            "--seconds",
            str(row["seconds"]),
            "--pairing-nodes",
            str(row["pairing_nodes"]),
            "--order-seed",
            str(row["order_seed"]),
        ]
        started = monotonic()
        with (run_root / f"{name}.stdout").open("x") as stdout, (
            run_root / f"{name}.stderr"
        ).open("x") as stderr:
            process = subprocess.Popen(
                command,
                cwd=source,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
            )
            with active_lock:
                active[process.pid] = process
            reason = "completed"
            sibling_busy_streak = 0
            try:
                while True:
                    try:
                        code = process.wait(
                            timeout=max(0.01, min(5, HARD_STOP - time()))
                        )
                        break
                    except subprocess.TimeoutExpired:
                        if stop.is_set():
                            reason = "portfolio_stop"
                            code = terminate_group(process)
                            break
                        if time() >= HARD_STOP:
                            reason = "hard_deadline"
                            stop.set()
                            code = terminate_group(process, 0.1)
                            break
                        if time() >= SOFT_STOP:
                            reason = "soft_deadline"
                            stop.set()
                            code = terminate_group(process, max(0.1, HARD_STOP - time()))
                            break
                        if not resources_ok():
                            reason = "resource_floor"
                            stop.set()
                            code = terminate_group(process)
                            break
                        sibling_busy = busy_fractions((cpu + 32,))[cpu + 32]
                        sibling_busy_streak = (
                            sibling_busy_streak + 1 if sibling_busy > 0.2 else 0
                        )
                        if sibling_busy_streak >= 2:
                            reason = "external_smt_contention"
                            append_event(
                                {
                                    "event": "lane_yielded_for_smt_contention",
                                    "case": name,
                                    "cpu": cpu,
                                    "sibling_cpu": cpu + 32,
                                    "sibling_busy": sibling_busy,
                                }
                            )
                            code = terminate_group(process)
                            break
                        if monotonic() - started >= row["seconds"] + 300:
                            reason = "outer_timeout"
                            stop.set()
                            code = terminate_group(process)
                            break
            except BaseException:
                terminate_group(process)
                clear_group(process.pid)
                raise
            finally:
                with active_lock:
                    active.pop(process.pid, None)
        process_group_cleared = clear_group(process.pid)
        result_path = output / "result.json"
        lifecycle = {
            "case": name,
            "cpu": cpu,
            "sibling_cpu": cpu + 32,
            "pid": process.pid,
            "exit_code": code,
            "finish_reason": reason,
            "elapsed_seconds": round(monotonic() - started, 3),
            "result_sha256": digest(result_path) if result_path.is_file() else None,
            "direct_child_reaped": True,
            "process_group_cleared": process_group_cleared,
        }
        write_new(run_root / f"{name}-lifecycle.json", lifecycle)
        append_event({"event": "case_finished", **lifecycle})
        return lifecycle

    control_cpu, control_busy = select_idle_physical(1)
    append_event(
        {
            "event": "controller_started",
            "utc": datetime.now(UTC).isoformat(),
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "memory_available": available_memory(),
            "disk_available": disk_available(run_root),
            "control_cpu_busy": control_busy,
        }
    )
    control = {
        "name": "control-width09-upper-nodes032-seed008",
        "width": 9,
        "corner": "upper",
        "max_states": 5_000_000,
        "seconds": 120,
        "pairing_nodes": 32,
        "order_seed": 8,
    }
    control_lifecycle = run_one(control_cpu[0], control)
    control_result_path = run_root / control["name"] / "result.json"
    if not control_result_path.is_file():
        raise RuntimeError("width-9 upper control failed before writing a result")
    control_result = json.loads(control_result_path.read_text())
    if (
        control_lifecycle["exit_code"] != 0
        or control_result.get("status") != "unsafe"
        or control_result.get("proof_checked") is not True
    ):
        raise RuntimeError("width-9 upper control failed")

    cpus, launch_busy = select_idle_physical(len(cases))
    append_event(
        {
            "event": "portfolio_launch",
            "utc": datetime.now(UTC).isoformat(),
            "cpus": cpus,
            "cpu_busy": launch_busy,
            "memory_available": available_memory(),
            "disk_available": disk_available(run_root),
        }
    )
    lifecycles = []
    errors = []
    with ThreadPoolExecutor(max_workers=len(cases)) as executor:
        futures = {
            executor.submit(run_one, cpu, row): row["name"]
            for cpu, row in zip(cpus, cases, strict=True)
        }
        for future in as_completed(futures):
            try:
                lifecycles.append(future.result())
            except Exception as error:
                errors.append({"case": futures[future], "error": repr(error)})
                stop.set()
                request_stop(signal.SIGTERM, None)
    lifecycles.sort(key=lambda row: row["case"])
    source_unchanged = all(
        digest((source / relative).resolve(strict=True)) == expected
        for relative, expected in manifest.items()
    )
    summary = {
        "schema": "connectplay-strip-corner-pairing-batch-summary-v1",
        "finished_utc": datetime.now(UTC).isoformat(),
        "planned_cases": len(cases),
        "completed_lifecycles": len(lifecycles),
        "all_children_reaped": not active,
        "all_process_groups_cleared": len(lifecycles) == len(cases)
        and all(row["process_group_cleared"] for row in lifecycles),
        "all_exit_zero": len(lifecycles) == len(cases)
        and all(row["exit_code"] == 0 for row in lifecycles),
        "source_unchanged": source_unchanged,
        "lifecycles": lifecycles,
        "errors": errors,
        "soft_stop_utc": "2026-09-06T22:03:00Z",
        "hard_stop_utc": "2026-09-06T22:08:00Z",
    }
    write_new(run_root / "batch-summary.json", summary)
    if (
        errors
        or not summary["all_exit_zero"]
        or not summary["all_process_groups_cleared"]
        or not source_unchanged
    ):
        raise RuntimeError("width-11 upper portfolio did not close cleanly")


if __name__ == "__main__":
    main()
