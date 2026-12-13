"""Search proved 24-cell defenses on the 324 paired-tile SAT skeletons.

This is a local screening tool.  A positive result is checked in three
independent layers: the original complete defense certificate is replayed,
the label map is an exact permutation, and every one of the 96 rooted G7
lines is covered after rebuilding its real tile intersections.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_grouped import verify_defense
from connectplay.immutable_records import write_record
from connectplay.label_transport import (
    D4,
    d4_mapping,
    make_transport,
    map_targets,
    semantic_sha256,
    target_family,
    verify_transport,
)
from tools.screen_paired_tile_defenses import TranslationTiling

ROOT = Path(__file__).resolve().parents[1]
OLD_SCREEN = ROOT / (
    "certificates/defense-paired-tile-defense-v1/exploratory-screen-v1/screen.json"
)
DIAGONAL_SCREEN = ROOT / (
    "certificates/defense-paired-tile-diagonal-v1/exploratory-screen-v1/screen.json"
)
SCREEN_HASHES = {
    OLD_SCREEN: "472c3b86b7f85b95f6a1b432f8067151674bb1ee4a6643e5550814e9daddb479",
    DIAGONAL_SCREEN: "df55c80f32e33f736bdf7a637e5ef722010c1592960d682a6972863b2081fb7a",
}
HIGH_RELEASES = (
    ("u0-capacity90", "defense-local-capacity90-v2", "universe-000-capacity90-v1"),
    ("u0-capacity91", "defense-local-capacity91-v1", "universe-000-capacity91-v1"),
    ("u0-capacity92", "defense-local-capacity92-v1", "universe-000-capacity92-v1"),
    ("u0-capacity93", "defense-local-capacity93-v1", "universe-000-capacity93-v1"),
    ("u0-capacity95", "defense-local-capacity94-v1", "universe-000-capacity95-v1"),
    ("u0-capacity96", "defense-local-capacity96-v1", "universe-000-capacity96-v1"),
    ("u2-capacity90", "defense-local-u2-capacity90-v1", "universe-002-capacity90-v1"),
)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_json(path: Path):
    raw = path.read_bytes()
    return json.loads(raw), raw


def bits(mask: int) -> tuple[int, ...]:
    return tuple(index for index in range(24) if mask >> index & 1)


def load_high_families() -> list[dict]:
    """Bind the seven canonical >=90 releases to their complete proof pools."""
    rows = []
    for name, experiment, release_name in HIGH_RELEASES:
        release_path = (
            ROOT / "certificates" / experiment / "releases" / release_name / "release.json"
        )
        pool_path = release_path.with_name("policy.json.gz")
        release, release_raw = read_json(release_path)
        pool_raw = pool_path.read_bytes()
        pool = json.loads(gzip.decompress(pool_raw))
        if (
            release.get("schema") != "connectplay-capacity-safe-release-v1"
            or release.get("size") != 24
            or release["policy_file"]["sha256"] != digest(pool_raw)
            or pool.get("size") != 24
            or len(pool.get("certificates", ())) != 1
        ):
            raise ValueError(f"{name}: release or full proof pool binding differs")
        certificate = pool["certificates"][0]
        report = release["source_verification"]["full_report"]
        if (
            semantic_sha256(certificate) != release["certificate_semantic_sha256"]
            or target_family(24, certificate["targets"])
            != target_family(24, release["targets"])
            or certificate["checked_states"] != release["certificate_checked_states"]
            or report.get("verified") is not True
            or report.get("status") != "safe"
            or report.get("defense_states") != certificate["checked_states"]
            or report.get("result_sha256") != release["source_result"]["sha256"]
            or report.get("capacity") != release["capacity"]
            or pool.get("source_result_sha256") != release["source_result"]["sha256"]
            or pool.get("source_verification_sha256")
            != release["source_verification"]["sha256"]
        ):
            raise ValueError(f"{name}: complete defense identity or replay binding differs")
        rows.append(
            {
                "name": name,
                "capacity": release["capacity"]["total"],
                "targets": list(target_family(24, release["targets"])),
                "target_size_counts": dict(
                    sorted(Counter(mask.bit_count() for mask in release["targets"]).items())
                ),
                "source_cells": release["problem"]["cells"],
                "release_file": str(release_path.relative_to(ROOT)),
                "release_sha256": digest(release_raw),
                "pool_file": str(pool_path.relative_to(ROOT)),
                "pool_sha256": digest(pool_raw),
                "certificate_semantic_sha256": semantic_sha256(certificate),
                "checked_states": certificate["checked_states"],
                "prior_full_replay": report,
                "certificate": certificate,
            }
        )
    return rows


def load_paired_rows() -> tuple[list[dict], dict]:
    rows = []
    source = {}
    for path, expected in SCREEN_HASHES.items():
        data, raw = read_json(path)
        if digest(raw) != expected:
            raise ValueError(f"paired screen bytes changed: {path}")
        selected = [
            row for row in data["rows"] if row["skeleton"]["status"] == "pair_skeleton_sat"
        ]
        rows.extend(selected)
        source[str(path.relative_to(ROOT))] = {
            "sha256": expected,
            "rows": len(data["rows"]),
            "skeleton_sat": len(selected),
        }
    if len(rows) != 324:
        raise ValueError("expected exactly 324 paired skeleton-SAT directions")
    return rows, source


def real_lines(row: dict) -> tuple[tuple[int, ...], ...]:
    tiling = TranslationTiling(
        tuple(map(tuple, row["paired_cells"])), tuple(row["paired_lattice"])
    )
    raw = tiling.intersection_classes(7)
    if len(raw) != 96 or any(kind != 0 for line in raw for kind, _ in line):
        raise ValueError("paired geometry does not have 96 one-kind rooted G7 lines")
    return tuple(tuple(mask for _, mask in line) for line in raw)


def covers(lines: tuple[tuple[int, ...], ...], targets: tuple[int, ...]) -> bool:
    return all(
        any(target & mask == target for mask in line for target in targets)
        for line in lines
    )


def physical_d4_screen(rows: list[dict], families: list[dict]) -> dict:
    attempts = isomorphisms = full_covers = 0
    witnesses = []
    for family_index, family in enumerate(families):
        for row_index, row in enumerate(rows):
            lines = None
            for matrix in D4:
                attempts += 1
                record = d4_mapping(family["source_cells"], row["paired_cells"], matrix)
                if record is None:
                    continue
                isomorphisms += 1
                if lines is None:
                    lines = real_lines(row)
                moved = map_targets(24, family["targets"], record["permutation"])
                if covers(lines, moved):
                    full_covers += 1
                    witnesses.append(
                        {
                            "family_index": family_index,
                            "row_index": row_index,
                            "coordinate_map": record,
                        }
                    )
    return {
        "attempted_d4_maps": attempts,
        "exact_coordinate_isomorphisms": isomorphisms,
        "full_cover_witnesses": full_covers,
        "witnesses": witnesses,
    }


def static_pairing_status(lines: tuple[tuple[int, ...], ...]) -> dict:
    edges = {
        (left, right): z3.Bool(f"edge_{left}_{right}")
        for left in range(24)
        for right in range(left + 1, 24)
    }
    solver = z3.Solver()
    solver.set(random_seed=0)
    for vertex in range(24):
        solver.add(z3.PbEq([(var, 1) for edge, var in edges.items() if vertex in edge], 1))
    for line in sorted(set(lines)):
        solver.add(
            z3.Or(
                *[
                    var
                    for (left, right), var in edges.items()
                    if any(mask >> left & 1 and mask >> right & 1 for mask in line)
                ]
            )
        )
    verdict = solver.check()
    if verdict == z3.unsat:
        return {"status": "unsat", "pairs": None}
    if verdict != z3.sat:
        raise ValueError(f"unexpected exact matching verdict: {verdict}")
    return {
        "status": "sat",
        "pairs": [list(edge) for edge, var in edges.items() if z3.is_true(solver.model()[var])],
    }


def arbitrary_transport_status(
    lines: tuple[tuple[int, ...], ...], families: list[dict], timeout_ms: int
) -> dict:
    """Find one family and exact old-to-new label bijection, or screen the group."""
    unique_lines = tuple(sorted(set(lines)))
    mapping = [[z3.Bool(f"map_{old}_{new}") for new in range(24)] for old in range(24)]
    selected = [z3.Bool(f"family_{index}") for index in range(len(families))]
    solver = z3.Solver()
    solver.set(random_seed=0, timeout=timeout_ms)
    solver.add(z3.PbEq([(var, 1) for var in selected], 1))
    for old in range(24):
        solver.add(z3.PbEq([(mapping[old][new], 1) for new in range(24)], 1))
    for new in range(24):
        solver.add(z3.PbEq([(mapping[old][new], 1) for old in range(24)], 1))
    unique_targets = tuple(sorted({mask for family in families for mask in family["targets"]}))
    target_data = {mask: (bits(mask), mask.bit_count()) for mask in unique_targets}
    placements = {}
    for line_index, line in enumerate(unique_lines):
        for target in unique_targets:
            source, size = target_data[target]
            choices = []
            for part_index, mask in enumerate(line):
                destination = bits(mask)
                if size > len(destination):
                    continue
                placed = z3.Bool(f"placed_{line_index}_{target}_{part_index}")
                choices.append(placed)
                for old in source:
                    solver.add(
                        z3.Or(
                            z3.Not(placed),
                            *[mapping[old][new] for new in destination],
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
        return {
            "status": str(verdict),
            "seconds": seconds,
            "family_index": None,
            "permutation": None,
        }
    model = solver.model()
    family_index = next(
        index for index, variable in enumerate(selected) if z3.is_true(model[variable])
    )
    permutation = [
        next(new for new in range(24) if z3.is_true(model[mapping[old][new]]))
        for old in range(24)
    ]
    moved = map_targets(24, families[family_index]["targets"], permutation)
    if not covers(lines, moved):
        raise ValueError("SAT model does not cover the rebuilt rooted lines")
    return {
        "status": "sat",
        "seconds": seconds,
        "family_index": family_index,
        "permutation": permutation,
    }


def replay_positive(row: dict, family: dict, permutation: list[int]) -> dict:
    """Freshly replay the source proof and independently validate the 96-line cover."""
    lines = real_lines(row)
    transport = make_transport(24, family["certificate"], permutation)
    moved = tuple(transport["targets"])
    proof = verify_transport(24, moved, transport, family["certificate"])
    wrapper = {
        "targets": list(moved),
        "components": [
            {"cells": list(permutation), "certificate": family["certificate"]}
        ],
        "checked_states": family["certificate"]["checked_states"],
    }
    wrapper_states = verify_defense(24, wrapper)
    covered = [
        index
        for index, line in enumerate(lines)
        if any(target & mask == target for mask in line for target in moved)
    ]
    if len(covered) != 96 or wrapper_states != proof["source_proof_replayed_states"]:
        raise ValueError("fresh replay or complete rooted-line coverage failed")
    return {
        "transport": transport,
        "transport_verification": proof,
        "ordinary_component_wrapper": wrapper,
        "ordinary_component_wrapper_replayed_states": wrapper_states,
        "rooted_g7_lines": 96,
        "covered_rooted_g7_lines": covered,
    }


def row_identity(index: int, row: dict) -> dict:
    return {
        "row_index": index,
        "shape_class": row["shape_class"],
        "source_lattice": row["source_lattice"],
        "pairing": row.get("pair_axis", row.get("pair_subgroup")),
        "paired_cells": row["paired_cells"],
        "paired_lattice": row["paired_lattice"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--timeout-ms", type=int, default=5_000)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=324)
    args = parser.parse_args()
    if (
        args.output.exists()
        or not 1 <= args.timeout_ms <= 600_000
        or not 0 <= args.start < args.stop <= 324
    ):
        parser.error("a new output, bounded timeout, and valid half-open row range are required")
    args.output.mkdir(parents=True)
    started = monotonic()
    families = load_high_families()
    rows, screen_sources = load_paired_rows()
    physical = physical_d4_screen(rows, families)
    results = []
    counts = Counter()
    matching_counts = Counter()
    positive_files = []
    for index in range(args.start, args.stop):
        row = rows[index]
        lines = real_lines(row)
        matching = static_pairing_status(lines)
        matching_counts[matching["status"]] += 1
        result = arbitrary_transport_status(lines, families, args.timeout_ms)
        counts[result["status"]] += 1
        record = {**row_identity(index, row), "static_pairing": matching, "transport": result}
        if result["status"] == "sat":
            family = families[result["family_index"]]
            positive = replay_positive(row, family, result["permutation"])
            name = f"positive-row-{index:03d}.json"
            write_record(
                args.output / name,
                {
                    "schema": "connectplay-paired-safe-transport-positive-v1",
                    **row_identity(index, row),
                    "source_family": {
                        key: value for key, value in family.items() if key != "certificate"
                    },
                    **positive,
                },
            )
            positive_files.append(name)
        results.append(record)
        if (index - args.start + 1) % 10 == 0:
            print(json.dumps({"completed": index - args.start + 1, "counts": counts}), flush=True)
    output = {
        "schema": "connectplay-paired-safe-transport-screen-v1",
        "scope": "seven canonical capacity-90-or-higher safe families on paired skeleton-SAT rows",
        "screen_sources": screen_sources,
        "total_paired_skeleton_sat_rows": 324,
        "range": [args.start, args.stop],
        "families": [
            {key: value for key, value in family.items() if key != "certificate"}
            for family in families
        ],
        "physical_d4": physical,
        "static_pairing_counts": dict(sorted(matching_counts.items())),
        "arbitrary_transport_counts": dict(sorted(counts.items())),
        "timeout_ms_per_row_for_combined_seven_family_query": args.timeout_ms,
        "rows": results,
        "positive_files": positive_files,
        "seconds": monotonic() - started,
        "unsat_means_all_seven_families_are_excluded_for_that_row": True,
        "unknown_has_no_negative_meaning": True,
        "no_claim_about_other_safe_target_families": True,
        "source_files": {
            str(Path(__file__).relative_to(ROOT)): digest(Path(__file__).read_bytes()),
            "src/connectplay/label_transport.py": digest(
                (ROOT / "src/connectplay/label_transport.py").read_bytes()
            ),
            "tools/screen_paired_tile_defenses.py": digest(
                (ROOT / "tools/screen_paired_tile_defenses.py").read_bytes()
            ),
        },
    }
    write_record(args.output / "screen.json", output)
    print(
        json.dumps(
            {
                "range": output["range"],
                "physical_d4": physical,
                "static_pairing_counts": output["static_pairing_counts"],
                "arbitrary_transport_counts": output["arbitrary_transport_counts"],
                "positive_files": positive_files,
                "seconds": output["seconds"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
