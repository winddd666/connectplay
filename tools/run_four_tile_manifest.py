"""Run 887 frozen four-tile cases on guarded amax77 CPU lanes."""

import argparse
import contextlib
import hashlib
import json
import os
import resource
import signal
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic, sleep

AMAX_ROOT = Path("/home/amax/xzq")
AMAX77_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
NATIVE_SHA256 = "cea2593c5b0354b3c1380773f7779146aaef71c1687ba358a9918798d97589cb"
EVIDENCE_SHA256 = {
    "screen": "f451d9dc0fe6275642b6b0b08880210ae11e4c36c44a7b6abb6961e259502fc8",
    "screen_audit": "af52afd455f911b004be88868746eb4970503f6590baae517986bba30a0291d3",
    "top12_manifest": "e56ef22ff52230c8243cc9c3ff2547f89bec614338bc3c04000313f9064cc277",
    "top12_audit": "9c2d995e004b5f9406e8553899b0c571e3f3f7021b9e71546499871be278b485",
    "portable_native_audit": "c2e5496f61cb9e8ddcae9e9dde0f6233ba08e8b6eec31ecd8ae640fadc5e5339",
}
MEMORY_FLOOR = 256 * 1024**3
DISK_FLOOR = 100 * 1024**3
ADDRESS_LIMIT = 8 * 1024**3
WORKERS = 8
SECONDS = 15
MAX_STATES = 5_000_000
MINIMIZE_STATES = 100_000
CHILD_TIMEOUT = 180
RESERVED_CPUS = frozenset({0, 1, 4, 5})


def available_memory():
    values = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        values[key] = int(value.split()[0]) * 1024
    return values["MemAvailable"]


def free_bytes(path):
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cpu_counters():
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


def select_idle_cpus(count):
    before = cpu_counters()
    sleep(0.5)
    after = cpu_counters()
    allowed = os.sched_getaffinity(0)
    busy = {
        cpu: 1
        - (after[cpu][1] - before[cpu][1])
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
        raise RuntimeError("fewer than eight non-reserved idle amax77 CPUs are available")
    chosen = eligible[:count]
    return chosen, {str(cpu): busy[cpu] for cpu in chosen}


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("four-tile deployment source path escaped its root")
    return path


def validate_cases(prepared):
    cases = prepared.get("cases")
    required = {
        "name",
        "problem",
        "file_sha256",
        "problem_sha256",
        "pending_index",
        "rank",
        "shape_class",
        "source_lattice",
        "abstract_index_four_hnf",
        "line_classes",
        "target_variables",
    }
    if (
        prepared.get("schema") != "connectplay-four-tile-cover-manifest-v1"
        or prepared.get("cases_count") != 887
        or prepared.get("rank_first") != 13
        or prepared.get("rank_last") != 899
        or prepared.get("prior_probe_ranks") != list(range(1, 13))
        or prepared.get("evidence_sha256") != EVIDENCE_SHA256
        or prepared.get("native_format")
        != "residual-hypergraph-potential64-v1"
        or prepared.get("native_sha256") != NATIVE_SHA256
        or prepared.get("run_budget")
        != {
            "seconds": SECONDS,
            "max_states": MAX_STATES,
            "minimize_states": MINIMIZE_STATES,
            "max_rounds": 100_000,
        }
        or not isinstance(prepared.get("required_tool_sha256"), dict)
        or not prepared["required_tool_sha256"]
        or not isinstance(cases, list)
        or len(cases) != 887
        or len({row.get("name") for row in cases}) != 887
        or [row.get("pending_index") for row in cases] != list(range(1, 888))
        or [row.get("rank") for row in cases] != list(range(13, 900))
    ):
        raise ValueError("invalid prepared four-tile manifest")
    for row in cases:
        if (
            set(row) != required
            or not isinstance(row["name"], str)
            or not isinstance(row["problem"], str)
            or not isinstance(row["file_sha256"], str)
            or not isinstance(row["problem_sha256"], str)
            or type(row["shape_class"]) is not int
            or not isinstance(row["source_lattice"], list)
            or len(row["source_lattice"]) != 3
            or row["abstract_index_four_hnf"]
            not in (
                [1, 0, 4],
                [2, 0, 2],
                [2, 1, 2],
                [4, 0, 1],
                [4, 1, 1],
                [4, 2, 1],
                [4, 3, 1],
            )
            or row["line_classes"] != 192
            or type(row["target_variables"]) is not int
            or row["target_variables"] < 1
        ):
            raise ValueError("invalid four-tile manifest case")
    return cases


def validate_evidence(source, prepared):
    paths = {
        "screen": prepared["screen"],
        "screen_audit": prepared["screen_audit"],
        "top12_manifest": prepared["top12_manifest"],
        "top12_audit": prepared["top12_audit"],
        "portable_native_audit": prepared["portable_native_audit"],
    }
    if any(
        digest(safe_child(source, paths[name])) != expected
        for name, expected in EVIDENCE_SHA256.items()
    ):
        raise ValueError("frozen four-tile evidence differs before launch")


def terminate_group(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return process.wait()
    try:
        return process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        return process.wait()


def record_stop_signal(stop, received_signals, signum, _frame):
    received_signals.append(signal.Signals(signum).name)
    stop.set()


def install_stop_signal_handlers(stop, received_signals):
    def signal_handler(signum, frame):
        record_stop_signal(stop, received_signals, signum, frame)

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, signal_handler)
    return signal_handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("--workers", type=int, default=WORKERS)
    parser.add_argument("--seconds", type=int, default=SECONDS)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    run_root = args.run_root.resolve()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    allowed = sorted(os.sched_getaffinity(0))
    load_one = os.getloadavg()[0]
    load_limit = max(16.0, 0.75 * len(allowed))
    if (
        args.workers != WORKERS
        or args.seconds != SECONDS
        or os.getuid() != 1000
        or boot != AMAX77_BOOT_ID
        or not PYTHON.is_file()
        or not source.is_relative_to(AMAX_ROOT)
        or not run_root.is_relative_to(AMAX_ROOT)
        or run_root.exists()
        or not run_root.parent.is_dir()
        or available_memory() < MEMORY_FLOOR
        or free_bytes(run_root.parent) < DISK_FLOOR
        or len(allowed) < WORKERS
        or load_one > load_limit
    ):
        raise RuntimeError(
            "amax77 identity, exact arguments, output or spare-resource preflight failed"
        )
    source_manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    if any(
        digest(safe_child(source, relative)) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen four-tile source differs before launch")
    prepared_path = source / "prepared/manifest.json"
    prepared = json.loads(prepared_path.read_text())
    cases = validate_cases(prepared)
    validate_evidence(source, prepared)
    native = safe_child(source, "native/wide-residual-static")
    if digest(native) != NATIVE_SHA256:
        raise ValueError("frozen four-tile native differs before launch")
    cpus, cpu_busy = select_idle_cpus(WORKERS)
    run_root.mkdir()
    stop = threading.Event()
    received_signals = []
    install_stop_signal_handlers(stop, received_signals)

    def resources_ok():
        return (
            available_memory() >= MEMORY_FLOOR
            and free_bytes(run_root) >= DISK_FLOOR
            and os.getloadavg()[0] <= load_limit
        )

    def launch(cpu, row):
        if stop.is_set() or not resources_ok():
            stop.set()
            raise RuntimeError("resource floor reached before four-tile child launch")
        name = row["name"]
        output = run_root / name
        temporary = run_root / (name + "-supervisor-tmp")
        temporary.mkdir()
        environment = dict(os.environ)
        environment.update(
            {
                "PYTHONPATH": ":".join(
                    (str(source / "src"), str(source), str(source / "vendor"))
                ),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONOPTIMIZE": "0",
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
            str(source / "tools/run_four_tile_case.py"),
            str(source / "prepared" / row["problem"]),
            str(output),
            "--problem-file-sha256",
            row["file_sha256"],
            "--native",
            str(native),
            "--native-sha256",
            NATIVE_SHA256,
            "--seconds",
            str(SECONDS),
            "--max-states",
            str(MAX_STATES),
            "--minimize-states",
            str(MINIMIZE_STATES),
            "--max-rounds",
            "100000",
            "--process-timeout",
            str(SECONDS),
        ]
        started = monotonic()
        with (run_root / (name + ".stdout")).open("x") as stdout, (
            run_root / (name + ".stderr")
        ).open("x") as stderr:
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
            supervisor_stopped = False
            while True:
                try:
                    code = process.wait(timeout=1)
                    break
                except subprocess.TimeoutExpired:
                    if monotonic() - started >= CHILD_TIMEOUT:
                        hard_timeout = True
                        stop.set()
                        code = terminate_group(process)
                        break
                    if stop.is_set():
                        signal_stopped = bool(received_signals)
                        supervisor_stopped = not signal_stopped
                        code = terminate_group(process)
                        break
                    if not resources_ok():
                        resource_stopped = True
                        stop.set()
                        code = terminate_group(process)
                        break
        lifecycle = {
            "case": name,
            "cpu": cpu,
            "pid": process.pid,
            "exit_code": code,
            "hard_timeout": hard_timeout,
            "resource_stopped": resource_stopped,
            "signal_stopped": signal_stopped,
            "supervisor_stopped": supervisor_stopped,
            "direct_child_reaped": True,
            "seconds": round(monotonic() - started, 3),
            "summary_sha256": digest(output / "summary.json")
            if (output / "summary.json").is_file()
            else None,
        }
        with (run_root / (name + "-lifecycle.json")).open("x") as stream:
            stream.write(json.dumps(lifecycle, indent=2) + "\n")
        print(json.dumps(lifecycle), flush=True)
        return lifecycle

    def run_lane(cpu, lane):
        rows = []
        for row in lane:
            if stop.is_set():
                break
            rows.append(launch(cpu, row))
        return rows

    lanes = [cases[index::WORKERS] for index in range(WORKERS)]
    results = []
    error = None
    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = [
            executor.submit(run_lane, cpus[index], lane)
            for index, lane in enumerate(lanes)
        ]
        for future in as_completed(futures):
            try:
                results.extend(future.result())
            except Exception as caught:
                stop.set()
                error = repr(caught) if error is None else error
    results.sort(key=lambda row: row["case"])
    source_unchanged = all(
        digest(safe_child(source, relative)) == expected
        for relative, expected in source_manifest.items()
    )
    summary = {
        "schema": "connectplay-four-tile-cover-batch-v1",
        "boot_id": boot,
        "uid": os.getuid(),
        "workers": WORKERS,
        "seconds_per_case": SECONDS,
        "max_states": MAX_STATES,
        "minimize_states": MINIMIZE_STATES,
        "results": results,
        "completed_cases": len(results),
        "all_exit_zero": len(results) == len(cases)
        and all(row["exit_code"] == 0 for row in results),
        "all_children_reaped": all(row["direct_child_reaped"] for row in results),
        "no_hard_timeouts": not any(row["hard_timeout"] for row in results),
        "no_resource_stops": not any(row["resource_stopped"] for row in results),
        "no_signal_stops": not any(row["signal_stopped"] for row in results),
        "no_supervisor_stops": not any(
            row["supervisor_stopped"] for row in results
        ),
        "source_unchanged": source_unchanged,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": digest(prepared_path),
        "evidence_sha256": EVIDENCE_SHA256,
        "native_sha256": digest(native),
        "memory_floor_bytes": MEMORY_FLOOR,
        "disk_floor_bytes": DISK_FLOOR,
        "address_limit_bytes": ADDRESS_LIMIT,
        "load_one_at_preflight": load_one,
        "load_limit": load_limit,
        "allowed_cpus": allowed,
        "reserved_cpus": sorted(RESERVED_CPUS),
        "lane_cpus": cpus,
        "lane_cpu_busy_fraction": cpu_busy,
        "supervisor_error": error,
        "received_signals": received_signals,
    }
    with (run_root / "batch-summary.json").open("x") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    if not all(
        (
            summary["all_exit_zero"],
            summary["all_children_reaped"],
            summary["no_hard_timeouts"],
            summary["no_resource_stops"],
            summary["no_signal_stops"],
            summary["no_supervisor_stops"],
            summary["source_unchanged"],
            summary["supervisor_error"] is None,
        )
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
