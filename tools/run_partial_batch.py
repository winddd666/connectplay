"""Bounded CPU batches for partial defense construction, followed by replay."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--source-head", required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--seconds", type=float, default=180)
    args = parser.parse_args()
    if args.output.exists() or args.workers < 1:
        parser.error("need a new output directory and positive worker count")
    args.output.mkdir(parents=True)
    cases = json.loads(args.cases.read_text())
    names = [c["name"] for c in cases]
    if len(set(names)) != len(names) or any(Path(n).name != n for n in names):
        parser.error("case names must be unique path components")
    started = monotonic()
    script = Path(__file__).with_name("search_partial_defense.py").resolve()

    def run(case):
        output = args.output.resolve() / case["name"]
        command = [sys.executable, str(script), "--output", str(output),
                   "--native", str(args.native.resolve()), "--source-head", args.source_head,
                   "--seconds", str(args.seconds), "--diagnose-seconds", "30",
                   "--max-rounds", "10000", "--k", str(case["k"]),
                   "--column-period", str(case["period"])]
        for field in ("profile", "signs", "phases"):
            command.extend(["--" + field, *map(str, case[field])])
        with (args.output / (case["name"] + ".log")).open("w") as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
            subprocess.run([sys.executable, str(script), "--verify", str(output / "result.json.gz"),
                            "--output", str(output / "verification.json")],
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        summary = json.loads((output / "summary.json").read_text())
        return {"case": case["name"], **summary}

    results, failures = [], []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run, case): case for case in cases}
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
                print(json.dumps(result), flush=True)
            except Exception as error:
                failure = {"case": futures[future]["name"], "error": str(error)}
                failures.append(failure)
                print(json.dumps(failure), flush=True)
    report = {"host": platform.node(), "python": sys.version, "cpu_count": os.cpu_count(),
              "workers": args.workers, "seconds_per_case": args.seconds,
              "elapsed_seconds": round(monotonic() - started, 3),
              "cases_sha256": hashlib.sha256(args.cases.read_bytes()).hexdigest(),
              "results": sorted(results, key=lambda r: r["case"]), "failures": failures}
    (args.output / "batch.json").write_text(json.dumps(report, indent=2) + "\n")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
