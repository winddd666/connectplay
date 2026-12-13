"""Run 79 frozen diagonal paired-tile cases on guarded amax77 CPUs."""

import argparse
import hashlib
import json
import os
import resource
import signal
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

AMAX_ROOT = Path("/home/amax/xzq")
AMAX77_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
MEMORY_FLOOR = 256 * 1024**3
DISK_FLOOR = 100 * 1024**3
ADDRESS_LIMIT = 8 * 1024**3
WORKERS = 8
SECONDS = 120
MAX_STATES = 5_000_000
CHILD_TIMEOUT = 420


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


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("diagonal deployment source path escaped its root")
    return path


def validate_cases(prepared):
    cases = prepared.get("cases")
    required = {
        "name",
        "problem",
        "file_sha256",
        "problem_sha256",
        "pending_index",
        "priority",
        "shape_class",
        "source_lattice",
        "line_classes",
        "target_variables",
        "seed_cores",
        "prior_status",
        "max_states",
    }
    if (
        prepared.get("schema")
        != "connectplay-paired-tile-diagonal-cover-manifest-v1"
        or prepared.get("source_sat_cases") != 91
        or prepared.get("excluded_probe_cases") != 12
        or prepared.get("cases_count") != 79
        or prepared.get("source_status_counts")
        != {"unknown_template_time": 1, "unprobed": 78}
        or prepared.get("seconds_per_case") != SECONDS
        or prepared.get("max_states") != MAX_STATES
        or prepared.get("minimize_states") != 100_000
        or prepared.get("seeded_cases") != 1
        or prepared.get("seed_cores") != 11
        or not isinstance(cases, list)
        or len(cases) != 79
        or len({row.get("name") for row in cases}) != 79
        or [row.get("pending_index") for row in cases] != list(range(1, 80))
    ):
        raise ValueError("invalid diagonal paired-tile manifest")
    priorities = []
    for row in cases:
        if (
            set(row) != required
            or not isinstance(row["name"], str)
            or not isinstance(row["problem"], str)
            or not isinstance(row["file_sha256"], str)
            or not isinstance(row["problem_sha256"], str)
            or type(row["priority"]) is not int
            or type(row["shape_class"]) is not int
            or not isinstance(row["source_lattice"], list)
            or len(row["source_lattice"]) != 3
            or row["line_classes"] != 96
            or type(row["target_variables"]) is not int
            or row["target_variables"] < 1
            or row["seed_cores"] not in (0, 11)
            or row["prior_status"] not in (None, "unknown_template_time")
            or row["max_states"] != MAX_STATES
            or (row["seed_cores"] == 11)
            != (row["prior_status"] == "unknown_template_time")
        ):
            raise ValueError("invalid diagonal paired-tile case")
        priorities.append(row["priority"])
    if priorities != sorted(priorities) or len(set(priorities)) != 79:
        raise ValueError("diagonal pending priorities differ")
    return cases


def terminate_group(process):
    os.killpg(process.pid, signal.SIGTERM)
    try:
        return process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        return process.wait()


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
    load_limit = max(8.0, 0.75 * len(allowed))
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
        raise ValueError("frozen diagonal source differs before launch")
    prepared_path = source / "prepared/manifest.json"
    prepared = json.loads(prepared_path.read_text())
    cases = validate_cases(prepared)
    run_root.mkdir()

    def launch(cpu, row):
        if (
            available_memory() < MEMORY_FLOOR
            or free_bytes(run_root) < DISK_FLOOR
            or os.getloadavg()[0] > load_limit
        ):
            raise RuntimeError("resource floor reached before diagonal child launch")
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
            str(source / "tools/run_paired_tile_diagonal_case.py"),
            str(source / "prepared" / row["problem"]),
            str(output),
            "--problem-file-sha256",
            row["file_sha256"],
            "--native",
            str(source / "native/local_game_residual"),
            "--seconds",
            str(SECONDS),
            "--max-states",
            str(MAX_STATES),
            "--minimize-states",
            "100000",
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
            while True:
                try:
                    code = process.wait(timeout=5)
                    break
                except subprocess.TimeoutExpired:
                    elapsed = monotonic() - started
                    if elapsed >= CHILD_TIMEOUT:
                        hard_timeout = True
                        code = terminate_group(process)
                        break
                    if (
                        available_memory() < MEMORY_FLOOR
                        or free_bytes(run_root) < DISK_FLOOR
                    ):
                        resource_stopped = True
                        code = terminate_group(process)
                        break
        lifecycle = {
            "case": name,
            "cpu": cpu,
            "pid": process.pid,
            "exit_code": code,
            "hard_timeout": hard_timeout,
            "resource_stopped": resource_stopped,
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
        return [launch(cpu, row) for row in lane]

    lanes = [cases[index::WORKERS] for index in range(WORKERS)]
    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = [
            executor.submit(run_lane, allowed[index], lane)
            for index, lane in enumerate(lanes)
        ]
        for future in as_completed(futures):
            results.extend(future.result())
    results.sort(key=lambda row: row["case"])
    source_unchanged = all(
        digest(safe_child(source, relative)) == expected
        for relative, expected in source_manifest.items()
    )
    summary = {
        "schema": "connectplay-paired-tile-diagonal-cover-batch-v1",
        "boot_id": boot,
        "uid": os.getuid(),
        "workers": WORKERS,
        "seconds_per_case": SECONDS,
        "max_states": MAX_STATES,
        "results": results,
        "all_exit_zero": all(row["exit_code"] == 0 for row in results),
        "all_children_reaped": all(row["direct_child_reaped"] for row in results),
        "no_hard_timeouts": not any(row["hard_timeout"] for row in results),
        "no_resource_stops": not any(row["resource_stopped"] for row in results),
        "source_unchanged": source_unchanged,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": digest(prepared_path),
        "memory_floor_bytes": MEMORY_FLOOR,
        "disk_floor_bytes": DISK_FLOOR,
        "address_limit_bytes": ADDRESS_LIMIT,
        "load_one_at_preflight": load_one,
        "load_limit": load_limit,
        "allowed_cpus": allowed,
        "lane_cpus": allowed[:WORKERS],
    }
    with (run_root / "batch-summary.json").open("x") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    if not all(
        (
            summary["all_exit_zero"],
            summary["all_children_reaped"],
            summary["no_hard_timeouts"],
            summary["no_resource_stops"],
            summary["source_unchanged"],
        )
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
