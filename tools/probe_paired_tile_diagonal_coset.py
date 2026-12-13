"""Run bounded exact LocalGame probes on diagonal-coset paired skeletons."""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_residual import ResidualLocalGame
from connectplay.block_search import CoverProblem, replay_search_certificate, synthesize
from connectplay.immutable_records import read_record, write_record
from tools.screen_paired_tile_diagonal_coset import (
    TranslationTiling,
    diagonal_paired_tiling,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_NATIVE = (
    ROOT / "certificates/defense-paired-tile-defense-v1/native-v1/"
    "local-game-residual"
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_key(row):
    return row["shape_class"], tuple(row["source_lattice"])


def verify_probe(row, search):
    expected, shift = diagonal_paired_tiling(
        row["source_cells"], row["source_lattice"]
    )
    tiling = TranslationTiling.from_dict(search["tiling"])
    if (tiling != expected
            or list(shift) != row["pair_shift_physical"]
            or [list(point) for point in tiling.cells] != row["paired_cells"]
            or list(tiling.lattice) != row["paired_lattice"]
            or search["k"] != 7 or search["line_classes"] != 96
            or search["window"] is not None
            or any(search[name] for name in (
                "triple_forks", "centered_forks", "forcing_forks",
                "recursive_forks", "structural_only",
            ))):
        raise ValueError("diagonal paired probe changed its geometry or flags")
    problem = CoverProblem(tiling, 7, timeout_ms=30_000)
    if len(problem.lines) != 96 or len(problem.pool) != search["target_variables"]:
        raise ValueError("diagonal paired probe geometry counts differ")
    attack_states = 0
    for core in search["cores"]:
        if core.get("kind") != 0 or core.get("kinds", [0]) != [0]:
            raise ValueError("diagonal paired attack has another block kind")
        checked = replay_search_certificate(
            24, core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("diagonal paired attack replay differs")
        problem.exclude(0, core["targets"])
        attack_states += checked
    status = search["status"]
    defense_states = 0
    if status.startswith("excluded_"):
        if problem.solver.check() != z3.unsat:
            raise ValueError("diagonal paired exclusion remains satisfiable")
    elif status == "candidate":
        certificates = search.get("certificates", [])
        if len(certificates) != 1 or certificates[0]["kind"] != 0:
            raise ValueError("diagonal paired candidate certificate differs")
        certificate = certificates[0]
        checked = replay_search_certificate(
            24, certificate["targets"], certificate["defense"], defender=True
        )
        if checked != certificate["checked_states"]:
            raise ValueError("diagonal paired defense replay differs")
        if not all(any(target & mask == target
                       for _, mask in line for target in certificate["targets"])
                   for line in problem.lines):
            raise ValueError("diagonal paired defense does not cover every line")
        defense_states = checked
    elif not status.startswith("unknown_"):
        raise ValueError("unknown diagonal paired probe status")
    return {
        "verified": True,
        "status": status,
        "attack_states": attack_states,
        "defense_states": defense_states,
    }


def run_case(task):
    row, rank, native_text, native_sha, seconds, max_states, minimize_states = task
    tiling, _ = diagonal_paired_tiling(
        row["source_cells"], row["source_lattice"]
    )
    started = monotonic()
    search = synthesize(
        tiling,
        k=7,
        max_states=max_states,
        max_rounds=100_000,
        timeout_ms=max(1_000, int(1_000 * seconds)),
        game_factory=functools.partial(
            ResidualLocalGame,
            binary=Path(native_text),
            process_timeout=max(2, min(40, seconds)),
        ),
        max_seconds=seconds,
        minimize_states=minimize_states,
    )
    verification = verify_probe(row, search)
    return {
        "schema": "connectplay-paired-tile-diagonal-probe-v1",
        "rank": rank,
        "shape_class": row["shape_class"],
        "source_lattice": row["source_lattice"],
        "screen_row": row,
        "native_sha256": native_sha,
        "seconds_limit": seconds,
        "max_states": max_states,
        "minimize_states": minimize_states,
        "elapsed_seconds": round(monotonic() - started, 3),
        "search": search,
        "verification": verification,
        "boundary": "Only a candidate with a replayed defense is positive; unknown "
                    "is inconclusive.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, default=DEFAULT_NATIVE)
    parser.add_argument("--cases", type=int, default=12)
    parser.add_argument("--start-rank", type=int, default=1)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    args = parser.parse_args()
    if (args.output.exists() or not 1 <= args.cases <= 40
            or not 1 <= args.start_rank <= 40
            or args.start_rank + args.cases - 1 > 40
            or not 1 <= args.workers <= 8 or args.seconds <= 0
            or args.max_states < 1
            or not 0 <= args.minimize_states <= args.max_states):
        parser.error("a new output and valid bounded probe arguments are required")
    screen, screen_sha = read_record(args.screen)
    if (screen.get("schema") != "connectplay-paired-tile-diagonal-screen-v1"
            or screen.get("paired_witnesses") != 226
            or not screen.get("all_transversals_verified")
            or not screen.get("all_rooted_line_counts_verified")
            or len(screen.get("ranking", []))
            < args.start_rank + args.cases - 1):
        raise ValueError("diagonal paired screen scope differs")
    rows = {row_key(row): row for row in screen["rows"]}
    if len(rows) != 226:
        raise ValueError("diagonal paired screen contains duplicate rows")
    selected = []
    selected_ranks = screen["ranking"][
        args.start_rank - 1:args.start_rank - 1 + args.cases
    ]
    for rank, item in enumerate(selected_ranks, args.start_rank):
        row = rows[item["shape_class"], tuple(item["source_lattice"])]
        if row["skeleton"]["status"] != "pair_skeleton_sat":
            raise ValueError("ranked diagonal paired row is not skeleton SAT")
        selected.append((rank, row))
    native = args.native.resolve(strict=True)
    native_sha = digest(native)
    tasks = [(
        row, rank, str(native), native_sha, args.seconds,
        args.max_states, args.minimize_states,
    ) for rank, row in selected]
    args.output.mkdir(parents=True)
    completed = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for result in executor.map(run_case, tasks, chunksize=1):
            name = (f"rank-{result['rank']:02d}-shape-{result['shape_class']:04d}-"
                    f"hnf-{'-'.join(map(str, result['source_lattice']))}-diag")
            result_path = args.output / f"{name}.json.gz"
            result_sha = write_record(result_path, result)
            summary = {
                "name": name,
                "rank": result["rank"],
                "shape_class": result["shape_class"],
                "source_lattice": result["source_lattice"],
                "status": result["search"]["status"],
                "rounds": result["search"]["rounds"],
                "local_calls": result["search"]["local_calls"],
                "local_states": result["search"]["local_states"],
                "cores": len(result["search"]["cores"]),
                "certificates": len(result["search"].get("certificates", [])),
                "elapsed_seconds": result["elapsed_seconds"],
                "result_file": result_path.name,
                "result_sha256": result_sha,
                "verified": result["verification"]["verified"],
            }
            completed.append(summary)
            print(json.dumps(summary), flush=True)
    completed.sort(key=lambda row: row["rank"])
    statuses = {
        status: sum(row["status"] == status for row in completed)
        for status in sorted({row["status"] for row in completed})
    }
    manifest = {
        "schema": "connectplay-paired-tile-diagonal-probe-manifest-v1",
        "scope": "short exact LocalGame probes of top-ranked m+n-even paired "
                 "skeletons",
        "screen": str(args.screen.resolve().relative_to(ROOT)),
        "screen_sha256": screen_sha,
        "native": str(native.relative_to(ROOT)),
        "native_sha256": native_sha,
        "arguments": {
            "cases": args.cases,
            "start_rank": args.start_rank,
            "workers": args.workers,
            "seconds": args.seconds,
            "max_states": args.max_states,
            "minimize_states": args.minimize_states,
        },
        "status_counts": statuses,
        "cases": completed,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "Unknown probes are inconclusive; skeleton SAT is not a defense.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"status_counts": statuses,
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
