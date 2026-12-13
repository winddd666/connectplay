"""Search an explicitly scaled rational physical-capacity question and independently replay."""

import argparse
import functools
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import verify_defense
from connectplay.block_residual import ResidualLocalGame
from connectplay.block_search import LocalGame
from connectplay.local_capacity import digest
from connectplay.rational_weighted_capacity import (
    rational_weighted_report as weighted_report,
)
from connectplay.rational_weighted_capacity import (
    search_rational_weighted_capacity as search_weighted_capacity,
)
from tools.prepare_anchored_coverage import read_bound, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--problem-file-sha256", required=True)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--python-oracle", action="store_true")
    parser.add_argument("--initial", type=Path)
    parser.add_argument("--attack-source", type=Path, action="append", default=[])
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--seconds", type=float, default=1200)
    parser.add_argument("--verification-seconds", type=float, default=600)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--local-seconds", type=float, default=45)
    parser.add_argument("--process-timeout", type=float, default=120)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--skip-unresolved", action="store_true")
    parser.add_argument("--initial-phase", action="store_true")
    parser.add_argument("--checkpoint-seconds", type=float, default=0)
    parser.add_argument("--minimum-free-gib", type=float, default=8)
    args = parser.parse_args()
    if (args.output.exists() or (args.native is None) == (not args.python_oracle)
            or args.verification_seconds <= 0 or args.minimum_free_gib < 0
            or args.checkpoint_seconds < 0):
        parser.error("new output, exactly one oracle, and positive verification budget required")
    problem, problem_sha = read_bound(args.problem, args.problem_file_sha256)
    args.output.mkdir(parents=True)
    for name in ("checkpoints", "attacks", "tmp"):
        (args.output / name).mkdir()
    for name in ("TMPDIR", "TMP", "TEMP"):
        os.environ[name] = str((args.output / "tmp").resolve())
    started = monotonic()
    initial, source_refs = None, []
    if args.initial is not None:
        pool, sha = read_bound(args.initial)
        if pool["size"] != problem["size"]:
            raise ValueError("initial policy size differs")
        for cert in pool["certificates"]:
            verify_defense(problem["size"], cert)
            if initial is None or weighted_report(problem, cert["targets"])["weighted_total"] > (
                    weighted_report(problem, initial["targets"])["weighted_total"]):
                initial = cert
        source_refs.append({"role": "initial", "path": str(args.initial), "sha256": sha})
    attacks = []
    for path in args.attack_source:
        pool, sha = read_bound(path)
        if pool["size"] != problem["size"]:
            raise ValueError("attack pool size differs")
        items = pool.get("witnesses", pool.get("attacks", pool.get("attack_pool", [])))
        for item in items:
            witness = item.get("witness", item)
            attacks.append({key: witness[key] for key in ("targets", "attack", "checked_states")})
        source_refs.append({"role": "attacks", "path": str(path), "sha256": sha})
    resume = None
    if args.resume is not None:
        resume, sha = read_bound(args.resume)
        source_refs.append({"role": "resume", "path": str(args.resume), "sha256": sha})
    native = None if args.native is None else args.native.resolve(strict=True)
    factory = LocalGame if args.python_oracle else functools.partial(
        ResidualLocalGame, binary=native, process_timeout=args.process_timeout)
    write_record(args.output / "configuration.json", {
        "problem_file_sha256": problem_sha, "problem_sha256": problem["problem_sha256"],
        "source_inputs": source_refs, "arguments": {
            key: [str(path) for path in value] if key == "attack_source"
            else str(value) if isinstance(value, Path) else value
            for key, value in vars(args).items()},
        "native_sha256": None if native is None else hashlib.sha256(
            native.read_bytes()).hexdigest(),
        "initial_capacity": None if initial is None else weighted_report(
            problem, initial["targets"]),
        "initial_counts_as_threshold_success": initial is not None
            and weighted_report(problem, initial["targets"])["weighted_total"]
            >= problem["threshold"]})
    counter = 0
    last_checkpoint, last_unresolved = None, None
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        def event(item):
            item = dict(item)
            if "witness" in item:
                witness = item.pop("witness")
                path = args.output / "attacks" / (digest(witness) + ".json.gz")
                if not path.exists():
                    sha = write_record(path, witness)
                else:
                    _, sha = read_bound(path)
                item["proof_file"] = str(path.relative_to(args.output))
                item["proof_file_sha256"] = sha
            events.write(json.dumps(item, separators=(",", ":")) + "\n")

        def checkpoint(result):
            nonlocal counter, last_checkpoint, last_unresolved
            current = monotonic()
            if (last_checkpoint is not None and result["status"] == "round_limit"
                    and len(result["unresolved"]) == last_unresolved
                    and current - last_checkpoint < args.checkpoint_seconds):
                return
            if shutil.disk_usage(args.output).free < args.minimum_free_gib * 2**30:
                raise RuntimeError("disk reserve reached; previous complete proofs remain saved")
            name = f"checkpoints/checkpoint-{counter:06d}.json.gz"
            counter += 1
            sha = write_record(args.output / name, result)
            last_checkpoint, last_unresolved = current, len(result["unresolved"])
            event({"event": "checkpoint", "path": name, "sha256": sha,
                   "status": result["status"], "round": result["rounds"]})

        result = search_weighted_capacity(
            problem, game_factory=factory, initial=initial, reuse_attacks=attacks,
            max_states=args.max_states, max_rounds=args.max_rounds, max_seconds=args.seconds,
            local_seconds=args.local_seconds, minimize_states=args.minimize_states,
            seed=args.seed, skip_unresolved=args.skip_unresolved, resume=resume,
            initial_phase=args.initial_phase,
            on_event=event, on_checkpoint=checkpoint)
    result_sha = write_record(args.output / "result.json.gz", result)
    command = [sys.executable, "-m", "tools.verify_rational_weighted_capacity",
               str(args.output / "result.json.gz"), str(args.output / "verification.json"),
               "--result-sha256", result_sha, "--problem-sha256", problem["problem_sha256"]]
    verification_error = None
    try:
        with (args.output / "verification.log").open("x") as log:
            completed = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                       timeout=args.verification_seconds, check=False)
        if completed.returncode:
            verification_error = f"independent verifier exited {completed.returncode}"
    except subprocess.TimeoutExpired:
        verification_error = "independent verification time limit; full result remains saved"
    summary = {key: result[key] for key in (
        "status", "problem_sha256", "best_capacity", "threshold_reached",
        "weighted_capacity_upper_bound", "weight_scale", "rational_weighted_capacity_upper_bound",
        "rounds", "local_calls", "local_states", "minimize_calls", "minimize_limits",
        "heuristic_skips", "setup_seconds", "search_seconds", "oracle_solve_seconds",
        "certificate_generation_seconds", "generated_replay_seconds")}
    summary.update(result_sha256=result_sha, unique_attacks=len(result["attack_pool"]),
                   unresolved_records=len(result["unresolved"]),
                   total_seconds=round(monotonic() - started, 3),
                   independently_verified=verification_error is None)
    if verification_error is not None:
        summary.update(status="verification_pending", verification_error=verification_error)
    else:
        report, report_sha = read_bound(args.output / "verification.json")
        if not report["verified"] or report["result_sha256"] != result_sha:
            raise ValueError("independent replay returned a different source result")
        summary.update(verification_sha256=report_sha, verification_seconds=report["seconds"])
    write_record(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)
    if verification_error is not None:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
