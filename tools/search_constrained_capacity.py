"""Persist one simultaneous constrained-capacity search and its separate replay."""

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
from connectplay.constrained_capacity import search_constrained_capacity, verify_constrained_result
from connectplay.immutable_records import read_record, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--problem-file-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--verification-seconds", type=float, default=120)
    parser.add_argument("--local-seconds", type=float, default=30)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--resume-result", type=Path)
    parser.add_argument("--resume-result-sha256")
    parser.add_argument("--attack-source-result", type=Path)
    parser.add_argument("--attack-source-result-sha256")
    args = parser.parse_args()
    if args.output.exists() or min(args.seconds, args.verification_seconds,
                                   args.local_seconds) <= 0:
        parser.error("new output and positive time limits required")
    if (args.resume_result is None) != (args.resume_result_sha256 is None):
        parser.error("resume result and its file hash must be supplied together")
    if (args.attack_source_result is None) != (args.attack_source_result_sha256 is None):
        parser.error("attack source and its file hash must be supplied together")
    problem, problem_file_sha = read_record(args.problem, args.problem_file_sha256)
    resume = None
    resume_file_sha = None
    if args.resume_result is not None:
        resume, resume_file_sha = read_record(
            args.resume_result, args.resume_result_sha256
        )
        verify_constrained_result(resume, solver_seconds=args.verification_seconds)
        if resume["problem"] != problem:
            parser.error("resume result belongs to another constrained problem")
    attack_source = None
    attack_source_file_sha = None
    if args.attack_source_result is not None:
        attack_source, attack_source_file_sha = read_record(
            args.attack_source_result, args.attack_source_result_sha256
        )
        verify_constrained_result(attack_source, solver_seconds=args.verification_seconds)
        identity = ("size", "cells", "k", "lines")
        if any(attack_source["problem"][key] != problem[key] for key in identity):
            parser.error("attack source belongs to another physical geometry")
    native = args.native.resolve(strict=True)
    args.output.mkdir(parents=True)
    (args.output / "tmp").mkdir()
    for name in ("TMPDIR", "TMP", "TEMP"):
        os.environ[name] = str((args.output / "tmp").resolve())
    configuration = {
        "problem_file_sha256": problem_file_sha,
        "problem_sha256": problem["problem_sha256"],
        "native_sha256": hashlib.sha256(native.read_bytes()).hexdigest(),
        "resume_result_sha256": resume_file_sha,
        "attack_source_result_sha256": attack_source_file_sha,
        "arguments": {key: str(value) if isinstance(value, Path) else value
                      for key, value in vars(args).items()},
    }
    write_record(args.output / "configuration.json", configuration)
    started = monotonic()
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        def event(row):
            events.write(json.dumps(row, separators=(",", ":")) + "\n")

        result = search_constrained_capacity(
            problem,
            game_factory=functools.partial(
                ResidualLocalGame, binary=native, process_timeout=args.local_seconds + 10
            ),
            initial=None if resume is None else resume["best_certificate"],
            reuse_attacks=[
                *(() if resume is None else resume["attack_pool"]),
                *(() if attack_source is None else attack_source["attack_pool"]),
            ],
            max_states=args.max_states,
            minimize_states=args.minimize_states,
            max_rounds=args.max_rounds,
            max_seconds=args.seconds,
            local_seconds=args.local_seconds,
            seed=args.seed,
            on_event=event,
        )
    result_sha = write_record(args.output / "result.json.gz", result)
    command = [
        sys.executable, "-m", "tools.verify_constrained_capacity",
        str(args.output / "result.json.gz"), str(args.output / "verification.json"),
        "--result-sha256", result_sha, "--problem-sha256", problem["problem_sha256"],
        "--solver-seconds", str(args.verification_seconds),
    ]
    with (args.output / "verification.log").open("x") as log:
        completed = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                   timeout=args.verification_seconds + 30, check=False)
    if completed.returncode:
        raise RuntimeError(f"independent verifier exited {completed.returncode}")
    verification, verification_sha = read_record(args.output / "verification.json")
    if not verification["verified"] or verification["result_sha256"] != result_sha:
        raise ValueError("independent verifier returned another result")
    summary = {
        "status": result["status"],
        "problem_sha256": result["problem_sha256"],
        "constraints": problem["constraints"],
        "rounds": result["rounds"],
        "local_calls": result["local_calls"],
        "local_states": result["local_states"],
        "attack_records": len(result["attack_pool"]),
        "reused_attack_records": result["reused_attack_records"],
        "unresolved_records": len(result["unresolved"]),
        "best_report": result["best_report"],
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "independently_verified": True,
        "seconds": round(monotonic() - started, 3),
    }
    write_record(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
