"""Run one frozen m+n-even 24-cell paired-tile LocalGame problem."""

from __future__ import annotations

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
from connectplay.block_search import replay_search_certificate, synthesize
from connectplay.immutable_records import read_record, write_record
from tools.screen_paired_tile_diagonal_coset import diagonal_paired_tiling


def value_digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def verify_problem(problem):
    if (
        problem.get("schema")
        != "connectplay-paired-tile-diagonal-cover-problem-v1"
        or problem.get("problem_sha256")
        != value_digest(
            {key: value for key, value in problem.items() if key != "problem_sha256"}
        )
        or problem.get("k") != 7
        or problem.get("raw_rooted_line_orbits") != 96
        or problem.get("pair_subgroup") != "m+n-even"
        or problem.get("pair_subgroup_mod2_kernel") != [1, 1]
        or problem.get("pair_shift_tile_coordinates") != [1, 0]
        or problem.get("screen_row", {}).get("skeleton", {}).get("status")
        != "pair_skeleton_sat"
        or problem.get("run_budget")
        != {
            "seconds": 120,
            "max_states": 5_000_000,
            "minimize_states": 100_000,
            "max_rounds": 100_000,
        }
    ):
        raise ValueError("invalid diagonal paired-tile problem identity")
    row = problem["screen_row"]
    tiling, shift = diagonal_paired_tiling(
        problem["source_cells"], problem["source_lattice"]
    )
    lines = tiling.intersection_classes(7)
    pool = {item for line in lines for item in line}
    if (
        problem["shape_class"] != row["shape_class"]
        or problem["source_cells"] != row["source_cells"]
        or problem["source_lattice"] != row["source_lattice"]
        or problem["pair_shift_physical"] != list(shift)
        or problem["pair_shift_physical"] != row["pair_shift_physical"]
        or problem["paired_cells"] != [list(point) for point in tiling.cells]
        or problem["paired_cells"] != row["paired_cells"]
        or problem["paired_lattice"] != list(tiling.lattice)
        or problem["paired_lattice"] != row["paired_lattice"]
        or problem["unique_line_classes"] != len(set(lines))
        or problem["target_variables"] != len(pool)
        or problem["target_variables"] != row["skeleton"]["target_variables"]
        or len(lines) != 96
        or any(not line for line in lines)
    ):
        raise ValueError("diagonal paired-tile problem geometry differs")
    source = problem["seed_source"]
    if source is None:
        if problem["seed_cores"]:
            raise ValueError("unprobed diagonal problem has seed cores")
    elif (
        source.get("status") != "unknown_template_time"
        or source.get("cores") != len(problem["seed_cores"])
        or source.get("cores", 0) < 1
    ):
        raise ValueError("diagonal seed metadata differs")
    for core in problem["seed_cores"]:
        if core.get("kind") != 0 or core.get("kinds", [0]) != [0]:
            raise ValueError("diagonal seed core has another kind")
        checked = replay_search_certificate(
            24, core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("diagonal seed core replay differs")
    return tiling


def build_seed_result(problem, tiling):
    """Build a seed only when prior cores exist, using this tiling's schema."""
    if not problem["seed_cores"]:
        return None
    return {
        "tiling": {
            "cells": [list(point) for point in tiling.cells],
            "lattice": list(tiling.lattice),
        },
        "k": 7,
        "cores": problem["seed_cores"],
        "window": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--problem-file-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=120)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--process-timeout", type=float, default=120)
    args = parser.parse_args()
    if (
        args.output.exists()
        or args.seconds <= 0
        or args.max_states < 1
        or not 0 <= args.minimize_states <= args.max_states
        or args.max_rounds < 1
        or args.process_timeout <= 0
    ):
        parser.error("new output and positive bounded search arguments are required")
    problem, problem_file_sha = read_record(
        args.problem, args.problem_file_sha256
    )
    tiling = verify_problem(problem)
    budget = problem["run_budget"]
    if (
        args.seconds != budget["seconds"]
        or args.max_states != budget["max_states"]
        or args.minimize_states != budget["minimize_states"]
        or args.max_rounds != budget["max_rounds"]
        or args.process_timeout != budget["seconds"]
    ):
        raise ValueError("diagonal run arguments differ from the frozen budget")
    native = args.native.resolve(strict=True)
    args.output.mkdir(parents=True)
    (args.output / "tmp").mkdir()
    for name in ("TMPDIR", "TMP", "TEMP"):
        os.environ[name] = str((args.output / "tmp").resolve())
    configuration = {
        "problem_file_sha256": problem_file_sha,
        "problem_sha256": problem["problem_sha256"],
        "native_sha256": hashlib.sha256(native.read_bytes()).hexdigest(),
        "arguments": {
            key: str(value) if isinstance(value, Path) else value
            for key, value in vars(args).items()
        },
    }
    write_record(args.output / "configuration.json", configuration)
    seed = build_seed_result(problem, tiling)
    started = monotonic()
    search = synthesize(
        tiling,
        k=7,
        max_states=args.max_states,
        max_rounds=args.max_rounds,
        timeout_ms=max(1_000, int(args.seconds * 1_000)),
        game_factory=functools.partial(
            ResidualLocalGame,
            binary=native,
            process_timeout=min(args.process_timeout, args.seconds),
        ),
        max_seconds=args.seconds,
        seed_result=seed,
        minimize_states=args.minimize_states,
    )
    result = {
        "schema": "connectplay-paired-tile-diagonal-cover-result-v1",
        "problem": problem,
        "problem_sha256": problem["problem_sha256"],
        "search": search,
    }
    result_sha = write_record(args.output / "result.json.gz", result)
    command = [
        sys.executable,
        "-m",
        "tools.verify_paired_tile_diagonal_case",
        str(args.output / "result.json.gz"),
        str(args.output / "verification.json"),
        "--result-sha256",
        result_sha,
        "--problem-sha256",
        problem["problem_sha256"],
    ]
    with (args.output / "verification.log").open("x") as log:
        completed = subprocess.run(
            command,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=180,
            check=False,
        )
    if completed.returncode:
        raise RuntimeError(f"independent verifier exited {completed.returncode}")
    verification, verification_sha = read_record(args.output / "verification.json")
    summary = {
        "status": search["status"],
        "problem_sha256": problem["problem_sha256"],
        "pending_index": problem["pending_index"],
        "priority": problem["priority"],
        "shape_class": problem["shape_class"],
        "source_lattice": problem["source_lattice"],
        "pair_subgroup": problem["pair_subgroup"],
        "line_classes": search["line_classes"],
        "target_variables": search["target_variables"],
        "rounds": search["rounds"],
        "local_calls": search["local_calls"],
        "local_states": search["local_states"],
        "cores": len(search["cores"]),
        "seed_cores": search["seed_cores"],
        "certificates": len(search.get("certificates", [])),
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "independently_verified": verification["verified"],
        "seconds": round(monotonic() - started, 3),
    }
    write_record(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
