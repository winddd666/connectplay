"""Independently audit the combined marginal and finite-patch exclusions."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

import z3

from connectplay.block_search import LocalGame, replay_search_certificate
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def minimal_attacks(rows):
    rows = {frozenset(row) for row in rows}
    minimal = []
    for row in sorted(rows, key=lambda item: (len(item), tuple(sorted(item)))):
        if row and not any(old <= row for old in minimal):
            minimal.append(row)
    return tuple(tuple(sorted(row)) for row in minimal)


def independent_templates(cells, lattice):
    cells = tuple(tuple(point) for point in cells)
    a, b, c = lattice

    def residue(point):
        n = point[1] // c
        return (point[0] - b * n) % a, point[1] % c

    representatives = {residue(cell): (index, cell)
                       for index, cell in enumerate(cells)}
    if (len(cells) != 12 or len(set(cells)) != 12 or a * c != 12
            or not 0 <= b < a or len(representatives) != 12):
        raise ValueError("invalid independent lattice witness")

    def owner(point):
        index, cell = representatives[residue(point)]
        dy = point[1] - cell[1]
        if dy % c:
            raise ValueError("independent vertical owner reconstruction failed")
        n = dy // c
        dx = point[0] - cell[0] - b * n
        if dx % a:
            raise ValueError("independent horizontal owner reconstruction failed")
        m = dx // a
        if (cell[0] + a * m + b * n, cell[1] + c * n) != point:
            raise ValueError("independent owner reconstruction failed")
        return (m, n), index

    templates = []
    for start, direction in product(cells, DIRECTIONS):
        parts = {}
        for offset in range(7):
            point = (start[0] + offset * direction[0],
                     start[1] + offset * direction[1])
            tile, index = owner(point)
            parts[tile] = parts.get(tile, 0) | 1 << index
        templates.append(tuple(sorted(
            (tile, mask) for tile, mask in parts.items()
            if mask.bit_count() >= 2
        )))
    if len(templates) != 48 or any(not row for row in templates):
        raise ValueError("patch-audited witness has singleton-only geometry")
    return tuple(templates)


def free_patch_lines(templates, patch):
    patch = tuple(sorted(patch))
    occupied = set(patch)
    q = max(y for _, y in patch) + 1
    kind_of = {(x, y): x * q + y for x, y in patch}
    lines = set()
    for template in templates:
        for source, _ in template:
            for destination in patch:
                shift = destination[0] - source[0], destination[1] - source[1]
                translated = tuple(
                    ((tile[0] + shift[0], tile[1] + shift[1]), mask)
                    for tile, mask in template
                )
                if all(tile in occupied for tile, _ in translated):
                    lines.add(tuple(sorted(
                        (kind_of[tile], mask) for tile, mask in translated
                    )))
    return tuple(sorted(lines))


def clause_system(templates, patch, attacks, mode):
    lines = free_patch_lines(templates, patch)
    q = max(y for _, y in patch) + 1
    kinds = tuple(x * q + y for x, y in patch)
    if len(set(kinds)) != len(patch):
        raise ValueError("patch kind labels collide")
    masks = tuple(sorted({mask for row in templates for _, mask in row}))
    if mode == "exact_sft":
        pool = tuple((kind, mask) for kind in kinds for mask in masks)
    else:
        pool = tuple(sorted({item for line in lines for item in line}))
    variables = {item: z3.Bool(f"v_{item[0]}_{item[1]}") for item in pool}
    clauses = {}

    def add(label, formula):
        if label in clauses:
            raise ValueError("duplicate independently rebuilt clause label")
        clauses[label] = formula

    for index, line in enumerate(lines):
        add(f"L{index}", z3.Or([variables[item] for item in line]))
        if mode == "exact_sft" and len(line) > 1:
            add(f"E{index}", z3.PbLe([(variables[item], 1) for item in line], 1))
    for kind in kinds:
        for index, targets in enumerate(attacks):
            items = tuple((kind, target) for target in targets)
            if all(item in variables for item in items):
                add(f"A{kind}_{index}", z3.Or([
                    z3.Not(variables[item]) for item in items
                ]))
    pairs = defaultdict(list)
    for kind, mask in pool:
        if mask.bit_count() == 2:
            pairs[kind].append(mask)
    for kind, rows in pairs.items():
        for left, right in combinations(rows, 2):
            if left & right:
                add(f"P{kind}_{left}_{right}", z3.Or(
                    z3.Not(variables[kind, left]),
                    z3.Not(variables[kind, right]),
                ))
    if mode in {"monotone_cover", "exact_sft"}:
        by_kind = defaultdict(list)
        for kind, mask in pool:
            by_kind[kind].append(mask)
        for kind, rows in by_kind.items():
            for smaller in rows:
                for larger in rows:
                    if smaller != larger and smaller & larger == smaller:
                        add(f"U{kind}_{smaller}_{larger}", z3.Or(
                            z3.Not(variables[kind, smaller]),
                            variables[kind, larger],
                        ))
    if mode == "exact_sft":
        weights = Counter(
            mask for template in templates for _, mask in template
        )
        for kind in kinds:
            add(f"T{kind}", z3.PbEq([
                (variables[kind, mask], weight)
                for mask, weight in sorted(weights.items())
            ], 48))
    return lines, pool, clauses


def load_capacity(case, cache):
    key = case["capacity_result_sha256"]
    if key not in cache:
        path = (ROOT / case["capacity_result"]).resolve(strict=True)
        if not path.is_relative_to(ROOT.resolve()):
            raise ValueError("capacity source escaped the project root")
        result, actual = read_record(path, key)
        if (actual != key or result.get("problem", {}).get("cells") != case["cells"]
                or not isinstance(result.get("attack_pool"), list)):
            raise ValueError("capacity attack source identity differs")
        cache[key] = result, {
            tuple(sorted(set(record["targets"]))): record
            for record in result["attack_pool"]
        }
    return cache[key]


def screen_index(screen, expected_rows=None):
    rows = {
        (row["shape_class"], tuple(row["lattice"])): row
        for row in screen["rows"]
    }
    if len(rows) != len(screen["rows"]):
        raise ValueError("screen contains duplicate lattice witnesses")
    if expected_rows is not None and len(rows) != expected_rows:
        raise ValueError("screen witness count differs")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--marginals", type=Path, required=True)
    parser.add_argument("--full-pool", type=Path, required=True)
    parser.add_argument("--full-pool-audit", type=Path, required=True)
    parser.add_argument("--core-screen", type=Path, required=True)
    parser.add_argument("--full-screen", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    marginal_root = args.marginals.resolve(strict=True)
    marginal, marginal_sha = read_record(marginal_root / "manifest.json")
    full_root = args.full_pool.resolve(strict=True)
    full, full_sha = read_record(full_root / "manifest.json")
    full_audit, full_audit_sha = read_record(args.full_pool_audit)
    core_screen, core_screen_sha = read_record(args.core_screen)
    full_screen, full_screen_sha = read_record(args.full_screen)
    if (marginal.get("witness_counts", {}).get("marginal_feasible") != 226
            or marginal.get("shape_counts", {}).get("marginal_survivor") != 143
            or full.get("parent_proofs", {}).get("sha256") != marginal_sha
            or full.get("witness_counts") != {
                "marginal_feasible": 140, "marginal_infeasible": 86,
            }
            or full_audit.get("verified") is not True
            or full_audit.get("proof_manifest_sha256") != full_sha
            or full_audit.get("witness_counts") != full["witness_counts"]
            or core_screen.get("attack_source", "marginal-core") != "marginal-core"
            or core_screen.get("marginal_manifest_sha256") != marginal_sha
            or full_screen.get("attack_source") != "capacity-full"
            or full_screen.get("marginal_manifest_sha256") != marginal_sha
            or full_screen.get("survivors_from_sha256") != core_screen_sha):
        raise ValueError("combined exclusion source identity differs")
    marginal_cases = {
        (row["shape_class"], tuple(row["lattice"])): row
        for row in marginal["cases"] if row["status"] == "marginal_feasible"
    }
    full_cases = {
        (row["shape_class"], tuple(row["lattice"])): row
        for row in full["cases"]
    }
    full_audit_cases = {
        (row["shape_class"], tuple(row["lattice"])): row
        for row in full_audit["cases"]
    }
    core_rows = screen_index(core_screen, 226)
    full_rows = screen_index(full_screen, 110)
    if (marginal_cases.keys() != full_cases.keys()
            or marginal_cases.keys() != full_audit_cases.keys()
            or marginal_cases.keys() != core_rows.keys()
            or set(full_rows) != {key for key, row in core_rows.items()
                                 if row["winner"] is None}):
        raise ValueError("combined witness sets differ")

    capacity_cache = {}
    replay_cache = {}
    pair_cache = {}
    reason_counts = Counter()
    shape_reasons = defaultdict(list)
    audited_rows = []
    total_core_clauses = 0
    core_kind_counts = Counter()
    for sequence, key in enumerate(sorted(marginal_cases)):
        case = marginal_cases[key]
        full_case = full_cases[key]
        full_audit_case = full_audit_cases[key]
        if (full_case["cells"] != case["cells"]
                or full_case["capacity_result"] != case["capacity_result"]
                or full_case["capacity_result_sha256"]
                != case["capacity_result_sha256"]
                or full_audit_case["status"] != full_case["status"]):
            raise ValueError("full-pool marginal case binding differs")
        if full_case["status"] == "marginal_infeasible":
            reason = "full_pool_marginal"
            audited_rows.append({
                "shape_class": key[0], "lattice": list(key[1]),
                "reason": reason,
                "proof_file_sha256": full_case["proof_file_sha256"],
                "patch": None, "patch_core_clauses": None,
            })
        elif full_case["status"] == "marginal_feasible":
            if core_rows[key]["winner"] is not None:
                screen_row = core_rows[key]
                prefix = "core"
                proof, proof_sha = read_record(
                    marginal_root / case["proof_file"], case["proof_file_sha256"]
                )
                if proof_sha != case["proof_file_sha256"]:
                    raise ValueError("marginal core proof identity differs")
                attacks = minimal_attacks(proof["attack_targets"])
            else:
                screen_row = full_rows[key]
                prefix = "full"
                capacity, source_attacks = load_capacity(case, capacity_cache)
                attacks = minimal_attacks(
                    record["targets"] for record in capacity["attack_pool"]
                )
            winner = screen_row["winner"]
            if winner is None:
                raise ValueError("full-pool marginal survivor lacks a patch exclusion")
            if (screen_row["cells"] != case["cells"]
                    or screen_row["capacity_result_sha256"]
                    != case["capacity_result_sha256"]
                    or tuple(map(tuple, screen_row["attack_targets"])) != attacks
                    or screen_row.get("minimal_attack_antichain", len(attacks))
                    != len(attacks)):
                raise ValueError("winning screen row source differs")
            mode = winner["mode"]
            patch = tuple(tuple(point) for point in winner["patch"])
            if (not patch or len(set(patch)) != len(patch)
                    or min(x for x, _ in patch) != 0
                    or min(y for _, y in patch) != 0
                    or winner["period"] != [
                        max(x for x, _ in patch) + 1,
                        max(y for _, y in patch) + 1,
                    ]):
                raise ValueError("winning patch normalization differs")
            templates = independent_templates(case["cells"], case["lattice"])
            lines, pool, clauses = clause_system(templates, patch, attacks, mode)
            core = winner["unsat_core"]
            if (winner["coverage_clauses"] != len(lines)
                    or winner["variables"] != len(pool)
                    or winner["status"] != "unsat"
                    or not core or len(set(core)) != len(core)
                    or any(label not in clauses for label in core)):
                raise ValueError("winning patch metadata or core differs")
            solver = z3.Solver()
            solver.add([clauses[label] for label in core])
            if solver.check() != z3.unsat:
                raise ValueError("independently rebuilt patch core is not UNSAT")
            _, source_attacks = load_capacity(case, capacity_cache)
            for label in core:
                core_kind_counts[label[0]] += 1
                if label.startswith("A"):
                    _, index_text = label[1:].split("_")
                    targets = attacks[int(index_text)]
                    replay_key = case["capacity_result_sha256"], targets
                    if replay_key not in replay_cache:
                        record = source_attacks.get(targets)
                        if record is None:
                            raise ValueError("patch attack is absent from capacity source")
                        count = replay_search_certificate(
                            12, record["targets"], record["attack"], defender=False
                        )
                        if count != record["checked_states"]:
                            raise ValueError("patch attack replay count differs")
                        replay_cache[replay_key] = count
                elif label.startswith("P"):
                    _, left_text, right_text = label[1:].split("_")
                    pair = int(left_text), int(right_text)
                    if (pair[0].bit_count() != 2 or pair[1].bit_count() != 2
                            or not pair[0] & pair[1]):
                        raise ValueError("pair-fork clause geometry differs")
                    if pair not in pair_cache:
                        game = LocalGame(12, pair)
                        if game.safe():
                            raise ValueError("claimed pair fork has a safe local defense")
                        pair_cache[pair] = game.visited
                elif label.startswith("U"):
                    _, smaller_text, larger_text = label[1:].split("_")
                    smaller, larger = int(smaller_text), int(larger_text)
                    if smaller == larger or smaller & larger != smaller:
                        raise ValueError("upward-closure clause differs")
                elif label[0] not in {"L", "E", "T"}:
                    raise ValueError("unknown patch core clause family")
            reason = f"{prefix}_{mode}"
            total_core_clauses += len(core)
            audited_rows.append({
                "shape_class": key[0], "lattice": list(key[1]),
                "reason": reason,
                "proof_file_sha256": screen_row["marginal_proof_file_sha256"],
                "patch": [list(point) for point in patch],
                "patch_core_clauses": len(core),
                "coverage_clauses": len(lines),
                "variables": len(pool),
            })
        else:
            raise ValueError("unknown full-pool marginal status")
        reason_counts[reason] += 1
        shape_reasons[key[0]].append(reason)
        if (sequence + 1) % 25 == 0:
            print(json.dumps({"audited_witnesses": sequence + 1}), flush=True)

    if (len(audited_rows) != 226 or len(shape_reasons) != 143
            or any(len(rows) < 1 for rows in shape_reasons.values())):
        raise ValueError("combined patch audit totals differ")
    args.output.mkdir(parents=True)
    report = {
        "schema": "connectplay-lattice-free-patch-audit-v1",
        "verified": True,
        "excluded_witnesses": 226,
        "excluded_shape_classes": 143,
        "surviving_witnesses": 0,
        "reason_counts": dict(sorted(reason_counts.items())),
        "patch_core_clauses": total_core_clauses,
        "patch_core_clause_families": dict(sorted(core_kind_counts.items())),
        "unique_replayed_attacks": len(replay_cache),
        "attack_replay_states": sum(replay_cache.values()),
        "unique_pair_forks_checked": len(pair_cache),
        "pair_fork_states": sum(pair_cache.values()),
        "marginal_manifest_sha256": marginal_sha,
        "full_pool_manifest_sha256": full_sha,
        "full_pool_audit_sha256": full_audit_sha,
        "core_screen_sha256": core_screen_sha,
        "full_screen_sha256": full_screen_sha,
        "cases": audited_rows,
        "theorem_scope": "arbitrary heterogeneous and nonperiodic independently safe "
                         "local target families on each fixed index-12 translation "
                         "lattice tiling for the 143 former one-site survivors",
        "boundary": "The exact_sft rows use the capacity-48 equality and compactness "
                    "reduction. This does not cover cross-tile responses, "
                    "non-translation tilings, or unrestricted G7.",
        "current_auditor_sha256": digest(Path(__file__)),
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({
        "verified": True,
        "reason_counts": dict(reason_counts),
        "unique_replayed_attacks": len(replay_cache),
        "audit_sha256": report_sha,
    }), flush=True)


if __name__ == "__main__":
    main()
