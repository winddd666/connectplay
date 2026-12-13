"""Independently rebuild and cold-audit the index-four four-tile screen."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCREEN = (
    ROOT
    / "certificates/defense-four-tile-defense-v1/exploratory-screen-v1/screen.json"
)
DEFAULT_PROOFS = (
    ROOT / "certificates/defense-lattice-one-site-marginal-v1/proofs-v1"
)
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def residue(point, lattice):
    x, y = point
    a, b, c = lattice
    n = y // c
    return (x - b * n) % a, y % c


def enumerate_index_four_hnfs():
    """Enumerate HNF bases (A,0),(B,C) of determinant four."""
    return tuple(
        (horizontal, skew, vertical)
        for horizontal in range(1, 5)
        for vertical in range(1, 5)
        if horizontal * vertical == 4
        for skew in range(horizontal)
    )


@dataclass(frozen=True)
class AuditTiling:
    cells: tuple[tuple[int, int], ...]
    lattice: tuple[int, int, int]

    def locate(self, point):
        representatives = {
            residue(cell, self.lattice): (index, cell)
            for index, cell in enumerate(self.cells)
        }
        index, cell = representatives[residue(point, self.lattice)]
        a, b, c = self.lattice
        dy = point[1] - cell[1]
        if dy % c:
            raise ValueError("four-tile audit owner has nonintegral y coordinate")
        tile_y = dy // c
        dx = point[0] - cell[0] - b * tile_y
        if dx % a:
            raise ValueError("four-tile audit owner has nonintegral x coordinate")
        tile_x = dx // a
        if (
            cell[0] + a * tile_x + b * tile_y,
            cell[1] + c * tile_y,
        ) != point:
            raise ValueError("four-tile audit owner reconstruction differs")
        return (tile_x, tile_y), index

    def intersection_classes(self, k):
        lines = []
        for start, direction in product(self.cells, DIRECTIONS):
            parts = {}
            for offset in range(k):
                point = (
                    start[0] + offset * direction[0],
                    start[1] + offset * direction[1],
                )
                tile, index = self.locate(point)
                parts[tile] = parts.get(tile, 0) | 1 << index
            lines.append(
                tuple(
                    sorted(
                        {
                            (0, mask)
                            for mask in parts.values()
                            if mask.bit_count() >= 2
                        }
                    )
                )
            )
        return lines


def rebuild(row):
    cells = tuple(tuple(point) for point in row["source_cells"])
    source_lattice = tuple(row["source_lattice"])
    abstract_hnf = tuple(row["abstract_index_four_hnf"])
    a, b, c = source_lattice
    horizontal, skew, vertical = abstract_hnf
    if (
        abstract_hnf not in enumerate_index_four_hnfs()
        or len(cells) != 12
        or a * c != 12
        or len({residue(cell, source_lattice) for cell in cells}) != 12
    ):
        raise ValueError("invalid audited four-tile source")
    merged = tuple(
        sorted(
            (
                x + tile_x * a + tile_y * b,
                y + tile_y * c,
            )
            for x, y in cells
            for tile_x in range(horizontal)
            for tile_y in range(vertical)
        )
    )
    physical_lattice = (
        horizontal * a,
        (skew * a + vertical * b) % (horizontal * a),
        vertical * c,
    )
    representatives = {residue(cell, physical_lattice) for cell in merged}
    if (
        len(merged) != 48
        or len(set(merged)) != 48
        or len(representatives) != 48
        or physical_lattice[0] * physical_lattice[2] != 48
        or row["four_tile_cells"] != [list(point) for point in merged]
        or row["four_tile_lattice"] != list(physical_lattice)
        or row["transversal_residues"] != 48
    ):
        raise ValueError("stored four-tile geometry differs")
    tiling = AuditTiling(merged, physical_lattice)
    lines = tiling.intersection_classes(7)
    if len(lines) != 192:
        raise ValueError("four-tile audit did not reconstruct 192 rooted lines")
    return tiling, lines


def audit_skeleton(row, lines):
    unique_lines = tuple(sorted(set(lines)))
    pool = tuple(sorted({item for line in unique_lines for item in line}))
    variables = {item: z3.Bool(f"x_{item[0]}_{item[1]}") for item in pool}
    formulas = {
        f"L{index}": z3.Or([variables[item] for item in line])
        for index, line in enumerate(unique_lines)
    }
    pair_index = 0
    pairs = [item for item in pool if item[1].bit_count() == 2]
    for left, right in combinations(pairs, 2):
        if left[0] == right[0] and left[1] & right[1]:
            formulas[f"P{pair_index}"] = z3.Or(
                z3.Not(variables[left]), z3.Not(variables[right])
            )
            pair_index += 1

    stored = row["skeleton"]
    geometry = row["geometry"]
    singleton_lines = sum(not line for line in lines)
    if (
        geometry["raw_rooted_line_orbits"] != 192
        or geometry["unique_protectable_line_classes"] != len(unique_lines)
        or geometry["singleton_only_rooted_lines"] != singleton_lines
        or geometry["local_masks"] != len({mask for _, mask in pool})
        or stored["unique_line_classes"] != len(unique_lines)
        or stored["target_variables"] != len(pool)
        or stored["pair_attack_clauses"] != pair_index
        or singleton_lines
    ):
        raise ValueError("stored four-tile skeleton counts differ")

    solver = z3.Solver()
    solver.add(list(formulas.values()))
    verdict = solver.check()
    if stored["status"] == "pair_skeleton_unsat":
        core = stored["unsat_core"]
        if (
            verdict != z3.unsat
            or not core
            or stored["model_targets"] is not None
            or any(label not in formulas for label in core)
        ):
            raise ValueError("stored four-tile UNSAT status differs")
        core_solver = z3.Solver()
        core_solver.add([formulas[label] for label in core])
        if core_solver.check() != z3.unsat:
            raise ValueError("stored four-tile UNSAT core is satisfiable")
        return {
            "status": stored["status"],
            "core_clauses": len(core),
            "model_targets": 0,
            "pair_attack_clauses": pair_index,
            "unique_line_classes": len(unique_lines),
        }
    if stored["status"] != "pair_skeleton_sat" or verdict != z3.sat:
        raise ValueError("stored four-tile SAT status differs")
    selected = {(0, target) for target in stored["model_targets"]}
    model_sizes = dict(
        sorted(Counter(target.bit_count() for _, target in selected).items())
    )
    stored_sizes = {int(key): value for key, value in stored["model_target_sizes"].items()}
    if (
        stored["unsat_core"] is not None
        or not selected <= set(pool)
        or not all(any(item in selected for item in line) for line in unique_lines)
        or any(
            left in selected and right in selected
            for left, right in combinations(pairs, 2)
            if left[0] == right[0] and left[1] & right[1]
        )
        or model_sizes != stored_sizes
    ):
        raise ValueError("stored four-tile SAT model violates a clause")
    return {
        "status": stored["status"],
        "core_clauses": 0,
        "model_targets": len(selected),
        "pair_attack_clauses": pair_index,
        "unique_line_classes": len(unique_lines),
    }


def audit_row(row):
    _, lines = rebuild(row)
    checked = audit_skeleton(row, lines)
    return {
        "key": [
            row["shape_class"],
            row["source_lattice"],
            row["abstract_index_four_hnf"],
        ],
        "abstract_index_four_hnf": row["abstract_index_four_hnf"],
        **checked,
    }


def ranking(rows):
    sat = [row for row in rows if row["skeleton"]["status"] == "pair_skeleton_sat"]
    return sorted(
        sat,
        key=lambda row: (
            len(row["skeleton"]["model_targets"]),
            row["skeleton"]["target_variables"],
            -row["geometry"]["unique_protectable_line_classes"],
            row["shape_class"],
            row["source_lattice"],
            row["abstract_index_four_hnf"],
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", type=Path, default=DEFAULT_SCREEN)
    parser.add_argument("--proofs", type=Path, default=DEFAULT_PROOFS)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("new output and one to sixteen audit workers required")

    screen_path = args.screen.resolve(strict=True)
    screen, screen_sha = read_record(screen_path)
    proof_root = args.proofs.resolve(strict=True)
    proof_manifest, proof_manifest_sha = read_record(proof_root / "manifest.json")
    hnfs = enumerate_index_four_hnfs()
    if (
        screen.get("schema") != "connectplay-four-tile-defense-screen-v1"
        or screen.get("source_witnesses") != 226
        or screen.get("four_tile_witnesses") != 1582
        or screen.get("source_shape_classes") != 143
        or screen.get("index_four_abstract_hnfs") != [list(item) for item in hnfs]
        or proof_manifest.get("schema")
        != "connectplay-lattice-one-site-marginal-manifest-v1"
        or screen.get("marginal_manifest_sha256") != proof_manifest_sha
        or screen.get("current_tool_sha256")
        != digest(ROOT / "tools/screen_four_tile_defenses.py")
    ):
        raise ValueError("four-tile screen scope differs")
    rows = {
        (
            row["shape_class"],
            tuple(row["source_lattice"]),
            tuple(row["abstract_index_four_hnf"]),
        ): row
        for row in screen["rows"]
    }
    if len(rows) != 1582:
        raise ValueError("four-tile screen contains duplicate rows")
    proof_cases = {
        (case["shape_class"], tuple(case["lattice"])): case
        for case in proof_manifest["cases"]
        if case["status"] == "marginal_feasible"
    }
    source_keys = {(key[0], key[1]) for key in rows}
    if (
        len(proof_cases) != 226
        or source_keys != set(proof_cases)
        or set(rows)
        != {(shape, lattice, hnf) for shape, lattice in source_keys for hnf in hnfs}
    ):
        raise ValueError("four-tile source-by-subgroup Cartesian scope differs")
    for source_key in sorted(source_keys):
        case = proof_cases[source_key]
        proof, proof_sha = read_record(
            proof_root / case["proof_file"], case["proof_file_sha256"]
        )
        example = rows[(*source_key, hnfs[0])]
        if (
            proof.get("status") != "marginal_feasible"
            or proof.get("shape_class") != source_key[0]
            or proof.get("cells") != example["source_cells"]
            or proof.get("lattice") != example["source_lattice"]
            or any(
                row["source_cells"] != example["source_cells"]
                or row["marginal_proof_file"] != case["proof_file"]
                or row["marginal_proof_file_sha256"] != proof_sha
                for row in (rows[(*source_key, hnf)] for hnf in hnfs)
            )
        ):
            raise ValueError("four-tile marginal proof binding differs")

    audited = []
    ordered_rows = [rows[key] for key in sorted(rows)]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, checked in enumerate(
            executor.map(audit_row, ordered_rows, chunksize=1), 1
        ):
            audited.append(checked)
            if index % 100 == 0:
                print(json.dumps({"audited_rows": index}), flush=True)
    statuses = Counter(row["status"] for row in audited)
    subgroup_statuses = {
        "-".join(map(str, hnf)): dict(
            sorted(
                Counter(
                    row["status"]
                    for row in audited
                    if row["abstract_index_four_hnf"] == list(hnf)
                ).items()
            )
        )
        for hnf in hnfs
    }
    if (
        dict(sorted(statuses.items())) != screen["status_counts"]
        or subgroup_statuses != screen["subgroup_status_counts"]
        or not screen.get("all_transversals_verified")
        or not screen.get("all_rooted_line_counts_verified")
    ):
        raise ValueError("four-tile audited status totals differ")

    ranked_rows = ranking(list(rows.values()))
    if len(ranked_rows) != len(screen["ranking"]):
        raise ValueError("four-tile SAT ranking length differs")
    for rank, (row, stored) in enumerate(
        zip(ranked_rows, screen["ranking"], strict=True), 1
    ):
        if stored != {
            "rank": rank,
            "shape_class": row["shape_class"],
            "source_lattice": row["source_lattice"],
            "abstract_index_four_hnf": row["abstract_index_four_hnf"],
            "model_targets": len(row["skeleton"]["model_targets"]),
            "target_variables": row["skeleton"]["target_variables"],
            "unique_line_classes": row["skeleton"]["unique_line_classes"],
        }:
            raise ValueError("four-tile SAT ranking differs")

    report = {
        "schema": "connectplay-four-tile-defense-audit-v1",
        "verified": True,
        "failures": 0,
        "errors": 0,
        "screen": str(screen_path.relative_to(ROOT)),
        "screen_sha256": screen_sha,
        "screen_tool_sha256": screen["current_tool_sha256"],
        "marginal_manifest_sha256": proof_manifest_sha,
        "index_four_abstract_hnfs": [list(item) for item in hnfs],
        "source_witnesses": len(source_keys),
        "four_tile_witnesses": len(audited),
        "source_shape_classes": len({key[0] for key in source_keys}),
        "status_counts": dict(sorted(statuses.items())),
        "subgroup_status_counts": subgroup_statuses,
        "rebuilt_48_cell_transversals": len(audited),
        "rebuilt_rooted_lines": 192 * len(audited),
        "replayed_unsat_cores": statuses["pair_skeleton_unsat"],
        "replayed_unsat_core_clauses": sum(
            row["core_clauses"] for row in audited
        ),
        "replayed_sat_models": statuses["pair_skeleton_sat"],
        "replayed_sat_model_targets": sum(
            row["model_targets"] for row in audited
        ),
        "reconstructed_pair_attack_clauses": sum(
            row["pair_attack_clauses"] for row in audited
        ),
        "sat_ranking_rows_verified": len(ranked_rows),
        "core_files_unchanged": digest(screen_path) == screen_sha,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "The screen is a prioritized necessary-condition screen; "
        "SAT rows are not locally safe 48-cell defenses.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report_sha = write_record(args.output, report)
    print(
        json.dumps(
            {
                "status_counts": report["status_counts"],
                "four_tile_witnesses": len(audited),
                "audit_sha256": report_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
