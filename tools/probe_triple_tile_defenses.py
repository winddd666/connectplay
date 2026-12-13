"""Run short exact LocalGame probes on ranked 36-cell triple-tile rows."""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_search import CoverProblem, synthesize
from connectplay.immutable_records import read_record, write_record
from connectplay.wide_residual import WideResidualLocalGame, replay_wide_residual
from tools.screen_paired_tile_defenses import TranslationTiling
from tools.screen_triple_tile_defenses import triple_tiling

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_NATIVE = (
    ROOT / "certificates/defense-wide-residual-audit-v1/source/wide-residual-control"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_key(row):
    return (
        row["shape_class"],
        tuple(row["source_lattice"]),
        tuple(row["triple_subgroup_mod3_kernel"]),
    )


def verify_probe(row, search):
    expected, shift = triple_tiling(
        row["source_cells"],
        row["source_lattice"],
        row["triple_subgroup_mod3_kernel"],
    )
    tiling = TranslationTiling.from_dict(search["tiling"])
    if (
        tiling != expected
        or list(shift) != row["coset_shift_physical"]
        or [list(point) for point in tiling.cells] != row["triple_cells"]
        or list(tiling.lattice) != row["triple_lattice"]
        or search["k"] != 7
        or search["line_classes"] != 144
        or search["window"] is not None
        or any(
            search[name]
            for name in (
                "triple_forks",
                "centered_forks",
                "forcing_forks",
                "recursive_forks",
                "structural_only",
            )
        )
    ):
        raise ValueError("triple probe changed its declared geometry or flags")

    problem = CoverProblem(tiling, 7, timeout_ms=30_000)
    if len(problem.lines) != 144 or len(problem.pool) != search["target_variables"]:
        raise ValueError("triple probe geometry counts differ")
    attack_states = 0
    for core in search["cores"]:
        if core.get("kind") != 0 or core.get("kinds", [0]) != [0]:
            raise ValueError("uniform triple core has another kind")
        checked = replay_wide_residual(
            36, core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("triple attack certificate replay differs")
        problem.exclude(0, core["targets"])
        attack_states += checked

    status = search["status"]
    defense_states = 0
    if status.startswith("excluded_"):
        if problem.solver.check() != z3.unsat:
            raise ValueError("triple exclusion constraints remain satisfiable")
    elif status == "candidate":
        certificates = search.get("certificates", [])
        if len(certificates) != 1 or certificates[0]["kind"] != 0:
            raise ValueError("uniform triple candidate has wrong certificates")
        certificate = certificates[0]
        checked = replay_wide_residual(
            36, certificate["targets"], certificate["defense"], defender=True
        )
        if checked != certificate["checked_states"]:
            raise ValueError("triple defense certificate replay differs")
        selected = certificate["targets"]
        if not all(
            any(target & mask == target for _, mask in line for target in selected)
            for line in problem.lines
        ):
            raise ValueError("triple defense certificate does not cover every G7 line")
        defense_states = checked
    elif not status.startswith("unknown_"):
        raise ValueError("invalid triple probe status")
    return {
        "verified": True,
        "status": status,
        "attack_states": attack_states,
        "defense_states": defense_states,
    }


def run_case(task):
    row, rank, native_text, native_sha, seconds, max_states, minimize_states = task
    native = Path(native_text)
    tiling, _ = triple_tiling(
        row["source_cells"],
        row["source_lattice"],
        row["triple_subgroup_mod3_kernel"],
    )
    started = monotonic()
    search = synthesize(
        tiling,
        k=7,
        max_states=max_states,
        max_rounds=100_000,
        timeout_ms=max(1_000, int(1_000 * seconds)),
        game_factory=functools.partial(
            WideResidualLocalGame,
            binary=native,
            process_timeout=max(2, min(40, seconds)),
        ),
        max_seconds=seconds,
        minimize_states=minimize_states,
    )
    verification = verify_probe(row, search)
    return {
        "schema": "connectplay-triple-tile-defense-probe-v1",
        "rank": rank,
        "shape_class": row["shape_class"],
        "source_lattice": row["source_lattice"],
        "triple_subgroup": row["triple_subgroup"],
        "triple_subgroup_mod3_kernel": row["triple_subgroup_mod3_kernel"],
        "screen_row": row,
        "native_sha256": native_sha,
        "seconds_limit": seconds,
        "max_states": max_states,
        "minimize_states": minimize_states,
        "elapsed_seconds": round(monotonic() - started, 3),
        "search": search,
        "verification": verification,
        "boundary": "Only a candidate with a replayed defense certificate is a "
        "defense; unknown is inconclusive.",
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
    if (
        args.output.exists()
        or not 1 <= args.cases <= 80
        or args.start_rank < 1
        or not 1 <= args.workers <= 8
        or args.seconds <= 0
        or args.max_states < 1
        or not 0 <= args.minimize_states <= args.max_states
    ):
        parser.error("new output and valid bounded search arguments are required")

    screen, screen_sha = read_record(args.screen)
    if (
        screen.get("schema") != "connectplay-triple-tile-defense-screen-v1"
        or screen.get("source_witnesses") != 226
        or screen.get("triple_witnesses") != 904
        or not screen.get("all_transversals_verified")
        or not screen.get("all_rooted_line_counts_verified")
    ):
        raise ValueError("triple screen scope differs")
    if args.start_rank + args.cases - 1 > len(screen["ranking"]):
        parser.error("requested ranks exceed the skeleton-SAT ranking")
    by_key = {row_key(row): row for row in screen["rows"]}
    if len(by_key) != 904:
        raise ValueError("triple screen contains duplicate rows")

    selected = []
    ranked = screen["ranking"][
        args.start_rank - 1 : args.start_rank - 1 + args.cases
    ]
    for rank, item in enumerate(ranked, args.start_rank):
        key = (
            item["shape_class"],
            tuple(item["source_lattice"]),
            tuple(item["triple_subgroup_mod3_kernel"]),
        )
        row = by_key[key]
        if row["skeleton"]["status"] != "pair_skeleton_sat":
            raise ValueError("ranked triple row is not skeleton SAT")
        selected.append((rank, row))

    native = args.native.resolve(strict=True)
    native_sha = digest(native)
    tasks = [
        (
            row,
            rank,
            str(native),
            native_sha,
            args.seconds,
            args.max_states,
            args.minimize_states,
        )
        for rank, row in selected
    ]
    args.output.mkdir(parents=True)
    completed = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for result in executor.map(run_case, tasks, chunksize=1):
            kernel = "-".join(map(str, result["triple_subgroup_mod3_kernel"]))
            name = (
                f"rank-{result['rank']:03d}-shape-{result['shape_class']:04d}-"
                f"hnf-{'-'.join(map(str, result['source_lattice']))}-kernel-{kernel}"
            )
            result_path = args.output / f"{name}.json.gz"
            result_sha = write_record(result_path, result)
            summary = {
                "name": name,
                "rank": result["rank"],
                "shape_class": result["shape_class"],
                "source_lattice": result["source_lattice"],
                "triple_subgroup": result["triple_subgroup"],
                "triple_subgroup_mod3_kernel": result[
                    "triple_subgroup_mod3_kernel"
                ],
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
    statuses = Counter(row["status"] for row in completed)
    manifest = {
        "schema": "connectplay-triple-tile-defense-probe-manifest-v1",
        "scope": "short exact LocalGame/CEGAR probes of ranked triple-tile "
        "skeleton survivors",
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
        "status_counts": dict(sorted(statuses.items())),
        "cases": completed,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "Unknown probes are inconclusive; skeleton SAT is not a defense.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "status_counts": manifest["status_counts"],
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
