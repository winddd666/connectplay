"""Screen all index-four unions of prioritized twelve-cell lattice tiles.

Every index-four subgroup of the abstract source-tile lattice Z^2 has an HNF
basis (A,0),(B,C), where A*C=4 and 0<=B<A.  These seven subgroups give
48-cell translation domains.  This exploratory screen uses only coverage and
the elementary shared-cell pair attack, so SAT is inconclusive.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.screen_paired_tile_defenses import (
    TranslationTiling,
    residue,
    solve_skeleton,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROOFS = (
    ROOT / "certificates/defense-lattice-one-site-marginal-v1/proofs-v1"
)
INDEX_FOUR_HNFS = tuple(
    (horizontal, skew, 4 // horizontal)
    for horizontal in (1, 2, 4)
    for skew in range(horizontal)
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def four_tile_tiling(cells, lattice, abstract_hnf):
    """Build one 48-cell domain and its physical index-four HNF lattice."""
    cells = tuple(tuple(point) for point in cells)
    lattice = tuple(lattice)
    abstract_hnf = tuple(abstract_hnf)
    a, b, c = lattice
    horizontal, skew, vertical = abstract_hnf
    if (
        abstract_hnf not in INDEX_FOUR_HNFS
        or len(cells) != 12
        or a * c != 12
        or len({residue(point, lattice) for point in cells}) != 12
    ):
        raise ValueError("invalid four-tile source")

    merged = tuple(
        sorted(
            {
                (x + tile_x * a + tile_y * b, y + tile_y * c)
                for x, y in cells
                for tile_x in range(horizontal)
                for tile_y in range(vertical)
            }
        )
    )
    physical_lattice = (
        horizontal * a,
        (skew * a + vertical * b) % (horizontal * a),
        vertical * c,
    )
    tiling = TranslationTiling(merged, physical_lattice)
    if tiling.size != 48:
        raise ValueError("four source-tile representatives overlap")
    return tiling


def screen_case(task):
    case, proof_root_text = task
    proof_root = Path(proof_root_text)
    proof, proof_sha = read_record(
        proof_root / case["proof_file"], case["proof_file_sha256"]
    )
    if (
        proof.get("status") != "marginal_feasible"
        or proof.get("shape_class") != case["shape_class"]
        or proof.get("cells") != case["cells"]
        or proof.get("lattice") != case["lattice"]
    ):
        raise ValueError("marginal survivor proof binding differs")

    rows = []
    for abstract_hnf in INDEX_FOUR_HNFS:
        tiling = four_tile_tiling(case["cells"], case["lattice"], abstract_hnf)
        lines = tiling.intersection_classes(7)
        if len(lines) != 192:
            raise ValueError("four-tile domain did not produce 192 rooted lines")
        singleton_lines = sum(not line for line in lines)
        solved = (
            {
                "status": "geometric_singletons",
                "unique_line_classes": len(set(lines)),
                "target_variables": len({item for line in lines for item in line}),
                "pair_attack_clauses": 0,
                "unsat_core": [],
                "model_targets": None,
            }
            if singleton_lines
            else solve_skeleton(lines)
        )
        rows.append(
            {
                "shape_class": case["shape_class"],
                "source_cells": case["cells"],
                "source_lattice": case["lattice"],
                "abstract_index_four_hnf": list(abstract_hnf),
                "four_tile_cells": [list(point) for point in tiling.cells],
                "four_tile_lattice": list(tiling.lattice),
                "transversal_residues": len(
                    {residue(point, tiling.lattice) for point in tiling.cells}
                ),
                "marginal_proof_file": case["proof_file"],
                "marginal_proof_file_sha256": proof_sha,
                "geometry": {
                    "raw_rooted_line_orbits": len(lines),
                    "unique_protectable_line_classes": len(set(lines)),
                    "singleton_only_rooted_lines": singleton_lines,
                    "local_masks": len({item[1] for line in lines for item in line}),
                },
                "skeleton": solved,
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--proofs", type=Path, default=DEFAULT_PROOFS)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new output and one to sixteen workers are required")

    proof_root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(proof_root / "manifest.json")
    cases = [case for case in manifest["cases"] if case["status"] == "marginal_feasible"]
    if (
        manifest.get("schema")
        != "connectplay-lattice-one-site-marginal-manifest-v1"
        or manifest.get("witness_counts", {}).get("marginal_feasible") != 226
        or manifest.get("shape_counts", {}).get("marginal_survivor") != 143
        or len(cases) != 226
        or len(INDEX_FOUR_HNFS) != 7
    ):
        raise ValueError("four-tile prioritized scope differs")

    rows = []
    tasks = [(case, str(proof_root)) for case in cases]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for completed, group in enumerate(
            executor.map(screen_case, tasks, chunksize=1), 1
        ):
            rows.extend(group)
            if completed % 25 == 0:
                print(json.dumps({"completed_source_witnesses": completed}), flush=True)
    rows.sort(
        key=lambda row: (
            row["shape_class"],
            row["source_lattice"],
            row["abstract_index_four_hnf"],
        )
    )
    statuses = Counter(row["skeleton"]["status"] for row in rows)
    sat_rows = [row for row in rows if row["skeleton"]["status"] == "pair_skeleton_sat"]
    ranked = sorted(
        sat_rows,
        key=lambda row: (
            len(row["skeleton"]["model_targets"]),
            row["skeleton"]["target_variables"],
            -row["geometry"]["unique_protectable_line_classes"],
            row["shape_class"],
            row["source_lattice"],
            row["abstract_index_four_hnf"],
        ),
    )
    report = {
        "schema": "connectplay-four-tile-defense-screen-v1",
        "scope": "all seven index-four source-tile subgroups for the 226 "
        "prioritized one-site marginal survivors",
        "scope_boundary": "This prioritization is not an exhaustive screen of all "
        "index-12 source shapes once four tiles may respond jointly.",
        "index_four_abstract_hnfs": [list(row) for row in INDEX_FOUR_HNFS],
        "source_witnesses": len(cases),
        "four_tile_witnesses": len(rows),
        "source_shape_classes": len({case["shape_class"] for case in cases}),
        "status_counts": dict(sorted(statuses.items())),
        "subgroup_status_counts": {
            "-".join(map(str, abstract_hnf)): dict(
                sorted(
                    Counter(
                        row["skeleton"]["status"]
                        for row in rows
                        if tuple(row["abstract_index_four_hnf"]) == abstract_hnf
                    ).items()
                )
            )
            for abstract_hnf in INDEX_FOUR_HNFS
        },
        "all_transversals_verified": all(
            row["transversal_residues"] == 48 for row in rows
        ),
        "all_rooted_line_counts_verified": all(
            row["geometry"]["raw_rooted_line_orbits"] == 192 for row in rows
        ),
        "marginal_manifest": str((proof_root / "manifest.json").relative_to(ROOT)),
        "marginal_manifest_sha256": manifest_sha,
        "ranking": [
            {
                "rank": rank,
                "shape_class": row["shape_class"],
                "source_lattice": row["source_lattice"],
                "abstract_index_four_hnf": row["abstract_index_four_hnf"],
                "model_targets": len(row["skeleton"]["model_targets"]),
                "target_variables": row["skeleton"]["target_variables"],
                "unique_line_classes": row["skeleton"]["unique_line_classes"],
            }
            for rank, row in enumerate(ranked, 1)
        ],
        "rows": rows,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "Skeleton SAT is only coverage plus elementary pair attacks, "
        "not a locally safe 48-cell defense.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report_sha = write_record(args.output, report)
    print(
        json.dumps(
            {
                "four_tile_witnesses": len(rows),
                "status_counts": dict(sorted(statuses.items())),
                "report_sha256": report_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
