"""Run 161 frozen paired-tile continuations on guarded amax77 CPUs."""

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

AMAX77_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
MEMORY_FLOOR = 256 * 1024**3
DISK_FLOOR = 50 * 1024**3
ADDRESS_LIMIT = 8 * 1024**3
WORKERS = 8
SECONDS = 120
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


def validate_cases(prepared):
    cases = prepared.get("cases")
    required = {
        "name",
        "source_name",
        "problem",
        "file_sha256",
        "problem_sha256",
        "retry_index",
        "priority",
        "shape_class",
        "source_lattice",
        "pair_axis",
        "line_classes",
        "target_variables",
        "seed_cores",
        "prior_status",
        "prior_result_sha256",
        "max_states",
    }
    if (
        prepared.get("schema")
        != "connectplay-paired-tile-cover-retry-manifest-v1"
        or prepared.get("cases_count") != 161
        or prepared.get("seconds_per_case") != SECONDS
        or prepared.get("prior_status_counts")
        != {"unknown_local_budget": 1, "unknown_template_time": 160}
        or prepared.get("budget_counts") != {"5000000": 160, "20000000": 1}
        or not isinstance(cases, list)
        or len(cases) != 161
        or len({row.get("name") for row in cases}) != 161
        or [row.get("retry_index") for row in cases] != list(range(1, 162))
    ):
        raise ValueError("invalid paired retry manifest")
    for row in cases:
        expected_budget = (
            20_000_000
            if row.get("prior_status") == "unknown_local_budget"
            else 5_000_000
        )
        if (
            set(row) != required
            or not isinstance(row["name"], str)
            or not isinstance(row["source_name"], str)
            or not isinstance(row["problem"], str)
            or not isinstance(row["file_sha256"], str)
            or not isinstance(row["problem_sha256"], str)
            or type(row["priority"]) is not int
            or type(row["shape_class"]) is not int
            or not isinstance(row["source_lattice"], list)
            or len(row["source_lattice"]) != 3
            or row["pair_axis"] not in (0, 1)
            or row["line_classes"] != 96
            or type(row["target_variables"]) is not int
            or row["target_variables"] < 1
            or type(row["seed_cores"]) is not int
            or row["seed_cores"] < 1
            or row["prior_status"]
            not in {"unknown_local_budget", "unknown_template_time"}
            or row["max_states"] != expected_budget
        ):
            raise ValueError("invalid paired retry case")
    return cases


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
    if (
        args.workers != WORKERS
        or args.seconds != SECONDS
        or os.getuid() != 1000
        or boot != AMAX77_BOOT_ID
        or not PYTHON.is_file()
        or not run_root.is_relative_to("/home/amax/xzq")
        or run_root.exists()
        or not run_root.parent.is_dir()
        or available_memory() < MEMORY_FLOOR
        or free_bytes(run_root.parent) < DISK_FLOOR
        or len(allowed) < WORKERS
        or load_one > max(8.0, 0.75 * len(allowed))
    ):
        raise RuntimeError(
            "amax77 identity, exact retry arguments, output or spare-resource "
            "preflight failed"
        )
    source_manifest = json.loads((source / "source-manifest.json").read_text())
    if any(
        digest(source / relative) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen paired retry source differs before launch")
    prepared = json.loads((source / "prepared/manifest.json").read_text())
    cases = validate_cases(prepared)
    run_root.mkdir()

    def launch(index, row):
        if available_memory() < MEMORY_FLOOR or free_bytes(run_root) < DISK_FLOOR:
            raise RuntimeError("resource floor reached before paired retry child launch")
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
        cpu = allowed[index % WORKERS]

        def limits():
            os.nice(19)
            os.sched_setaffinity(0, {cpu})
            resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

        command = [
            str(PYTHON),
            str(source / "tools/run_paired_tile_case.py"),
            str(source / "prepared" / row["problem"]),
            str(output),
            "--problem-file-sha256",
            row["file_sha256"],
            "--native",
            str(source / "native/local_game_residual"),
            "--seconds",
            str(SECONDS),
            "--max-states",
            str(row["max_states"]),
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
            timed_out = False
            try:
                code = process.wait(timeout=CHILD_TIMEOUT)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    code = process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    code = process.wait()
        lifecycle = {
            "case": name,
            "cpu": cpu,
            "pid": process.pid,
            "exit_code": code,
            "hard_timeout": timed_out,
            "direct_child_reaped": True,
            "seconds": round(monotonic() - started, 3),
            "summary_sha256": digest(output / "summary.json")
            if (output / "summary.json").is_file()
            else None,
        }
        with (run_root / (name + "-lifecycle.json")).open("x") as stream:
            stream.write(json.dumps(lifecycle, indent=2) + "\n")
        return lifecycle

    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = [
            executor.submit(launch, index, row) for index, row in enumerate(cases)
        ]
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(json.dumps(result), flush=True)
    source_unchanged = all(
        digest(source / relative) == expected
        for relative, expected in source_manifest.items()
    )
    summary = {
        "schema": "connectplay-paired-tile-cover-retry-batch-v1",
        "boot_id": boot,
        "uid": os.getuid(),
        "workers": WORKERS,
        "seconds_per_case": SECONDS,
        "results": results,
        "all_exit_zero": all(row["exit_code"] == 0 for row in results),
        "all_children_reaped": all(row["direct_child_reaped"] for row in results),
        "no_hard_timeouts": not any(row["hard_timeout"] for row in results),
        "source_unchanged": source_unchanged,
        "memory_floor_bytes": MEMORY_FLOOR,
        "disk_floor_bytes": DISK_FLOOR,
        "address_limit_bytes": ADDRESS_LIMIT,
        "load_one_at_preflight": load_one,
        "allowed_cpus": allowed,
        "budget_counts": prepared["budget_counts"],
    }
    with (run_root / "batch-summary.json").open("x") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    if (
        not summary["all_exit_zero"]
        or not summary["all_children_reaped"]
        or not summary["source_unchanged"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
