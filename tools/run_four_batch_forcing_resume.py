"""Resume 450 forcing-tree tasks on four guarded amax77 CPU lanes."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import resource
import signal
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep

AMAX_ROOT = Path("/home/amax/xzq")
AMAX77_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/"
    "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
MEMORY_FLOOR = 256 * 1024**3
DISK_FLOOR = 100 * 1024**3
ADDRESS_LIMIT = 1024**3
WORKERS = 4
CHILD_TIMEOUT = 1800
RESERVED_CPUS = frozenset({0, 1, 4, 5})
SOFT_STOP = datetime(2026, 9, 6, 11, 59, tzinfo=UTC).timestamp()
HARD_STOP = datetime(2026, 9, 6, 12, 0, tzinfo=UTC).timestamp()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def free_bytes(path: Path) -> int:
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def cpu_counters() -> dict[int, tuple[int, int]]:
    counters = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:]))
            counters[int(fields[0][3:])] = (
                sum(values[:8]),
                values[3] + values[4],
            )
    return counters


def select_idle_cpus(count: int) -> tuple[list[int], dict[str, float]]:
    before = cpu_counters()
    sleep(1)
    after = cpu_counters()
    allowed = os.sched_getaffinity(0)
    busy = {
        cpu: 1
        - (after[cpu][1] - before[cpu][1])
        / max(1, after[cpu][0] - before[cpu][0])
        for cpu in allowed
        if cpu in before and cpu in after
    }
    eligible = sorted(
        (
            cpu
            for cpu in allowed
            if cpu not in RESERVED_CPUS and busy.get(cpu, 1.0) <= 0.20
        ),
        key=lambda cpu: (busy[cpu], cpu),
    )
    if len(eligible) < count:
        raise RuntimeError("fewer than four allowed idle amax77 CPUs are available")
    selected = eligible[:count]
    return selected, {str(cpu): busy[cpu] for cpu in selected}


def safe_child(root: Path, relative: str) -> Path:
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("frozen forcing source path escaped its root")
    return path


def terminate_group(process: subprocess.Popen) -> int:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    try:
        return process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        return process.wait()


def validate_prepared(source: Path) -> tuple[dict, list[dict]]:
    prepared_path = source / "prepared/manifest.json"
    prepared = json.loads(prepared_path.read_text())
    cases = prepared.get("cases")
    if (
        prepared.get("schema")
        != "connectplay-four-batch-forcing-resume-manifest-v1"
        or prepared.get("completed_cases") != 281
        or prepared.get("remaining_cases") != 450
        or prepared.get("remaining_input_type_counts")
        != {"7": 75, "8": 375}
        or prepared.get("maximum_maker_moves") != 8
        or prepared.get("verified_board_sizes") != [24, 36, 48]
        or not isinstance(cases, list)
        or len(cases) != 450
        or [row.get("resume_sequence") for row in cases] != list(range(1, 451))
        or len({row.get("name") for row in cases}) != 450
    ):
        raise ValueError("invalid frozen forcing task manifest")
    for row in cases:
        task_path = safe_child(source / "prepared", row["task"])
        if digest(task_path) != row["task_sha256"]:
            raise ValueError(f"forcing task digest differs: {row['name']}")
    return prepared, cases


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("--workers", type=int, default=WORKERS)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    run_root = args.run_root.resolve()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    load_one = os.getloadavg()[0]
    load_limit = max(24.0, 0.75 * len(os.sched_getaffinity(0)))
    if (
        args.workers != WORKERS
        or os.getuid() != 1000
        or boot != AMAX77_BOOT_ID
        or not PYTHON.is_file()
        or not source.is_relative_to(AMAX_ROOT)
        or not run_root.is_relative_to(AMAX_ROOT)
        or run_root.exists()
        or not run_root.parent.is_dir()
        or available_memory() < MEMORY_FLOOR
        or free_bytes(run_root.parent) < DISK_FLOOR
        or len(os.sched_getaffinity(0)) < WORKERS
        or load_one > load_limit
        or time.time() >= SOFT_STOP
    ):
        raise RuntimeError("amax77 identity, output, or resource preflight failed")
    source_manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    if any(
        digest(safe_child(source, relative)) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen forcing source differs before launch")
    prepared, cases = validate_prepared(source)
    worker = source / "tools/run_four_batch_forcing_type.py"
    if digest(worker) != prepared["required_tool_sha256"][
        "tools/run_four_batch_forcing_type.py"
    ]:
        raise ValueError("frozen forcing worker differs")
    cpus, cpu_busy = select_idle_cpus(WORKERS)
    run_root.mkdir()
    results_root = run_root / "results"
    results_root.mkdir()
    stop = threading.Event()
    received_signals = []
    stop_reasons = []

    def on_signal(signum, _frame):
        received_signals.append(signal.Signals(signum).name)
        stop_reasons.append("signal")
        stop.set()

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, on_signal)

    def floors_ok() -> bool:
        return (
            available_memory() >= MEMORY_FLOOR
            and free_bytes(run_root) >= DISK_FLOOR
        )

    def wait_to_launch() -> bool:
        while not stop.is_set():
            if time.time() >= SOFT_STOP:
                stop_reasons.append("soft_stop")
                stop.set()
                return False
            if not floors_ok():
                stop_reasons.append("resource_floor")
                stop.set()
                return False
            if os.getloadavg()[0] <= load_limit:
                return True
            sleep(2)
        return False

    def launch(cpu: int, row: dict) -> dict:
        task = source / "prepared" / row["task"]
        result = results_root / f"{row['name']}.json.gz"
        environment = dict(os.environ)
        environment.update(
            {
                "PYTHONPATH": os.pathsep.join((str(source / "src"), str(source))),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1",
            }
        )

        def limits() -> None:
            os.nice(19)
            os.sched_setaffinity(0, {cpu})
            resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

        command = [
            str(PYTHON),
            str(worker),
            str(task),
            str(result),
            "--task-sha256",
            row["task_sha256"],
        ]
        started = monotonic()
        stdout_path = run_root / f"{row['name']}.stdout"
        stderr_path = run_root / f"{row['name']}.stderr"
        with stdout_path.open("x") as stdout, stderr_path.open("x") as stderr:
            process = subprocess.Popen(
                command,
                cwd=source,
                env=environment,
                stdout=stdout,
                stderr=stderr,
                preexec_fn=limits,
                start_new_session=True,
            )
            hard_timeout = False
            resource_stopped = False
            signal_stopped = False
            deadline_stopped = False
            while True:
                try:
                    code = process.wait(timeout=1)
                    break
                except subprocess.TimeoutExpired:
                    if monotonic() - started >= CHILD_TIMEOUT:
                        hard_timeout = True
                        code = terminate_group(process)
                        break
                    if stop.is_set():
                        signal_stopped = bool(received_signals)
                        code = terminate_group(process)
                        break
                    if time.time() >= HARD_STOP:
                        deadline_stopped = True
                        stop_reasons.append("hard_stop")
                        stop.set()
                        code = terminate_group(process)
                        break
                    if not floors_ok():
                        resource_stopped = True
                        stop_reasons.append("resource_floor")
                        stop.set()
                        code = terminate_group(process)
                        break
        lifecycle = {
            "name": row["name"],
            "cpu": cpu,
            "pid": process.pid,
            "exit_code": code,
            "hard_timeout": hard_timeout,
            "resource_stopped": resource_stopped,
            "signal_stopped": signal_stopped,
            "deadline_stopped": deadline_stopped,
            "direct_child_reaped": True,
            "seconds": round(monotonic() - started, 3),
            "result_sha256": digest(result) if result.is_file() else None,
        }
        lifecycle_path = run_root / f"{row['name']}-lifecycle.json"
        lifecycle_path.write_text(json.dumps(lifecycle, indent=2) + "\n")
        print(json.dumps(lifecycle), flush=True)
        return lifecycle

    def run_lane(cpu: int, lane: list[dict]) -> list[dict]:
        rows = []
        for row in lane:
            if not wait_to_launch():
                break
            try:
                rows.append(launch(cpu, row))
            except Exception as caught:
                lifecycle = {
                    "name": row["name"],
                    "cpu": cpu,
                    "pid": None,
                    "exit_code": None,
                    "hard_timeout": False,
                    "resource_stopped": False,
                    "signal_stopped": False,
                    "deadline_stopped": False,
                    "direct_child_reaped": True,
                    "seconds": 0.0,
                    "result_sha256": None,
                    "error": repr(caught),
                }
                lifecycle_path = run_root / f"{row['name']}-lifecycle.json"
                lifecycle_path.write_text(json.dumps(lifecycle, indent=2) + "\n")
                print(json.dumps(lifecycle), flush=True)
                rows.append(lifecycle)
        return rows

    lanes = [cases[index::WORKERS] for index in range(WORKERS)]
    lifecycles = []
    error = None
    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = [
            executor.submit(run_lane, cpus[index], lane)
            for index, lane in enumerate(lanes)
        ]
        for future in as_completed(futures):
            try:
                lifecycles.extend(future.result())
            except Exception as caught:
                if error is None:
                    error = repr(caught)
    lifecycles.sort(key=lambda row: row["name"])
    source_unchanged = all(
        digest(safe_child(source, relative)) == expected
        for relative, expected in source_manifest.items()
    )
    summary = {
        "schema": "connectplay-four-batch-forcing-resume-run-v1",
        "boot_id": boot,
        "uid": os.getuid(),
        "workers": WORKERS,
        "nice": 19,
        "address_limit_bytes_per_child": ADDRESS_LIMIT,
        "memory_floor_bytes": MEMORY_FLOOR,
        "disk_floor_bytes": DISK_FLOOR,
        "load_limit": load_limit,
        "load_one_at_preflight": load_one,
        "selected_cpus": cpus,
        "selected_cpu_busy_fraction": cpu_busy,
        "reserved_cpus": sorted(RESERVED_CPUS),
        "lifecycles": lifecycles,
        "completed_cases": len(lifecycles),
        "all_exit_zero": len(lifecycles) == len(cases)
        and all(row["exit_code"] == 0 for row in lifecycles),
        "all_children_reaped": all(
            row["direct_child_reaped"] for row in lifecycles
        ),
        "no_hard_timeouts": not any(row["hard_timeout"] for row in lifecycles),
        "no_resource_stops": not any(
            row["resource_stopped"] for row in lifecycles
        ),
        "no_signal_stops": not any(row["signal_stopped"] for row in lifecycles),
        "no_deadline_stops": not any(
            row["deadline_stopped"] for row in lifecycles
        ),
        "source_unchanged": source_unchanged,
        "supervisor_error": error,
        "received_signals": received_signals,
        "stop_reasons": stop_reasons,
        "soft_stop_utc": "2026-09-06T11:59:00Z",
        "hard_stop_utc": "2026-09-06T12:00:00Z",
    }
    (run_root / "batch-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )
    if not source_unchanged or error is not None:
        raise RuntimeError("forcing batch did not complete cleanly")


if __name__ == "__main__":
    main()
