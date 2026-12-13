"""Run independently verified large-area searches with durable batch accounting."""

import argparse
import hashlib
import json
import resource
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--seconds", type=float, default=600)
    parser.add_argument("--local-seconds", type=float, default=45)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--memory-gib", type=int, default=12)
    parser.add_argument("--minimum-free-gib", type=int, default=8)
    parser.add_argument("--indices", nargs="+", type=int)
    args = parser.parse_args()
    raw = args.frontier.read_bytes()
    frontier = json.loads(raw)
    cases = frontier["cases"]
    indices = list(range(len(cases))) if args.indices is None else args.indices
    if (args.output.exists() or not indices or len(set(indices)) != len(indices)
            or any(i not in range(len(cases)) for i in indices) or args.workers < 1):
        parser.error("need a new directory, valid unique case indices and positive workers")
    if args.memory_gib < 1 or args.minimum_free_gib < 0:
        parser.error("invalid resource budgets")
    args.output.mkdir(parents=True)
    # Every exec child inherits this per-process virtual-address limit. Applying
    # it before threads avoids an unsafe preexec_fn in a multithreaded parent.
    memory = args.memory_gib * 1024 ** 3
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    matrix = {"schema": "connectplay-large-area-campaign-v1", "indices": indices,
              "frontier_sha256": hashlib.sha256(raw).hexdigest(),
              "native_sha256": hashlib.sha256(args.native.read_bytes()).hexdigest(),
              "workers": min(args.workers, len(indices)), "seconds": args.seconds,
              "local_seconds": args.local_seconds, "max_states": args.max_states,
              "memory_gib_per_process": args.memory_gib,
              "minimum_free_gib_before_new_job": args.minimum_free_gib,
              "candidate_mode": "improve", "initialization": "pairing",
              "skip_unresolved": True}
    (args.output / "matrix.json").write_text(json.dumps(matrix, indent=2) + "\n")
    started = monotonic()

    def run(index):
        if shutil.disk_usage(args.output).free < args.minimum_free_gib * 1024 ** 3:
            raise RuntimeError("disk free-space floor reached before starting job")
        if hashlib.sha256(args.frontier.read_bytes()).hexdigest() != matrix["frontier_sha256"]:
            raise ValueError("frontier changed after matrix freeze")
        output = args.output.resolve() / f"case-{index:03d}"
        command = [sys.executable, str(Path(__file__).with_name("search_large_area_coverage.py")),
                   str(args.frontier.resolve()), str(output), "--case-index", str(index),
                   "--native", str(args.native.resolve()), "--seconds", str(args.seconds),
                   "--local-seconds", str(args.local_seconds), "--max-states", str(args.max_states),
                   "--skip-unresolved", "--candidate-mode", "improve",
                   "--initialization", "pairing"]
        with (args.output / f"case-{index:03d}.log").open("w") as log:
            subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
        summary = json.loads((output / "summary.json").read_text())
        verified = json.loads((output / "verification.json").read_text())
        digest = hashlib.sha256((output / "result.json.gz").read_bytes()).hexdigest()
        if (not verified["verified"] or verified["result_sha256"] != digest
                or summary["sha256"] != digest
                or summary["parent_sha256"] != matrix["frontier_sha256"]
                or summary["native_sha256"] != matrix["native_sha256"]):
            raise ValueError("completed result identity mismatch")
        return {"index": index, "area": cases[index]["area"], **summary}

    results, failures = [], []
    with ThreadPoolExecutor(max_workers=matrix["workers"]) as pool:
        futures = {pool.submit(run, index): index for index in indices}
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
                print(json.dumps(result), flush=True)
            except Exception as error:
                failure = {"index": futures[future], "error": str(error)}
                failures.append(failure)
                print(json.dumps(failure), flush=True)
            report = {"planned": len(indices), "completed": len(results),
                      "results": sorted(results, key=lambda row: row["index"]),
                      "failures": failures, "elapsed_seconds": round(monotonic() - started, 3),
                      "frontier_sha256": matrix["frontier_sha256"]}
            temporary = args.output / "batch.json.tmp"
            temporary.write_text(json.dumps(report, indent=2) + "\n")
            temporary.replace(args.output / "batch.json")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
