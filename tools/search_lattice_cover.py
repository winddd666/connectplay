"""Run and independently persist one exact lattice-cover CEGIS search."""

import argparse
import functools
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic

from connectplay.block_residual import ResidualLocalGame
from connectplay.block_search import synthesize
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import (
    COVER_RESULT_SCHEMA,
    verify_lattice_cover_problem,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--problem-file-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    args = parser.parse_args()
    if args.output.exists() or args.seconds <= 0:
        parser.error("new output and positive search time required")
    problem, problem_file_sha = read_record(args.problem, args.problem_file_sha256)
    tiling = verify_lattice_cover_problem(problem)
    native = args.native.resolve(strict=True)
    args.output.mkdir(parents=True)
    (args.output / "tmp").mkdir()
    for name in ("TMPDIR", "TMP", "TEMP"):
        os.environ[name] = str((args.output / "tmp").resolve())
    configuration = {"problem_file_sha256": problem_file_sha,
                     "problem_sha256": problem["problem_sha256"],
                     "native_sha256": hashlib.sha256(native.read_bytes()).hexdigest(),
                     "arguments": {key: str(value) if isinstance(value, Path) else value
                                   for key, value in vars(args).items()}}
    write_record(args.output / "configuration.json", configuration)
    window = problem.get("window")
    seed = {"tiling": problem["tiling"], "k": problem["k"],
            "cores": problem["seed_cores"], "window": window}
    started = monotonic()
    search = synthesize(
        tiling, k=problem["k"], max_states=args.max_states,
        max_rounds=args.max_rounds, timeout_ms=int(1000 * args.seconds),
        game_factory=functools.partial(ResidualLocalGame, binary=native, process_timeout=40),
        max_seconds=args.seconds, seed_result=seed, minimize_states=args.minimize_states,
        window=None if window is None else tuple(window),
    )
    result = {"schema": COVER_RESULT_SCHEMA, "problem": problem,
              "problem_sha256": problem["problem_sha256"], "search": search}
    result_sha = write_record(args.output / "result.json.gz", result)
    command = [sys.executable, "-m", "tools.verify_lattice_cover",
               str(args.output / "result.json.gz"), str(args.output / "verification.json"),
               "--result-sha256", result_sha,
               "--problem-sha256", problem["problem_sha256"]]
    with (args.output / "verification.log").open("x") as log:
        completed = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                   timeout=180, check=False)
    if completed.returncode:
        raise RuntimeError(f"independent verifier exited {completed.returncode}")
    verification, verification_sha = read_record(args.output / "verification.json")
    summary = {"status": search["status"], "problem_sha256": problem["problem_sha256"],
               "line_classes": search["line_classes"],
               "target_variables": search["target_variables"],
               "rounds": search["rounds"], "local_calls": search["local_calls"],
               "local_states": search["local_states"], "cores": len(search["cores"]),
               "seed_cores": search["seed_cores"],
               "certificates": len(search.get("certificates", [])),
               "result_sha256": result_sha, "verification_sha256": verification_sha,
               "independently_verified": verification["verified"],
               "seconds": round(monotonic() - started, 3)}
    write_record(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
