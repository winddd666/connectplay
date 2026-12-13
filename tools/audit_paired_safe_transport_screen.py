"""Cold structural audit and merge of paired safe-transport screen shards."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import monotonic

import z3

from connectplay.immutable_records import write_record
from connectplay.label_transport import map_targets
from tools.screen_paired_safe_transport import (
    bits,
    covers,
    load_high_families,
    load_paired_rows,
    physical_d4_screen,
    real_lines,
    row_identity,
    static_pairing_status,
)

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cold_arbitrary_transport_status(
    lines: tuple[tuple[int, ...], ...], families: list[dict], timeout_ms: int
) -> dict:
    """Rebuild the Boolean transport query in a fresh solver process.

    The variables have audit-specific names and each query uses a fresh solver
    in an audit worker.  SAT witnesses are checked through the direct masks.
    """
    mapping = [
        [z3.Bool(f"audit_map_{old}_{new}") for new in range(24)]
        for old in range(24)
    ]
    selected = [z3.Bool(f"audit_family_{index}") for index in range(len(families))]
    solver = z3.Solver()
    solver.set(random_seed=0, timeout=timeout_ms)
    solver.add(z3.PbEq([(variable, 1) for variable in selected], 1))
    for old in range(24):
        solver.add(z3.PbEq([(mapping[old][new], 1) for new in range(24)], 1))
    for new in range(24):
        solver.add(z3.PbEq([(mapping[old][new], 1) for old in range(24)], 1))
    unique_lines = tuple(sorted(set(lines)))
    targets = tuple(sorted({target for family in families for target in family["targets"]}))
    placements = {}
    for line_index, line in enumerate(unique_lines):
        for target in targets:
            source = bits(target)
            choices = []
            for part_index, part in enumerate(line):
                destination = bits(part)
                if len(source) > len(destination):
                    continue
                placed = z3.Bool(f"audit_placed_{line_index}_{target}_{part_index}")
                choices.append(placed)
                for old in source:
                    solver.add(
                        z3.Or(
                            z3.Not(placed),
                            *(mapping[old][new] for new in destination),
                        )
                    )
            placements[line_index, target] = choices
    for family_index, family in enumerate(families):
        for line_index in range(len(unique_lines)):
            choices = [
                placed
                for target in family["targets"]
                for placed in placements[line_index, target]
            ]
            solver.add(z3.Or(z3.Not(selected[family_index]), *choices))
    started = monotonic()
    verdict = solver.check()
    seconds = monotonic() - started
    if verdict != z3.sat:
        return {"status": str(verdict), "seconds": seconds}
    model = solver.model()
    family_index = next(
        index for index, variable in enumerate(selected) if z3.is_true(model[variable])
    )
    witness = [
        next(new for new in range(24) if z3.is_true(model[mapping[old][new]]))
        for old in range(24)
    ]
    moved = map_targets(24, families[family_index]["targets"], witness)
    if set(witness) != set(range(24)) or not covers(lines, moved):
        raise ValueError("independent Boolean SAT witness failed direct checking")
    return {
        "status": "sat",
        "seconds": seconds,
        "family_index": family_index,
        "permutation": witness,
    }


def cold_row_task(payload: tuple[int, tuple[tuple[int, ...], ...], list[dict], int]) -> dict:
    index, lines, families, timeout_ms = payload
    return {"row_index": index, **cold_arbitrary_transport_status(lines, families, timeout_ms)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shards", type=Path, nargs="+")
    parser.add_argument("output", type=Path)
    parser.add_argument("--replay-smt-unsat", action="store_true")
    parser.add_argument("--smt-timeout-ms", type=int, default=30_000)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if (
        args.output.exists()
        or len(args.shards) < 1
        or not 1 <= args.smt_timeout_ms <= 600_000
        or not 1 <= args.workers <= 4
    ):
        parser.error("shards, a new output, and a bounded SMT timeout are required")
    rows, screen_sources = load_paired_rows()
    families = load_high_families()
    expected_families = json.loads(
        json.dumps(
            [
                {key: value for key, value in family.items() if key != "certificate"}
                for family in families
            ]
        )
    )
    seen = {}
    shard_bindings = []
    transport_counts = Counter()
    for root in args.shards:
        path = root / "screen.json"
        data = json.loads(path.read_text())
        if (
            data.get("schema") != "connectplay-paired-safe-transport-screen-v1"
            or data.get("screen_sources") != screen_sources
            or data.get("families") != expected_families
            or data.get("positive_files") != []
        ):
            raise ValueError("screen shard scope, sources, or positive state differs")
        shard_bindings.append(
            {
                "file": str(path.resolve()),
                "sha256": digest(path),
                "range": data["range"],
                "counts": data["arbitrary_transport_counts"],
            }
        )
        for record in data["rows"]:
            index = record["row_index"]
            if index in seen or record | {"static_pairing": None, "transport": None} != (
                row_identity(index, rows[index])
                | {"static_pairing": None, "transport": None}
            ):
                raise ValueError("duplicate or incorrectly bound screen row")
            status = record["transport"]["status"]
            if status not in {"unsat", "unknown"}:
                raise ValueError("unexpected unverified screen status")
            transport_counts[status] += 1
            seen[index] = record
    if set(seen) != set(range(324)):
        raise ValueError("shards do not partition all 324 skeleton-SAT rows")

    matching_counts = Counter()
    for index, row in enumerate(rows):
        rebuilt = static_pairing_status(real_lines(row))
        if rebuilt != seen[index]["static_pairing"]:
            raise ValueError("saved static matching result differs on cold replay")
        matching_counts[rebuilt["status"]] += 1
    physical = physical_d4_screen(rows, families)
    if any(
        json.loads((root / "screen.json").read_text())["physical_d4"] != physical
        for root in args.shards
    ):
        raise ValueError("saved exact coordinate-isomorphism scan differs")
    cold_transport_rows = []
    cold_transport_counts = Counter()
    if args.replay_smt_unsat:
        unsat_indices = sorted(
            index for index, record in seen.items() if record["transport"]["status"] == "unsat"
        )
        lean_families = [{"targets": family["targets"]} for family in families]
        tasks = [
            (index, real_lines(rows[index]), lean_families, args.smt_timeout_ms)
            for index in unsat_indices
        ]
        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            replayed = executor.map(cold_row_task, tasks)
            for completed, replay in enumerate(replayed, 1):
                cold_transport_counts[replay["status"]] += 1
                cold_transport_rows.append(replay)
                if completed % 10 == 0:
                    print(
                        json.dumps(
                            {
                                "cold_smt_unsat_completed": completed,
                                "counts": cold_transport_counts,
                            }
                        ),
                        flush=True,
                    )
        if any(record["status"] != "unsat" for record in cold_transport_rows):
            raise ValueError("a saved SMT UNSAT verdict was not reproduced")
    result = {
        "schema": "connectplay-paired-safe-transport-screen-audit-v1",
        "shards": shard_bindings,
        "paired_screen_sources": screen_sources,
        "families": len(families),
        "capacity_values": [family["capacity"] for family in families],
        "paired_skeleton_sat_rows": len(rows),
        "physical_d4": physical,
        "cold_static_pairing_counts": dict(sorted(matching_counts.items())),
        "arbitrary_transport_counts": dict(sorted(transport_counts.items())),
        "positive_candidates": 0,
        "all_shard_rows_bound_to_rebuilt_geometry": True,
        "all_static_matching_verdicts_cold_replayed": True,
        "cold_arbitrary_transport_unsat_replay": {
            "enabled": args.replay_smt_unsat,
            "encoding": "fresh 24-by-24 Boolean bijection matrix and placement implications",
            "random_seed": 0,
            "workers": args.workers,
            "timeout_ms_per_saved_unsat_row": args.smt_timeout_ms,
            "counts": dict(sorted(cold_transport_counts.items())),
            "rows": cold_transport_rows,
        },
        "all_smt_unsat_verdicts_cold_replayed": (
            args.replay_smt_unsat
            and cold_transport_counts == Counter({"unsat": transport_counts["unsat"]})
        ),
        "smt_unsat_verdicts_not_cold_replayed": not args.replay_smt_unsat,
        "unknown_has_no_negative_meaning": True,
        "source_files": {
            str(Path(__file__).relative_to(ROOT)): digest(Path(__file__)),
            "tools/screen_paired_safe_transport.py": digest(
                ROOT / "tools/screen_paired_safe_transport.py"
            ),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_record(args.output, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
