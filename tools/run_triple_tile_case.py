"""Run one frozen 36-cell triple-tile LocalGame/CEGAR problem."""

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

from connectplay.block_search import synthesize
from connectplay.immutable_records import read_record, write_record
from connectplay.wide_residual import FORMAT as WIDE_FORMAT
from connectplay.wide_residual import WideResidualLocalGame
from tools.probe_triple_tile_defenses import verify_probe
from tools.screen_triple_tile_defenses import triple_tiling

ROOT = Path(__file__).resolve().parents[1]
RUN_BUDGET = {
    "seconds": 15,
    "max_states": 5_000_000,
    "minimize_states": 100_000,
    "max_rounds": 100_000,
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value_digest(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def verify_problem(problem):
    if (
        problem.get("schema") != "connectplay-triple-tile-cover-problem-v1"
        or problem.get("problem_sha256")
        != value_digest(
            {key: value for key, value in problem.items() if key != "problem_sha256"}
        )
        or problem.get("k") != 7
        or problem.get("raw_rooted_line_orbits") != 144
        or problem.get("native_format") != WIDE_FORMAT
        or problem.get("run_budget") != RUN_BUDGET
        or problem.get("screen_row", {}).get("skeleton", {}).get("status")
        != "pair_skeleton_sat"
    ):
        raise ValueError("invalid triple-tile problem identity")
    required_tools = problem.get("required_tool_sha256", {})
    if not required_tools or any(
        digest((ROOT / relative).resolve(strict=True)) != expected
        for relative, expected in required_tools.items()
    ):
        raise ValueError("triple-tile problem tool identity differs")
    row = problem["screen_row"]
    tiling, shift = triple_tiling(
        problem["source_cells"],
        problem["source_lattice"],
        problem["triple_subgroup_mod3_kernel"],
    )
    lines = tiling.intersection_classes(7)
    pool = {item for line in lines for item in line}
    if (
        problem["shape_class"] != row["shape_class"]
        or problem["source_cells"] != row["source_cells"]
        or problem["source_lattice"] != row["source_lattice"]
        or problem["triple_subgroup"] != row["triple_subgroup"]
        or problem["triple_subgroup_mod3_kernel"]
        != row["triple_subgroup_mod3_kernel"]
        or problem["coset_shift_physical"] != list(shift)
        or problem["coset_shift_physical"] != row["coset_shift_physical"]
        or problem["triple_cells"] != [list(point) for point in tiling.cells]
        or problem["triple_cells"] != row["triple_cells"]
        or problem["triple_lattice"] != list(tiling.lattice)
        or problem["triple_lattice"] != row["triple_lattice"]
        or problem["unique_line_classes"] != len(set(lines))
        or problem["target_variables"] != len(pool)
        or problem["target_variables"] != row["skeleton"]["target_variables"]
        or len(lines) != 144
        or any(not line for line in lines)
    ):
        raise ValueError("triple-tile problem geometry differs")
    return tiling


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--problem-file-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--native-sha256", required=True)
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--process-timeout", type=float, default=15)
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
    problem, problem_file_sha = read_record(args.problem, args.problem_file_sha256)
    tiling = verify_problem(problem)
    budget = problem["run_budget"]
    if (
        args.seconds != budget["seconds"]
        or args.max_states != budget["max_states"]
        or args.minimize_states != budget["minimize_states"]
        or args.max_rounds != budget["max_rounds"]
        or args.process_timeout != budget["seconds"]
    ):
        raise ValueError("triple run arguments differ from the frozen budget")
    native = args.native.resolve(strict=True)
    native_sha = digest(native)
    if args.native_sha256 != problem["native_sha256"] or native_sha != args.native_sha256:
        raise ValueError("triple wide native identity differs")

    args.output.mkdir(parents=True)
    (args.output / "tmp").mkdir()
    for name in ("TMPDIR", "TMP", "TEMP"):
        os.environ[name] = str((args.output / "tmp").resolve())
    configuration = {
        "problem_file_sha256": problem_file_sha,
        "problem_sha256": problem["problem_sha256"],
        "native_format": WIDE_FORMAT,
        "native_sha256": native_sha,
        "required_tool_sha256": problem["required_tool_sha256"],
        "arguments": {
            key: str(value) if isinstance(value, Path) else value
            for key, value in vars(args).items()
        },
    }
    write_record(args.output / "configuration.json", configuration)

    started = monotonic()
    search = synthesize(
        tiling,
        k=7,
        max_states=args.max_states,
        max_rounds=args.max_rounds,
        timeout_ms=max(1_000, int(args.seconds * 1_000)),
        game_factory=functools.partial(
            WideResidualLocalGame,
            binary=native,
            process_timeout=args.process_timeout,
        ),
        max_seconds=args.seconds,
        minimize_states=args.minimize_states,
    )
    checked = verify_probe(problem["screen_row"], search)
    result = {
        "schema": "connectplay-triple-tile-cover-result-v1",
        "problem": problem,
        "problem_sha256": problem["problem_sha256"],
        "search": search,
        "producer_verification": checked,
    }
    result_sha = write_record(args.output / "result.json.gz", result)
    command = [
        sys.executable,
        "-m",
        "tools.verify_triple_tile_case",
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
            timeout=300,
            check=False,
        )
    if completed.returncode:
        raise RuntimeError(f"independent verifier exited {completed.returncode}")
    verification, verification_sha = read_record(args.output / "verification.json")
    summary = {
        "status": search["status"],
        "problem_sha256": problem["problem_sha256"],
        "pending_index": problem["pending_index"],
        "rank": problem["rank"],
        "shape_class": problem["shape_class"],
        "source_lattice": problem["source_lattice"],
        "triple_subgroup_mod3_kernel": problem["triple_subgroup_mod3_kernel"],
        "line_classes": search["line_classes"],
        "target_variables": search["target_variables"],
        "rounds": search["rounds"],
        "local_calls": search["local_calls"],
        "local_states": search["local_states"],
        "cores": len(search["cores"]),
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
