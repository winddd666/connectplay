"""Run one frozen 48-cell four-tile LocalGame/CEGAR problem."""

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
from tools.probe_four_tile_defenses import verify_probe
from tools.screen_four_tile_defenses import four_tile_tiling

ROOT = Path(__file__).resolve().parents[1]
NATIVE_SHA256 = "cea2593c5b0354b3c1380773f7779146aaef71c1687ba358a9918798d97589cb"
EVIDENCE_SHA256 = {
    "screen": "f451d9dc0fe6275642b6b0b08880210ae11e4c36c44a7b6abb6961e259502fc8",
    "screen_audit": "af52afd455f911b004be88868746eb4970503f6590baae517986bba30a0291d3",
    "top12_manifest": "e56ef22ff52230c8243cc9c3ff2547f89bec614338bc3c04000313f9064cc277",
    "top12_audit": "9c2d995e004b5f9406e8553899b0c571e3f3f7021b9e71546499871be278b485",
    "portable_native_audit": "c2e5496f61cb9e8ddcae9e9dde0f6233ba08e8b6eec31ecd8ae640fadc5e5339",
}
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
        problem.get("schema") != "connectplay-four-tile-cover-problem-v1"
        or problem.get("problem_sha256")
        != value_digest(
            {key: value for key, value in problem.items() if key != "problem_sha256"}
        )
        or problem.get("k") != 7
        or problem.get("raw_rooted_line_orbits") != 192
        or problem.get("native_format") != WIDE_FORMAT
        or problem.get("native_sha256") != NATIVE_SHA256
        or problem.get("evidence_sha256") != EVIDENCE_SHA256
        or problem.get("run_budget") != RUN_BUDGET
        or problem.get("screen_row", {}).get("skeleton", {}).get("status")
        != "pair_skeleton_sat"
    ):
        raise ValueError("invalid four-tile problem identity")
    required_tools = problem.get("required_tool_sha256", {})
    if not required_tools or any(
        digest((ROOT / relative).resolve(strict=True)) != expected
        for relative, expected in required_tools.items()
    ):
        raise ValueError("four-tile problem tool identity differs")
    row = problem["screen_row"]
    tiling = four_tile_tiling(
        problem["source_cells"],
        problem["source_lattice"],
        problem["abstract_index_four_hnf"],
    )
    lines = tiling.intersection_classes(7)
    pool = {item for line in lines for item in line}
    if (
        problem["shape_class"] != row["shape_class"]
        or problem["source_cells"] != row["source_cells"]
        or problem["source_lattice"] != row["source_lattice"]
        or problem["abstract_index_four_hnf"]
        != row["abstract_index_four_hnf"]
        or problem["four_tile_cells"] != [list(point) for point in tiling.cells]
        or problem["four_tile_cells"] != row["four_tile_cells"]
        or problem["four_tile_lattice"] != list(tiling.lattice)
        or problem["four_tile_lattice"] != row["four_tile_lattice"]
        or problem["unique_line_classes"] != len(set(lines))
        or problem["target_variables"] != len(pool)
        or problem["target_variables"] != row["skeleton"]["target_variables"]
        or len(lines) != 192
        or any(not line for line in lines)
    ):
        raise ValueError("four-tile problem geometry differs")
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
        raise ValueError("four-tile run arguments differ from the frozen budget")
    native = args.native.resolve(strict=True)
    native_sha = digest(native)
    if args.native_sha256 != NATIVE_SHA256 or native_sha != args.native_sha256:
        raise ValueError("four-tile portable native identity differs")

    args.output.mkdir(parents=True)
    (args.output / "tmp").mkdir()
    for name in ("TMPDIR", "TMP", "TEMP"):
        os.environ[name] = str((args.output / "tmp").resolve())
    configuration = {
        "problem_file_sha256": problem_file_sha,
        "problem_sha256": problem["problem_sha256"],
        "native_format": WIDE_FORMAT,
        "native_sha256": native_sha,
        "evidence_sha256": problem["evidence_sha256"],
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
    producer_verification = verify_probe(problem["screen_row"], search)
    result = {
        "schema": "connectplay-four-tile-cover-result-v1",
        "problem": problem,
        "problem_sha256": problem["problem_sha256"],
        "search": search,
        "producer_verification": producer_verification,
    }
    result_sha = write_record(args.output / "result.json.gz", result)
    command = [
        sys.executable,
        "-m",
        "tools.verify_four_tile_case",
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
        "abstract_index_four_hnf": problem["abstract_index_four_hnf"],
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
