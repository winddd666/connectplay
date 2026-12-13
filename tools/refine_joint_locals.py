"""Refine deduplicated joint local questions without repeating geometry occurrences."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_native import NativeLocalGame
from connectplay.joint_defense import run_trial


def run(index, question, binary, output, states, seconds, process_timeout=120):
    started = monotonic()
    factory = partial(NativeLocalGame, binary=binary, process_timeout=process_timeout)
    answer = run_trial(24, question["targets"], game_factory=factory,
                       max_states=states, seconds=seconds)
    result = {"index": index, "requested": question["targets"],
              "occurrences": question["occurrences"], **answer,
              "seconds": round(monotonic() - started, 3)}
    raw = gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
    (output / f"question-{index:02d}.json.gz").write_bytes(raw)
    return {"index": index, "status": result["status"], "seconds": result["seconds"],
            "occurrences": len(question["occurrences"]), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--max-states", type=int, default=30_000_000)
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--process-timeout", type=float, default=120)
    args = parser.parse_args()
    questions = json.loads(args.frontier.read_text())["questions"]
    if args.output.exists() or not 1 <= args.workers <= len(questions):
        parser.error("need a new output and positive workers within question count")
    if args.max_states < 0 or args.seconds <= 0 or args.process_timeout <= 0:
        parser.error("need nonnegative states and positive time budgets")
    args.output.mkdir(parents=True)
    started = monotonic()
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, index, question, args.native.resolve(), args.output.resolve(),
                               args.max_states, args.seconds, args.process_timeout)
                   for index, question in enumerate(questions)]
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(json.dumps(result), flush=True)
    report = {"results": sorted(results, key=lambda r: r["index"]),
              "counts": dict(Counter(r["status"] for r in results)),
              "max_states": args.max_states, "seconds_per_question": args.seconds,
              "process_timeout": args.process_timeout,
              "workers": args.workers, "elapsed_seconds": round(monotonic() - started, 3),
              "frontier_sha256": hashlib.sha256(args.frontier.read_bytes()).hexdigest(),
              "native_sha256": hashlib.sha256(args.native.read_bytes()).hexdigest()}
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
