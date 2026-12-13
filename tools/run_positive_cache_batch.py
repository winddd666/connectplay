"""Prepare one proof-backed cache, check both source continuations, run four cases."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

from tools.prepare_positive_cache import digest, write_new


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.workers <= min(4, len(os.sched_getaffinity(0))):
        raise ValueError("cache batch workers exceed its guarded CPU allocation")
    matrix_bytes = args.matrix.read_bytes()
    matrix = json.loads(matrix_bytes)
    matrix_sha = hashlib.sha256(matrix_bytes).hexdigest()
    if len(matrix["cases"]) != 4:
        raise ValueError("initial cache matrix must have four explicit cases")
    project = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True, exist_ok=False)
    started = monotonic()
    native_info = matrix["native"]
    native = (args.matrix.parent / native_info["path"]).resolve(strict=True)
    native_source = project / "tools/local_game_positive_cache.cpp"
    if (not native.is_relative_to(project) or not os.access(native, os.X_OK) or
            digest(native) != native_info["sha256"] or
            digest(native_source) != native_info["source_sha256"]):
        raise ValueError("frozen static native/source binding failed before launch")
    setup_dir = args.output / "cache-setup"
    manifest = args.matrix.parent / matrix["source_manifest"]
    with (args.output / "setup.stdout").open("x") as stdout, (
            args.output / "setup.stderr").open("x") as stderr:
        subprocess.run([sys.executable, "-m", "tools.prepare_positive_cache", str(manifest),
                        str(setup_dir), "--memory-gib", "32", "--max-rows", "1999999"],
                       check=True, stdout=stdout, stderr=stderr)
    setup_path = setup_dir / "result.json"
    setup = json.loads(setup_path.read_text())
    if setup["verified"] is not True:
        raise ValueError("source replay/cache setup failed")
    cache = setup_dir / "positive-cache.txt"
    setup_sha = digest(setup_path)
    write_new(args.output / "launch.json", {"matrix": matrix,
              "matrix_sha256": matrix_sha, "native_sha256": digest(native),
              "cache_setup_sha256": setup_sha, "workers": args.workers,
              "session_guard_owns_total_wall_time_and_descendant_lifecycle": True})

    def run(case):
        name = case["name"]
        if Path(name).name != name or name in (".", ".."):
            raise ValueError("invalid cache case name")
        case_path = args.output / (name + "-input.json")
        write_new(case_path, case)
        output = args.output / name
        command = [sys.executable, "-m", "tools.run_positive_cache_case", str(case_path),
                   str(output), "--native", str(native)]
        if case["cache_enabled"]:
            command += ["--cache", str(cache), "--cache-sha256", setup["native_cache_sha256"],
                        "--cache-result", str(setup_path), "--cache-result-sha256", setup_sha]
        with (args.output / (name + ".stdout")).open("x") as stdout, (
                args.output / (name + ".stderr")).open("x") as stderr:
            # Each wrapper owns its native timeout; this entire process tree is
            # registered with the outer guard, including any longer proof replay.
            process = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
        path = output / "result.json"
        if not path.exists():
            return {"name": name, "status": "worker_failed_before_result",
                    "exit_code": process.returncode, "proof_checked": False}
        result = json.loads(path.read_text())
        return {"name": name, "exit_code": process.returncode,
                "result_sha256": digest(path), **{k: v for k, v in result.items()
                    if k not in ("case", "sources", "cache_source_replays")}}

    controls = []
    for source in setup["source_replays"]:
        case = {"name": f"source-control-{source['source_index']:02d}",
                "size": source["size"], "targets": source["targets"],
                "cache_enabled": True, "max_states": 1_000_000, "seconds": 90}
        control = run(case)
        controls.append(control)
        write_new(args.output / (case["name"] + "-checked.json"), control)
        if not (control["exit_code"] == 0 and control["proof_checked"] and
                control["status"] == "safe" and
                control["native_statistics"]["positive_cache_hits"] > 0):
            raise ValueError("native source continuation/full-proof control failed")
    negative = run(matrix["negative_control"])
    controls.append(negative)
    write_new(args.output / "negative-control-checked.json", negative)
    if not (negative["exit_code"] == 0 and negative["proof_checked"] and
            negative["status"] == "unsafe"):
        raise ValueError("native negative/full-proof control failed")
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run, row): row["name"] for row in matrix["cases"]}
        for future in as_completed(futures):
            try:
                row = future.result()
            except Exception as error:
                row = {"name": futures[future], "status": "launcher_error",
                       "error": repr(error), "proof_checked": False, "exit_code": 1}
            results.append(row)
            write_new(args.output / f"progress-{len(results):02d}.json", {
                "completed": len(results), "planned": 4, "results": results,
                "seconds": monotonic() - started})
            print(json.dumps(row), flush=True)
    if (digest(args.matrix) != matrix_sha or digest(setup_path) != setup_sha or
            digest(native) != native_info["sha256"] or
            digest(native_source) != native_info["source_sha256"]):
        raise ValueError("batch input/cache setup report changed during execution")
    report = {"planned": 4, "controls": controls, "results": results,
              "seconds": monotonic() - started,
              "unknown_is_not_exclusion": True, "cache_hits_do_not_certify_results": True}
    write_new(args.output / "batch.json", report)
    return 0 if all(row["exit_code"] == 0 for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
