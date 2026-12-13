"""Run the three frozen twelve-cell frontier questions with strict host limits."""

import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

AMAX77_BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path("/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12")
CASES = ("total-49", "axis-37", "total-48-axis-24")
MEMORY_FLOOR = 256 * 1024**3
DISK_FLOOR = 50 * 1024**3
ADDRESS_LIMIT = 8 * 1024**3
CHILD_TIMEOUT = 360


def available_memory():
    fields = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        fields[key] = int(value.split()[0]) * 1024
    return fields["MemAvailable"]


def free_bytes(path):
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_twelve_cell_frontier_batch.py NEW_RUN_ROOT")
    source = Path(__file__).resolve().parents[1]
    run_root = Path(sys.argv[1]).resolve()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if (os.getuid() != 1000 or boot != AMAX77_BOOT_ID
            or not run_root.is_relative_to("/home/amax/xzq") or run_root.exists()
            or available_memory() < MEMORY_FLOOR or free_bytes(run_root.parent) < DISK_FLOOR):
        raise RuntimeError("amax77 identity, new xzq output, memory or disk preflight failed")
    manifest_path = source / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if any(digest(source / name) != expected for name, expected in manifest.items()):
        raise ValueError("frozen source differs before launch")
    prepared = json.loads((source / "prepared/manifest.json").read_text())
    rows = {row["name"]: row for row in prepared["cases"]}
    if set(rows) != set(CASES):
        raise ValueError("prepared case set differs")
    run_root.mkdir()
    allowed = sorted(os.sched_getaffinity(0))
    if len(allowed) < len(CASES):
        raise RuntimeError("not enough allowed CPUs")

    def launch(case, cpu):
        row = rows[case]
        output = run_root / case
        temporary = run_root / (case + "-supervisor-tmp")
        temporary.mkdir()
        environment = dict(os.environ)
        environment.update({
            "PYTHONPATH": ":".join((str(source / "src"), str(source), str(source / "vendor"))),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONOPTIMIZE": "0",
            "TMPDIR": str(temporary),
            "TMP": str(temporary),
            "TEMP": str(temporary),
        })

        def limits():
            os.nice(19)
            os.sched_setaffinity(0, {cpu})
            resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

        command = [
            str(PYTHON), str(source / "tools/search_constrained_capacity.py"),
            str(source / "prepared" / row["problem"]), str(output),
            "--problem-file-sha256", row["file_sha256"],
            "--native", str(source / "native/local_game_residual"),
            "--seconds", "240", "--verification-seconds", "60",
            "--local-seconds", "20", "--max-states", "5000000",
            "--minimize-states", "100000", "--max-rounds", "100000",
            "--seed", str(1200 + CASES.index(case)),
        ]
        started = monotonic()
        with (run_root / (case + ".stdout")).open("x") as stdout, (
                run_root / (case + ".stderr")).open("x") as stderr:
            process = subprocess.Popen(
                command, cwd=source, env=environment, stdout=stdout, stderr=stderr,
                preexec_fn=limits, start_new_session=True,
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
            "case": case, "cpu": cpu, "pid": process.pid, "exit_code": code,
            "hard_timeout": timed_out, "direct_child_reaped": True,
            "seconds": round(monotonic() - started, 3),
            "summary_sha256": digest(output / "summary.json") if (
                output / "summary.json").is_file() else None,
        }
        with (run_root / (case + "-lifecycle.json")).open("x") as stream:
            stream.write(json.dumps(lifecycle, indent=2) + "\n")
        return lifecycle

    results = []
    with ThreadPoolExecutor(max_workers=len(CASES)) as executor:
        futures = [executor.submit(launch, case, cpu)
                   for case, cpu in zip(CASES, allowed[:len(CASES)], strict=True)]
        for future in as_completed(futures):
            row = future.result()
            results.append(row)
            print(json.dumps(row), flush=True)
    source_unchanged = all(digest(source / name) == expected
                           for name, expected in manifest.items())
    summary = {"schema": "connectplay-twelve-cell-frontier-batch-v1",
               "boot_id": boot, "uid": os.getuid(), "results": results,
               "all_exit_zero": all(row["exit_code"] == 0 for row in results),
               "all_children_reaped": all(row["direct_child_reaped"] for row in results),
               "source_unchanged": source_unchanged,
               "memory_floor_bytes": MEMORY_FLOOR, "disk_floor_bytes": DISK_FLOOR,
               "address_limit_bytes": ADDRESS_LIMIT}
    with (run_root / "batch-summary.json").open("x") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    if not summary["all_exit_zero"] or not source_unchanged:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
