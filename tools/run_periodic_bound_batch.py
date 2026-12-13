"""Isolate every rational-bound attempt behind a real process wall-time limit."""

import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    root = Path(__file__).resolve().parents[1]
    if Path.cwd() != root:
        raise ValueError("batch must run in its own frozen root")
    matrix_path = root / "matrix.json"
    matrix_sha = digest(matrix_path)
    matrix = json.loads(matrix_path.read_text())
    manifest_path = root / "source-manifest.json"
    manifest_sha = digest(manifest_path)
    manifest = json.loads(manifest_path.read_text())

    def unchanged_sources():
        if digest(manifest_path) != manifest_sha or digest(matrix_path) != matrix_sha:
            raise ValueError("bound batch configuration changed")
        for name, record in manifest["files"].items():
            path = root / name
            if path.stat().st_size != record["bytes"] or digest(path) != record["sha256"]:
                raise ValueError("frozen bound input or implementation changed")

    unchanged_sources()
    workers = matrix["workers"]
    if not 1 <= workers <= min(4, len(os.sched_getaffinity(0))):
        raise ValueError("bound batch worker count exceeds guarded CPU allocation")
    output = root / "results"
    output.mkdir()
    started = monotonic()

    def run(number):
        if type(number) is not int or not 0 <= number < 48:
            raise ValueError("invalid geometry number")
        name = f"case-{number:03d}"
        command = [sys.executable, str(root / "tools/check_capacity89_periodic_bound.py"),
                   "--capacity", str(root / "inputs/capacity"),
                   "--output", str(output / name), "--geometries", str(number),
                   "--logic", matrix.get("logic", "QF_LRA"),
                   "--solver-ms", str(matrix["solver_ms"]),
                   "--wall-seconds", str(matrix["case_wall_seconds"])]
        for release in matrix["releases"]:
            command += ["--release", str(root / release)]
        for extra in matrix.get("ability_supersets", []):
            command += ["--ability-superset", str(root / extra)]
        began = monotonic()
        timed_out = False
        with (output / (name + ".stdout")).open("x") as stdout, (
                output / (name + ".stderr")).open("x") as stderr:
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr,
                                       stdin=subprocess.DEVNULL, cwd=root)
            try:
                process.wait(timeout=matrix["case_wall_seconds"])
            except subprocess.TimeoutExpired:
                # A direct, unreaped child cannot have its PID reused. This
                # process has only Z3 threads; the outer guard owns the whole
                # research session if any unexpected descendant appears.
                timed_out = True
                process.kill()
                process.wait()
        record = {"geometry_index": number, "process_exit_code": process.returncode,
                  "process_wall_seconds": monotonic() - began,
                  "process_timeout": timed_out, "status": "unknown_process_time_limit"
                  if timed_out else "worker_failure", "certificate_file": None}
        case_path = output / name / f"geometry-{number:03d}.json"
        summary = output / name / "summary.json"
        if not timed_out and process.returncode == 0 and case_path.exists() and summary.exists():
            case = json.loads(case_path.read_text())
            record.update(status=case["result"]["status"],
                          certificate_file=str(case_path.relative_to(root)),
                          certificate_file_sha256=digest(case_path),
                          case_summary_sha256=digest(summary),
                          solver_seconds=case["result"]["solve_seconds"],
                          constraint_seconds=case["result"]["constraint_seconds"])
        write(output / (name + "-lifecycle.json"), record)
        return record

    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(run, number): number for number in matrix["geometries"]}
        for future in as_completed(pending):
            row = future.result()
            results.append(row)
            print(json.dumps(row), flush=True)
            write(output / f"progress-{len(results):03d}.json", {
                "completed": len(results), "results": results, "seconds": monotonic() - started})
    unchanged_sources()
    write(output / "batch.json", {"matrix_sha256": matrix_sha,
          "source_manifest_sha256": manifest_sha, "completed": len(results),
          "planned": len(matrix["geometries"]), "results": results,
          "seconds": monotonic() - started,
          "unknown_does_not_imply_exclusion_or_a_better_defense": True})


if __name__ == "__main__":
    main()
