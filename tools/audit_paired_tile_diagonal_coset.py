"""Independently audit the m+n-even paired-tile screen and short probes."""

import argparse
import hashlib
import json
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path

import z3

from connectplay.block_search import CoverProblem, replay_search_certificate
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def digest(path):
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

    @property
    def size(self):
        return len(self.cells)

    @classmethod
    def from_dict(cls, data):
        if set(data) != {"cells", "lattice"}:
            raise ValueError("audited paired tiling fields differ")
        return cls(tuple(tuple(point) for point in data["cells"]),
                   tuple(data["lattice"]))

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
                point = (start[0] + offset * direction[0],
                         start[1] + offset * direction[1])
                tile, kind, index = self.locate(point)
                parts[tile, kind] = parts.get((tile, kind), 0) | 1 << index
            lines.append(tuple(sorted({
                (kind, mask) for (_, kind), mask in parts.items()
                if mask.bit_count() >= 2
            })))
        return lines


def rebuild(row):
    cells = tuple(tuple(point) for point in row["source_cells"])
    a, b, c = row["source_lattice"]
    if (a * c != 12 or len(cells) != 12
            or len({residue(cell, (a, b, c)) for cell in cells}) != 12):
        raise ValueError("invalid audited source tiling")
    shift = a, 0
    paired = tuple(sorted({
        *cells,
        *((x + a, y) for x, y in cells),
    }))
    paired_lattice = 2 * a, a + b, c
    representatives = {residue(cell, paired_lattice) for cell in paired}
    if (len(paired) != 24 or len(representatives) != 24
            or paired_lattice[0] * paired_lattice[2] != 24
            or row["pair_subgroup"] != "m+n-even"
            or row["pair_subgroup_mod2_kernel"] != [1, 1]
            or row["pair_shift_tile_coordinates"] != [1, 0]
            or row["pair_shift_physical"] != list(shift)
            or row["paired_cells"] != [list(point) for point in paired]
            or row["paired_lattice"] != list(paired_lattice)
            or row["transversal_residues"] != 24):
        raise ValueError("stored diagonal-coset geometry differs")
    tiling = AuditTiling(paired, paired_lattice)
    lines = tiling.intersection_classes(7)
    if len(lines) != 96:
        raise ValueError("diagonal-coset tiling does not have 96 rooted lines")
    return tiling, lines


def audit_skeleton(row, lines):
    unique_lines = tuple(sorted(set(lines)))
    pool = tuple(sorted({item for line in unique_lines for item in line}))
    variables = {item: z3.Bool(f"x_{item[0]}_{item[1]}") for item in pool}
    formulas = {}
    for index, line in enumerate(unique_lines):
        formulas[f"L{index}"] = z3.Or([variables[item] for item in line])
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
    if (geometry["raw_rooted_line_orbits"] != 96
            or geometry["unique_protectable_line_classes"] != len(unique_lines)
            or geometry["singleton_only_rooted_lines"] != sum(not line for line in lines)
            or geometry["local_masks"] != len({mask for _, mask in pool})
            or stored["unique_line_classes"] != len(unique_lines)
            or stored["target_variables"] != len(pool)
            or stored["pair_attack_clauses"] != pair_index):
        raise ValueError("stored diagonal skeleton counts differ")
    solver = z3.Solver()
    solver.add(list(formulas.values()))
    verdict = solver.check()
    if stored["status"] == "pair_skeleton_unsat":
        core = stored["unsat_core"]
        if (verdict != z3.unsat or not core
                or any(label not in formulas for label in core)):
            raise ValueError("stored diagonal skeleton UNSAT status differs")
        core_solver = z3.Solver()
        core_solver.add([formulas[label] for label in core])
        if core_solver.check() != z3.unsat:
            raise ValueError("stored diagonal skeleton core is satisfiable")
        return len(core)
    if stored["status"] != "pair_skeleton_sat" or verdict != z3.sat:
        raise ValueError("stored diagonal skeleton SAT status differs")
    selected = {(0, target) for target in stored["model_targets"]}
    if (not selected <= set(pool)
            or not all(any(item in selected for item in line) for line in unique_lines)
            or any(left in selected and right in selected
                   for left, right in combinations(pairs, 2)
                   if left[1] & right[1])):
        raise ValueError("stored diagonal skeleton model violates a clause")
    return 0


def audit_probe(result, screen_row):
    if (result.get("schema") != "connectplay-paired-tile-diagonal-probe-v1"
            or result["screen_row"] != screen_row
            or result["shape_class"] != screen_row["shape_class"]
            or result["source_lattice"] != screen_row["source_lattice"]
            or result["verification"].get("verified") is not True):
        raise ValueError("diagonal probe source binding differs")
    tiling, lines = rebuild(screen_row)
    search = result["search"]
    if (AuditTiling.from_dict(search["tiling"]) != tiling
            or search["k"] != 7 or search["line_classes"] != len(lines)
            or search["window"] is not None
            or any(search[name] for name in (
                "triple_forks", "centered_forks", "forcing_forks",
                "recursive_forks", "structural_only",
            ))):
        raise ValueError("diagonal probe search geometry differs")
    problem = CoverProblem(tiling, 7, timeout_ms=30_000)
    attack_states = 0
    for core in search["cores"]:
        count = replay_search_certificate(
            24, core["targets"], core["attack"], defender=False
        )
        if (core.get("kind") != 0 or core.get("kinds", [0]) != [0]
                or count != core["checked_states"]):
            raise ValueError("diagonal probe attack replay differs")
        problem.exclude(0, core["targets"])
        attack_states += count
    status = search["status"]
    if status.startswith("excluded_"):
        if problem.solver.check() != z3.unsat:
            raise ValueError("diagonal probe exclusion remains satisfiable")
    elif status == "candidate":
        certificates = search.get("certificates", [])
        if len(certificates) != 1:
            raise ValueError("diagonal probe candidate certificate count differs")
        certificate = certificates[0]
        count = replay_search_certificate(
            24, certificate["targets"], certificate["defense"], defender=True
        )
        if count != certificate["checked_states"]:
            raise ValueError("diagonal probe defense replay differs")
    elif not status.startswith("unknown_"):
        raise ValueError("unknown diagonal probe status")
    return status, attack_states


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", type=Path, required=True)
    parser.add_argument("--probes", type=Path, required=True)
    parser.add_argument("--extra-probes", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output is required")
    screen, screen_sha = read_record(args.screen)
    probes_root = args.probes.resolve(strict=True)
    probes, probes_sha = read_record(probes_root / "manifest.json")
    if (screen.get("schema") != "connectplay-paired-tile-diagonal-screen-v1"
            or screen.get("source_witnesses") != 226
            or screen.get("paired_witnesses") != 226
            or screen.get("source_shape_classes") != 143
            or probes.get("schema")
            != "connectplay-paired-tile-diagonal-probe-manifest-v1"
            or probes.get("screen_sha256") != screen_sha
            or probes.get("arguments", {}).get("cases") != 12):
        raise ValueError("diagonal paired audit scope differs")
    # Nonzero homomorphisms Z^2 -> Z/2 are exactly these three coefficient rows.
    kernels = {(1, 0), (0, 1), (1, 1)}
    if {row for row in product(range(2), repeat=2) if row != (0, 0)} != kernels:
        raise ValueError("index-two subgroup enumeration differs")
    rows = {
        (row["shape_class"], tuple(row["source_lattice"])): row
        for row in screen["rows"]
    }
    if len(rows) != 226:
        raise ValueError("diagonal screen contains duplicate rows")
    statuses = {"pair_skeleton_sat": 0, "pair_skeleton_unsat": 0}
    core_clauses = 0
    for row in rows.values():
        _, lines = rebuild(row)
        core_clauses += audit_skeleton(row, lines)
        statuses[row["skeleton"]["status"]] += 1
    if statuses != screen["status_counts"]:
        raise ValueError("diagonal screen status totals differ")
    probe_statuses = {}
    attack_states = 0
    seen_ranks = set()
    for summary in probes["cases"]:
        result, result_sha = read_record(
            probes_root / summary["result_file"], summary["result_sha256"]
        )
        key = summary["shape_class"], tuple(summary["source_lattice"])
        if (result_sha != summary["result_sha256"] or key not in rows
                or summary["rank"] in seen_ranks):
            raise ValueError("diagonal probe manifest case differs")
        seen_ranks.add(summary["rank"])
        status, states = audit_probe(result, rows[key])
        if status != summary["status"]:
            raise ValueError("diagonal probe summary status differs")
        probe_statuses[status] = probe_statuses.get(status, 0) + 1
        attack_states += states
    if probe_statuses != probes["status_counts"] or seen_ranks != set(range(1, 13)):
        raise ValueError("diagonal probe totals differ")
    all_probe_statuses = dict(probe_statuses)
    extra_probe_hashes = {}
    for extra_path in args.extra_probes:
        extra_root = extra_path.resolve(strict=True)
        extra, extra_sha = read_record(extra_root / "manifest.json")
        start = extra.get("arguments", {}).get("start_rank")
        count = extra.get("arguments", {}).get("cases")
        if (extra.get("schema")
                != "connectplay-paired-tile-diagonal-probe-manifest-v1"
                or extra.get("screen_sha256") != screen_sha
                or type(start) is not int or type(count) is not int
                or count != len(extra.get("cases", []))):
            raise ValueError("additional diagonal probe scope differs")
        extra_statuses = {}
        extra_ranks = set()
        for summary in extra["cases"]:
            result, result_sha = read_record(
                extra_root / summary["result_file"], summary["result_sha256"]
            )
            key = summary["shape_class"], tuple(summary["source_lattice"])
            rank = summary["rank"]
            if (result_sha != summary["result_sha256"] or key not in rows
                    or rank in seen_ranks or rank in extra_ranks):
                raise ValueError("additional diagonal probe case differs")
            extra_ranks.add(rank)
            status, states = audit_probe(result, rows[key])
            if status != summary["status"]:
                raise ValueError("additional diagonal probe status differs")
            extra_statuses[status] = extra_statuses.get(status, 0) + 1
            all_probe_statuses[status] = all_probe_statuses.get(status, 0) + 1
            attack_states += states
        if (extra_ranks != set(range(start, start + count))
                or extra_statuses != extra["status_counts"]):
            raise ValueError("additional diagonal probe totals differ")
        seen_ranks.update(extra_ranks)
        extra_probe_hashes[
            str((extra_root / "manifest.json").relative_to(ROOT))
        ] = extra_sha
    args.output.parent.mkdir(parents=True, exist_ok=True)
    audit = {
        "schema": "connectplay-paired-tile-diagonal-audit-v1",
        "verified": True,
        "index_two_subgroup_kernels": [list(row) for row in sorted(kernels)],
        "prior_screened_kernels": [[1, 0], [0, 1]],
        "new_kernel": [1, 1],
        "source_witnesses": 226,
        "paired_witnesses": 226,
        "source_shape_classes": 143,
        "status_counts": statuses,
        "replayed_skeleton_core_clauses": core_clauses,
        "all_24_residue_transversals_rebuilt": True,
        "all_96_rooted_line_sets_rebuilt": True,
        "probe_status_counts": all_probe_statuses,
        "probe_attack_replay_states": attack_states,
        "screen_sha256": screen_sha,
        "probe_manifest_sha256": probes_sha,
        "additional_probe_manifests": extra_probe_hashes,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "Skeleton SAT is not a defense. The one timed-out exact probe is "
                    "inconclusive.",
    }
    audit_sha = write_record(args.output, audit)
    print(json.dumps({"verified": True, "status_counts": statuses,
                      "probe_status_counts": all_probe_statuses,
                      "audit_sha256": audit_sha}), flush=True)


if __name__ == "__main__":
    main()
