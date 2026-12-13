"""Independently audit the index-three triple-tile screen and exact probes."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path

import z3

from connectplay.block_search import CoverProblem
from connectplay.immutable_records import read_record, write_record
from connectplay.wide_residual import replay_wide_residual

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROOFS = (
    ROOT / "certificates/defense-lattice-one-site-marginal-v1/proofs-v1"
)
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
SUBGROUPS = {
    (1, 0): "m-mod3",
    (0, 1): "n-mod3",
    (1, 1): "m+n-mod3",
    (1, 2): "m+2n-mod3",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def residue(point, lattice):
    x, y = point
    a, b, c = lattice
    n = y // c
    return (x - b * n) % a, y % c


@dataclass(frozen=True)
class AuditTiling:
    cells: tuple[tuple[int, int], ...]
    lattice: tuple[int, int, int]
    kind_period: tuple[int, int] = (1, 1)

    @property
    def size(self):
        return len(self.cells)

    @classmethod
    def from_dict(cls, data):
        if set(data) != {"cells", "lattice", "kind_period"}:
            raise ValueError("audited triple tiling fields differ")
        return cls(
            tuple(tuple(point) for point in data["cells"]),
            tuple(data["lattice"]),
            tuple(data["kind_period"]),
        )

    def locate(self, point):
        representatives = {
            residue(cell, self.lattice): (index, cell)
            for index, cell in enumerate(self.cells)
        }
        index, cell = representatives[residue(point, self.lattice)]
        a, b, c = self.lattice
        dy = point[1] - cell[1]
        if dy % c:
            raise ValueError("audit owner has nonintegral second coordinate")
        n = dy // c
        dx = point[0] - cell[0] - b * n
        if dx % a:
            raise ValueError("audit owner has nonintegral first coordinate")
        m = dx // a
        if (cell[0] + a * m + b * n, cell[1] + c * n) != point:
            raise ValueError("audit owner reconstruction differs")
        return (m, n), 0, index

    def intersection_classes(self, k):
        lines = []
        for start, direction in product(self.cells, DIRECTIONS):
            parts = {}
            for offset in range(k):
                point = (
                    start[0] + offset * direction[0],
                    start[1] + offset * direction[1],
                )
                tile, kind, index = self.locate(point)
                parts[tile, kind] = parts.get((tile, kind), 0) | 1 << index
            lines.append(
                tuple(
                    sorted(
                        {
                            (kind, mask)
                            for (_, kind), mask in parts.items()
                            if mask.bit_count() >= 2
                        }
                    )
                )
            )
        return lines


def rebuild(row):
    cells = tuple(tuple(point) for point in row["source_cells"])
    source_lattice = tuple(row["source_lattice"])
    kernel = tuple(row["triple_subgroup_mod3_kernel"])
    a, b, c = source_lattice
    if (
        kernel not in SUBGROUPS
        or a * c != 12
        or len(cells) != 12
        or len({residue(cell, source_lattice) for cell in cells}) != 12
    ):
        raise ValueError("invalid audited triple source tiling")

    if kernel == (0, 1):
        shift = (b, c)
        triple_lattice = (a, (3 * b) % a, 3 * c)
    else:
        shift = (a, 0)
        second = {
            (1, 0): b,
            (1, 1): 2 * a + b,
            (1, 2): a + b,
        }[kernel]
        triple_lattice = (3 * a, second, c)
    triple = tuple(
        sorted(
            {
                (x + multiple * shift[0], y + multiple * shift[1])
                for x, y in cells
                for multiple in range(3)
            }
        )
    )
    representatives = {residue(cell, triple_lattice) for cell in triple}
    if (
        len(triple) != 36
        or len(representatives) != 36
        or triple_lattice[0] * triple_lattice[2] != 36
        or row["triple_subgroup"] != SUBGROUPS[kernel]
        or row["coset_shift_physical"] != list(shift)
        or row["triple_cells"] != [list(point) for point in triple]
        or row["triple_lattice"] != list(triple_lattice)
        or row["transversal_residues"] != 36
    ):
        raise ValueError("stored triple geometry differs")
    tiling = AuditTiling(triple, triple_lattice)
    lines = tiling.intersection_classes(7)
    if len(lines) != 144:
        raise ValueError("triple tiling does not have 144 rooted lines")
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
        if left[1] & right[1]:
            formulas[f"P{pair_index}"] = z3.Or(
                z3.Not(variables[left]), z3.Not(variables[right])
            )
            pair_index += 1

    stored = row["skeleton"]
    geometry = row["geometry"]
    if (
        geometry["raw_rooted_line_orbits"] != 144
        or geometry["unique_protectable_line_classes"] != len(unique_lines)
        or geometry["singleton_only_rooted_lines"] != sum(not line for line in lines)
        or geometry["local_masks"] != len({mask for _, mask in pool})
        or stored["unique_line_classes"] != len(unique_lines)
        or stored["target_variables"] != len(pool)
        or stored["pair_attack_clauses"] != pair_index
    ):
        raise ValueError("stored triple skeleton counts differ")
    solver = z3.Solver()
    solver.add(list(formulas.values()))
    verdict = solver.check()
    if stored["status"] == "pair_skeleton_unsat":
        core = stored["unsat_core"]
        if verdict != z3.unsat or not core or any(label not in formulas for label in core):
            raise ValueError("stored triple skeleton UNSAT status differs")
        core_solver = z3.Solver()
        core_solver.add([formulas[label] for label in core])
        if core_solver.check() != z3.unsat:
            raise ValueError("stored triple skeleton core is satisfiable")
        return len(core)
    if stored["status"] != "pair_skeleton_sat" or verdict != z3.sat:
        raise ValueError("stored triple skeleton SAT status differs")
    selected = {(0, target) for target in stored["model_targets"]}
    if (
        not selected <= set(pool)
        or not all(any(item in selected for item in line) for line in unique_lines)
        or any(
            left in selected and right in selected
            for left, right in combinations(pairs, 2)
            if left[1] & right[1]
        )
    ):
        raise ValueError("stored triple skeleton model violates a clause")
    return 0


def audit_probe(result, screen_row):
    if (
        result.get("schema") != "connectplay-triple-tile-defense-probe-v1"
        or result["screen_row"] != screen_row
        or result["shape_class"] != screen_row["shape_class"]
        or result["source_lattice"] != screen_row["source_lattice"]
        or result["triple_subgroup_mod3_kernel"]
        != screen_row["triple_subgroup_mod3_kernel"]
        or result["verification"].get("verified") is not True
    ):
        raise ValueError("triple probe source binding differs")
    tiling, lines = rebuild(screen_row)
    search = result["search"]
    if (
        AuditTiling.from_dict(search["tiling"]) != tiling
        or search["k"] != 7
        or search["line_classes"] != len(lines)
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
        raise ValueError("triple probe search geometry differs")
    problem = CoverProblem(tiling, 7, timeout_ms=30_000)
    attack_states = 0
    for core in search["cores"]:
        count = replay_wide_residual(
            36, core["targets"], core["attack"], defender=False
        )
        if (
            core.get("kind") != 0
            or core.get("kinds", [0]) != [0]
            or count != core["checked_states"]
        ):
            raise ValueError("triple probe attack replay differs")
        problem.exclude(0, core["targets"])
        attack_states += count
    status = search["status"]
    defense_states = 0
    if status.startswith("excluded_"):
        if problem.solver.check() != z3.unsat:
            raise ValueError("triple probe exclusion remains satisfiable")
    elif status == "candidate":
        certificates = search.get("certificates", [])
        if len(certificates) != 1:
            raise ValueError("triple probe candidate certificate count differs")
        certificate = certificates[0]
        defense_states = replay_wide_residual(
            36, certificate["targets"], certificate["defense"], defender=True
        )
        if defense_states != certificate["checked_states"]:
            raise ValueError("triple probe defense replay differs")
        selected = certificate["targets"]
        if not all(
            any(target & mask == target for _, mask in line for target in selected)
            for line in problem.lines
        ):
            raise ValueError("triple probe defense does not cover every rooted line")
    elif not status.startswith("unknown_"):
        raise ValueError("invalid triple probe status")
    return status, attack_states, defense_states


def rank_rows(rows):
    sat_rows = [row for row in rows.values() if row["skeleton"]["status"] == "pair_skeleton_sat"]
    return sorted(
        sat_rows,
        key=lambda row: (
            len(row["skeleton"]["model_targets"]),
            row["skeleton"]["target_variables"],
            -row["geometry"]["unique_protectable_line_classes"],
            row["shape_class"],
            row["source_lattice"],
            row["triple_subgroup_mod3_kernel"],
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", type=Path, required=True)
    parser.add_argument("--probes", type=Path, action="append", default=[])
    parser.add_argument("--proofs", type=Path, default=DEFAULT_PROOFS)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output is required")

    screen, screen_sha = read_record(args.screen)
    proof_root = args.proofs.resolve(strict=True)
    proof_manifest, proof_manifest_sha = read_record(proof_root / "manifest.json")
    if (
        screen.get("schema") != "connectplay-triple-tile-defense-screen-v1"
        or screen.get("source_witnesses") != 226
        or screen.get("triple_witnesses") != 904
        or screen.get("source_shape_classes") != 143
        or proof_manifest.get("schema")
        != "connectplay-lattice-one-site-marginal-manifest-v1"
        or screen.get("marginal_manifest_sha256") != proof_manifest_sha
    ):
        raise ValueError("triple audit scope differs")

    # Every nonzero row in F_3^2, modulo multiplication by 2, gives exactly
    # these four kernels.
    projective = set()
    for alpha, beta in product(range(3), repeat=2):
        if (alpha, beta) == (0, 0):
            continue
        row = (alpha, beta)
        doubled = (2 * alpha % 3, 2 * beta % 3)
        projective.add(min(row, doubled))
    if projective != set(SUBGROUPS):
        raise ValueError("index-three subgroup enumeration differs")

    rows = {
        (
            row["shape_class"],
            tuple(row["source_lattice"]),
            tuple(row["triple_subgroup_mod3_kernel"]),
        ): row
        for row in screen["rows"]
    }
    if len(rows) != 904:
        raise ValueError("triple screen contains duplicate rows")
    proof_cases = {
        (case["shape_class"], tuple(case["lattice"])): case
        for case in proof_manifest["cases"]
        if case["status"] == "marginal_feasible"
    }
    if len(proof_cases) != 226:
        raise ValueError("marginal proof source scope differs")

    statuses = Counter()
    subgroup_statuses = {name: Counter() for name in SUBGROUPS.values()}
    core_clauses = 0
    for key, row in rows.items():
        source_key = key[0], key[1]
        case = proof_cases[source_key]
        proof, proof_sha = read_record(
            proof_root / case["proof_file"], case["proof_file_sha256"]
        )
        if (
            proof.get("shape_class") != row["shape_class"]
            or proof.get("cells") != row["source_cells"]
            or proof.get("lattice") != row["source_lattice"]
            or row["marginal_proof_file"] != case["proof_file"]
            or row["marginal_proof_file_sha256"] != proof_sha
        ):
            raise ValueError("triple row marginal proof binding differs")
        _, lines = rebuild(row)
        core_clauses += audit_skeleton(row, lines)
        status = row["skeleton"]["status"]
        statuses[status] += 1
        subgroup_statuses[row["triple_subgroup"]][status] += 1
    if dict(sorted(statuses.items())) != screen["status_counts"] or {
        name: dict(sorted(counts.items())) for name, counts in subgroup_statuses.items()
    } != screen["subgroup_status_counts"]:
        raise ValueError("triple screen status totals differ")

    ranked = rank_rows(rows)
    expected_ranking = [
        {
            "rank": rank,
            "shape_class": row["shape_class"],
            "source_lattice": row["source_lattice"],
            "triple_subgroup": row["triple_subgroup"],
            "triple_subgroup_mod3_kernel": row["triple_subgroup_mod3_kernel"],
            "model_targets": len(row["skeleton"]["model_targets"]),
            "target_variables": row["skeleton"]["target_variables"],
            "unique_line_classes": row["skeleton"]["unique_line_classes"],
        }
        for rank, row in enumerate(ranked, 1)
    ]
    if expected_ranking != screen["ranking"]:
        raise ValueError("triple screen ranking differs")

    seen_ranks = set()
    probe_statuses = Counter()
    attack_states = 0
    defense_states = 0
    probe_manifests = {}
    for probe_path in args.probes:
        probe_root = probe_path.resolve(strict=True)
        manifest, manifest_sha = read_record(probe_root / "manifest.json")
        start = manifest.get("arguments", {}).get("start_rank")
        count = manifest.get("arguments", {}).get("cases")
        if (
            manifest.get("schema")
            != "connectplay-triple-tile-defense-probe-manifest-v1"
            or manifest.get("screen_sha256") != screen_sha
            or type(start) is not int
            or type(count) is not int
            or count != len(manifest.get("cases", []))
        ):
            raise ValueError("triple probe manifest scope differs")
        local_statuses = Counter()
        local_ranks = set()
        for summary in manifest["cases"]:
            result, result_sha = read_record(
                probe_root / summary["result_file"], summary["result_sha256"]
            )
            rank = summary["rank"]
            screen_row = ranked[rank - 1]
            if (
                result_sha != summary["result_sha256"]
                or rank in seen_ranks
                or rank in local_ranks
            ):
                raise ValueError("triple probe manifest case differs")
            status, attacks, defenses = audit_probe(result, screen_row)
            if status != summary["status"]:
                raise ValueError("triple probe summary status differs")
            local_ranks.add(rank)
            local_statuses[status] += 1
            probe_statuses[status] += 1
            attack_states += attacks
            defense_states += defenses
        if (
            local_ranks != set(range(start, start + count))
            or dict(sorted(local_statuses.items())) != manifest["status_counts"]
        ):
            raise ValueError("triple probe manifest totals differ")
        seen_ranks.update(local_ranks)
        probe_manifests[
            str((probe_root / "manifest.json").relative_to(ROOT))
        ] = manifest_sha

    args.output.parent.mkdir(parents=True, exist_ok=True)
    audit = {
        "schema": "connectplay-triple-tile-defense-audit-v1",
        "verified": True,
        "index_three_subgroup_kernels": [list(row) for row in sorted(projective)],
        "source_witnesses": 226,
        "triple_witnesses": 904,
        "source_shape_classes": 143,
        "status_counts": dict(sorted(statuses.items())),
        "subgroup_status_counts": {
            name: dict(sorted(counts.items()))
            for name, counts in subgroup_statuses.items()
        },
        "replayed_skeleton_core_clauses": core_clauses,
        "all_36_residue_transversals_rebuilt": True,
        "all_144_rooted_line_sets_rebuilt": True,
        "marginal_manifest_sha256": proof_manifest_sha,
        "screen_sha256": screen_sha,
        "probe_manifests": probe_manifests,
        "probe_ranks": sorted(seen_ranks),
        "probe_status_counts": dict(sorted(probe_statuses.items())),
        "probe_attack_replay_states": attack_states,
        "probe_defense_replay_states": defense_states,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "Skeleton SAT and timed-out exact probes are inconclusive; "
        "only a replayed candidate certificate would be a defense.",
    }
    audit_sha = write_record(args.output, audit)
    print(
        json.dumps(
            {
                "verified": True,
                "status_counts": audit["status_counts"],
                "probe_status_counts": audit["probe_status_counts"],
                "audit_sha256": audit_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
