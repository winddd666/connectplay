"""Run a frozen lattice-cover manifest on guarded amax77 CPU cores."""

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
CHILD_TIMEOUT = 420


def available_memory():
    rows = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        rows[key] = int(value.split()[0]) * 1024
    return rows["MemAvailable"]


def free_bytes(path):
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_cases(prepared):
    cases = prepared.get("cases")
    if (prepared.get("schema") != "connectplay-lattice-cover-manifest-v1"
            or not isinstance(cases, list) or not cases
            or len({row.get("name") for row in cases}) != len(cases)):
        raise ValueError("invalid prepared lattice-cover manifest")
    required = {
        "name", "problem", "file_sha256", "problem_sha256", "period",
        "line_classes", "target_variables", "seed_cores",
    }
    optional = {"shape_class", "lattice", "source_kind"}
    for row in cases:
        if (not required <= set(row) <= required | optional
                or not isinstance(row["name"], str)
                or not isinstance(row["problem"], str)
                or not isinstance(row["file_sha256"], str)
                or not isinstance(row["problem_sha256"], str)
                or not isinstance(row["period"], list)
                or len(row["period"]) != 2
                or any(type(value) is not int or value < 1 for value in row["period"])
                or any(type(row[key]) is not int or row[key] < 1 for key in (
                    "line_classes", "target_variables"))
                or type(row["seed_cores"]) is not int or row["seed_cores"] < 0):
            raise ValueError("invalid lattice-cover case")
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seconds", type=int, default=300)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    run_root = args.run_root.resolve()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if (not 1 <= args.workers <= 8 or not 15 <= args.seconds <= 360
            or os.getuid() != 1000 or boot != AMAX77_BOOT_ID
            or not run_root.is_relative_to("/home/amax/xzq") or run_root.exists()
            or available_memory() < MEMORY_FLOOR
            or free_bytes(run_root.parent) < DISK_FLOOR):
        raise RuntimeError(
            "amax77 identity, bounded arguments, output or resource preflight failed"
        )
    manifest = json.loads((source / "source-manifest.json").read_text())
    if any(digest(source / name) != expected for name, expected in manifest.items()):
        raise ValueError("frozen source differs before launch")
    prepared = json.loads((source / "prepared/manifest.json").read_text())
    cases = validate_cases(prepared)
    run_root.mkdir()
    allowed = sorted(os.sched_getaffinity(0))
    if len(allowed) < args.workers:
        raise RuntimeError("not enough allowed CPUs")

    def launch(index, row):
        name = row["name"]
        output = run_root / name
        temporary = run_root / (name + "-supervisor-tmp")
        temporary.mkdir()
        environment = dict(os.environ)
        environment.update({
            "PYTHONPATH": ":".join(
                (str(source / "src"), str(source), str(source / "vendor"))
            ),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONOPTIMIZE": "0",
            "TMPDIR": str(temporary),
            "TMP": str(temporary),
            "TEMP": str(temporary),
        })
        cpu = allowed[index % args.workers]

        def limits():
            os.nice(19)
            os.sched_setaffinity(0, {cpu})
            resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

        command = [
            str(PYTHON), str(source / "tools/search_lattice_cover.py"),
            str(source / "prepared" / row["problem"]), str(output),
            "--problem-file-sha256", row["file_sha256"],
            "--native", str(source / "native/local_game_residual"),
            "--seconds", str(args.seconds), "--max-states", "5000000",
            "--minimize-states", "100000", "--max-rounds", "100000",
        ]
        started = monotonic()
        with (run_root / (name + ".stdout")).open("x") as stdout, (
                run_root / (name + ".stderr")).open("x") as stderr:
            process = subprocess.Popen(
                command, cwd=source, env=environment, stdout=stdout, stderr=stderr,
                preexec_fn=limits, start_new_session=True,
            )
            timed_out = False
            try:
                code = process.wait(timeout=max(CHILD_TIMEOUT, args.seconds + 360))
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
            if (output / "summary.json").is_file() else None,
        }
        with (run_root / (name + "-lifecycle.json")).open("x") as stream:
            stream.write(json.dumps(lifecycle, indent=2) + "\n")
        return lifecycle

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = [
            executor.submit(launch, index, row) for index, row in enumerate(cases)
        ]
        for future in as_completed(futures):
            row = future.result()
            results.append(row)
            print(json.dumps(row), flush=True)
    source_unchanged = all(
        digest(source / name) == expected for name, expected in manifest.items()
    )
    summary = {
        "schema": "connectplay-lattice-cover-batch-v1",
        "boot_id": boot,
        "uid": os.getuid(),
        "workers": args.workers,
        "seconds_per_case": args.seconds,
        "results": results,
        "all_exit_zero": all(row["exit_code"] == 0 for row in results),
        "all_children_reaped": all(row["direct_child_reaped"] for row in results),
        "no_hard_timeouts": not any(row["hard_timeout"] for row in results),
        "source_unchanged": source_unchanged,
        "memory_floor_bytes": MEMORY_FLOOR,
        "disk_floor_bytes": DISK_FLOOR,
        "address_limit_bytes": ADDRESS_LIMIT,
    }
    with (run_root / "batch-summary.json").open("x") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    if (not summary["all_exit_zero"] or not summary["all_children_reaped"]
            or not source_unchanged):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
