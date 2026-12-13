"""Run independent grouped-defense cases in CPU subprocesses and replay every result."""

import argparse
import hashlib
import json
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
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--seconds", type=float, default=180)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text())
    if args.output.exists() or not 1 <= args.workers <= len(cases):
        parser.error("need new output and workers within case count")
    args.output.mkdir(parents=True)
    started = monotonic()
    script = Path(__file__).with_name("search_joint_defense.py").resolve()

    def run(index):
        output = args.output.resolve() / f"case-{index:02d}"
        with (args.output / f"case-{index:02d}.log").open("w") as log:
            subprocess.run([sys.executable, str(script), "--cases", str(args.cases.resolve()),
                            "--index", str(index), "--output", str(output), "--native",
                            str(args.native.resolve()), "--seconds", str(args.seconds)],
                           check=True, stdout=log, stderr=subprocess.STDOUT)
            subprocess.run([sys.executable, str(script), "--verify", str(output / "result.json.gz"),
                            "--output", str(output / "verification.json")],
                           check=True, stdout=log, stderr=subprocess.STDOUT)
        return {"index": index, **json.loads((output / "summary.json").read_text())}

    results, failures = [], []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run, index): index for index in range(len(cases))}
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
                print(json.dumps(result), flush=True)
            except Exception as error:
                failures.append({"index": futures[future], "error": str(error)})
                print(json.dumps(failures[-1]), flush=True)
    report = {"workers": args.workers, "elapsed_seconds": round(monotonic() - started, 3),
              "cases_sha256": hashlib.sha256(args.cases.read_bytes()).hexdigest(),
              "results": sorted(results, key=lambda r: r["index"]), "failures": failures}
    (args.output / "batch.json").write_text(json.dumps(report, indent=2) + "\n")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
