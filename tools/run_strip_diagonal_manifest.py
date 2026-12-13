"""Run the accepted width-10 alternating-diagonal search on spare amax77 CPUs."""

import argparse
import hashlib
import json
import os
import resource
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
NATIVE_SHA256 = "b6fe59509c2bb1412d2bbb17fa1a72c5e786ca62eb2ab98928284855cd7888db"
SOURCE_SHA256 = "23ef71cbf8502ee3dd8bf01318a1887419e981b129e56a9bad3c9ce89a18bd5b"
MEMORY_FLOOR = 256 * 1024**3
DISK_FLOOR = 100 * 1024**3
ADDRESS_LIMIT = 64 * 1024**3
WORKERS = 4
SECONDS = 7200
MAX_STATES = 1_000_000_000
SOFT_STOP_EPOCH = datetime(2026, 9, 6, 11, 59, tzinfo=UTC).timestamp()
HARD_DEADLINE_EPOCH = datetime(2026, 9, 6, 12, 0, tzinfo=UTC).timestamp()
RESERVED_CPUS = frozenset(
    (0, 1, 2, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15, 16, 17,
     18, 20, 21, 22, 23, 26, 31)
)
EXPECTED_CASES = tuple(
    (f"strip-10-diagonal-a-nodes{nodes:03d}-seed{seed:03d}", 10, nodes, seed)
    for nodes in (0, 32)
    for seed in (0, 8)
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def available_memory():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def free_bytes(path):
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def cpu_counters():
    counters = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:]))
            counters[int(fields[0][3:])] = (sum(values[:8]), values[3] + values[4])
    return counters


def select_idle_cpus(count):
    before = cpu_counters()
    sleep(0.5)
    after = cpu_counters()
    allowed = os.sched_getaffinity(0)
    busy = {
        cpu: 1 - (after[cpu][1] - before[cpu][1])
        / max(1, after[cpu][0] - before[cpu][0])
        for cpu in allowed
    }
    eligible = sorted(
        (
            cpu
            for cpu in allowed
            if cpu not in RESERVED_CPUS and busy[cpu] <= 0.2
        ),
        key=lambda cpu: (busy[cpu], cpu),
    )
    if len(eligible) < count:
        raise RuntimeError("fewer than four unreserved idle amax77 CPUs are available")
    return eligible[:count], {str(cpu): busy[cpu] for cpu in eligible[:count]}


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("frozen strip source path escaped its root")
    return path


def terminate_group(process, grace_seconds=5):
    if process.poll() is not None:
        return process.returncode
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    try:
        return process.wait(timeout=max(0.1, grace_seconds))
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        return process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    run_root = args.run_root.resolve()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    load_one = os.getloadavg()[0]
    load_limit = max(24.0, 0.75 * len(os.sched_getaffinity(0)))
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or boot != AMAX77_BOOT_ID
        or not PYTHON.is_file()
        or not source.is_relative_to(AMAX_ROOT)
        or not run_root.is_relative_to(AMAX_ROOT)
        or run_root.exists()
        or not run_root.parent.is_dir()
        or available_memory() < MEMORY_FLOOR
        or free_bytes(run_root.parent) < DISK_FLOOR
        or load_one > load_limit
        or time() >= SOFT_STOP_EPOCH
    ):
        raise RuntimeError("amax77 identity, output or spare-resource preflight failed")
    manifest_path = source / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if any(
        digest(safe_child(source, relative)) != expected
        for relative, expected in manifest.items()
    ):
        raise ValueError("frozen strip source differs before launch")
    matrix_path = safe_child(source, "matrix.json")
    matrix = json.loads(matrix_path.read_text())
    actual_cases = tuple(
        (row.get("name"), row.get("width"), row.get("pairing_nodes"), row.get("order_seed"))
        for row in matrix.get("cases", ())
    )
    if (
        matrix.get("schema") != "connectplay-strip-diagonal-budget-v1"
        or actual_cases != EXPECTED_CASES
        or any(
            row.get("max_states") != MAX_STATES
            or row.get("seconds") != SECONDS
            or row.get("pairing_nodes") not in (0, 32)
            or row.get("order_seed") not in (0, 8)
            for row in matrix["cases"]
        )
    ):
        raise ValueError("frozen strip matrix differs")
    native = safe_child(source, "native/pairing-dfpn-portfolio-static")
    native_source = safe_child(source, "tools/local_game_pairing_dfpn_v2.cpp")
    if digest(native) != NATIVE_SHA256 or digest(native_source) != SOURCE_SHA256:
        raise ValueError("accepted pairing DFPN binary or source differs")
    cpus, cpu_busy = select_idle_cpus(WORKERS)
    run_root.mkdir()
    stop = threading.Event()
    active = {}
    active_lock = threading.Lock()

    def request_stop(_signum, _frame):
        stop.set()
        with active_lock:
            processes = list(active.values())
        for process in processes:
            if process.poll() is None:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGTERM)

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, request_stop)

    def resources_ok():
        return (
            available_memory() >= MEMORY_FLOOR
            and free_bytes(run_root) >= DISK_FLOOR
            and os.getloadavg()[0] <= load_limit
        )

    def launch(cpu, row):
        if stop.is_set() or not resources_ok() or time() >= SOFT_STOP_EPOCH:
            stop.set()
            raise RuntimeError("resource floor reached before strip child launch")
        output = run_root / row["name"]
        temporary = run_root / (row["name"] + "-supervisor-tmp")
        temporary.mkdir()
        max_states = row.get("max_states", MAX_STATES)
        seconds = row.get("seconds", SECONDS)
        environment = dict(os.environ)
        environment.update(
            {
                "PYTHONPATH": ":".join(
                    (str(source / "src"), str(source), str(source / "vendor"))
                ),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1",
                "TMPDIR": str(temporary),
                "TMP": str(temporary),
                "TEMP": str(temporary),
            }
        )

        def limits():
            os.nice(19)
            os.sched_setaffinity(0, {cpu})
            resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

        command = [
            str(PYTHON),
            str(source / "tools/solve_strip_diagonal_periodic.py"),
            str(output),
            "--native",
            str(native),
            "--native-source",
            str(native_source),
            "--width",
            str(row["width"]),
            "--pairing-nodes",
            str(row["pairing_nodes"]),
            "--order-seed",
            str(row["order_seed"]),
            "--max-states",
            str(max_states),
            "--seconds",
            str(seconds),
        ]
        started = monotonic()
        with (run_root / (row["name"] + ".stdout")).open("x") as stdout, (
            run_root / (row["name"] + ".stderr")
        ).open("x") as stderr:
            process = subprocess.Popen(
                command,
                cwd=source,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                preexec_fn=limits,
                start_new_session=True,
            )
            with active_lock:
                active[process.pid] = process
            hard_timeout = False
            resource_stopped = False
            soft_deadline_stopped = False
            hard_deadline_stopped = False
            try:
                while True:
                    try:
                        code = process.wait(timeout=5)
                        break
                    except subprocess.TimeoutExpired:
                        if time() >= HARD_DEADLINE_EPOCH:
                            hard_deadline_stopped = True
                            stop.set()
                            code = terminate_group(process, grace_seconds=0.1)
                            break
                        if time() >= SOFT_STOP_EPOCH:
                            soft_deadline_stopped = True
                            stop.set()
                            code = terminate_group(
                                process,
                                grace_seconds=max(0.1, HARD_DEADLINE_EPOCH - time()),
                            )
                            break
                        if monotonic() - started >= seconds + 300:
                            hard_timeout = True
                            stop.set()
                            code = terminate_group(process)
                            break
                        if stop.is_set() or not resources_ok():
                            resource_stopped = True
                            stop.set()
                            code = terminate_group(process)
                            break
            finally:
                with active_lock:
                    active.pop(process.pid, None)
        result_path = output / "result.json"
        lifecycle = {
            "case": row["name"],
            "cpu": cpu,
            "pid": process.pid,
            "exit_code": code,
            "hard_timeout": hard_timeout,
            "resource_stopped": resource_stopped,
            "soft_deadline_stopped": soft_deadline_stopped,
            "hard_deadline_stopped": hard_deadline_stopped,
            "direct_child_reaped": True,
            "seconds": round(monotonic() - started, 3),
            "result_sha256": digest(result_path) if result_path.is_file() else None,
        }
        with (run_root / (row["name"] + "-lifecycle.json")).open("x") as stream:
            stream.write(json.dumps(lifecycle, indent=2) + "\n")
        print(json.dumps(lifecycle), flush=True)
        return lifecycle

    control = {
        "name": "control-strip-09-diagonal-a-nodes032-seed008",
        "width": 9,
        "pairing_nodes": 32,
        "order_seed": 8,
        "max_states": 5_000_000,
        "seconds": 60,
    }
    control_result = launch(cpus[0], control)
    result = json.loads((run_root / control["name"] / "result.json").read_text())
    if (
        control_result["exit_code"] != 0
        or result.get("status") != "unsafe"
        or result.get("proof_checked") is not True
    ):
        raise RuntimeError("known width-9 control did not independently replay")

    rows = []
    error = None
    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {
            executor.submit(launch, cpu, row): row["name"]
            for cpu, row in zip(cpus, matrix["cases"], strict=True)
        }
        for future in as_completed(futures):
            try:
                rows.append(future.result())
            except Exception as caught:
                stop.set()
                if error is None:
                    error = repr(caught)
    rows.sort(key=lambda row: row["case"])
    source_unchanged = all(
        digest(safe_child(source, relative)) == expected
        for relative, expected in manifest.items()
    )
    summary = {
        "schema": "connectplay-strip-diagonal-budget-batch-v1",
        "boot_id": boot,
        "uid": os.getuid(),
        "workers": WORKERS,
        "cases": len(matrix["cases"]),
        "max_states": MAX_STATES,
        "seconds_per_case": SECONDS,
        "pairing_nodes": [0, 32],
        "order_seeds": [0, 8],
        "control": control_result,
        "results": rows,
        "completed_cases": len(rows),
        "all_exit_zero": len(rows) == len(matrix["cases"])
        and all(row["exit_code"] == 0 for row in rows),
        "all_children_reaped": all(row["direct_child_reaped"] for row in rows),
        "no_hard_timeouts": not any(row["hard_timeout"] for row in rows),
        "no_resource_stops": not any(row["resource_stopped"] for row in rows),
        "no_soft_deadline_stops": not any(row["soft_deadline_stopped"] for row in rows),
        "no_hard_deadline_stops": not any(row["hard_deadline_stopped"] for row in rows),
        "source_unchanged": source_unchanged,
        "source_manifest_sha256": digest(manifest_path),
        "matrix_sha256": digest(matrix_path),
        "native_sha256": digest(native),
        "native_source_sha256": digest(native_source),
        "memory_floor_bytes": MEMORY_FLOOR,
        "disk_floor_bytes": DISK_FLOOR,
        "address_limit_bytes_per_child": ADDRESS_LIMIT,
        "load_one_at_preflight": load_one,
        "load_limit": load_limit,
        "maximum_selected_cpu_busy_fraction": 0.2,
        "soft_stop_utc": "2026-09-06T11:59:00Z",
        "hard_deadline_utc": "2026-09-06T12:00:00Z",
        "reserved_cpus": sorted(RESERVED_CPUS),
        "lane_cpus": cpus,
        "lane_cpu_busy_fraction": cpu_busy,
        "supervisor_error": error,
    }
    with (run_root / "batch-summary.json").open("x") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    if not all(
        (
            summary["all_exit_zero"],
            summary["all_children_reaped"],
            summary["no_hard_timeouts"],
            summary["no_resource_stops"],
            summary["no_soft_deadline_stops"],
            summary["no_hard_deadline_stops"],
            summary["source_unchanged"],
            summary["supervisor_error"] is None,
        )
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
