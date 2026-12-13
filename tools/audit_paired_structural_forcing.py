"""Cold-audit short-forcing paired-tile structural proofs."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, permutations, product
from pathlib import Path

import z3

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def digest_value(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def atom_counts(targets):
    counts = [0] * (1 << len(targets))
    union = 0
    for mask in targets:
        union |= mask
    while union:
        point = union & -union
        union -= point
        code = sum(1 << index for index, mask in enumerate(targets) if mask & point)
        counts[code] += 1
    return tuple(counts[1:])


def canonical_incidence(targets):
    return min(atom_counts(tuple(targets[index] for index in order))
               for order in permutations(range(len(targets))))


def targets_from_atoms(counts):
    count = (len(counts) + 1).bit_length() - 1
    targets = [0] * count
    vertex = 0
    for code, multiplicity in enumerate(counts, 1):
        for _ in range(multiplicity):
            for index in range(count):
                if code & 1 << index:
                    targets[index] |= 1 << vertex
            vertex += 1
    return tuple(targets)


def verify_tree(board_size, targets, moves, tree):
    targets = tuple(sorted(set(targets)))
    union = 0
    for target in targets:
        union |= target
    if board_size - union.bit_count() < moves:
        raise ValueError("abstract forcing tree lacks neutral response cells")

    def visit(node, maker, breaker, left):
        if not isinstance(node, dict) or left < 1 or set(node) not in (
            {"maker", "win_target"}, {"maker", "branches"}
        ):
            raise ValueError("invalid independent forcing-tree node")
        move = node["maker"]
        if (type(move) is not int or move not in range(board_size)
                or not union & 1 << move or (maker | breaker) & 1 << move):
            raise ValueError("independent forcing-tree Maker move is illegal")
        after = maker | 1 << move
        if "win_target" in node:
            target = node["win_target"]
            if (type(target) is not int or target not in range(len(targets))
                    or targets[target] & ~after):
                raise ValueError("independent forcing-tree leaf is not a win")
            return 1
        if any(target & ~after == 0 for target in targets):
            raise ValueError("independent forcing tree continued after a win")
        expected = []
        free = union & ~(after | breaker)
        while free:
            point = free & -free
            free -= point
            expected.append(point.bit_length() - 1)
        expected.append(None)
        branches = node["branches"]
        if (not isinstance(branches, list)
                or [branch.get("breaker") for branch in branches] != expected
                or any(set(branch) != {"breaker", "next"} for branch in branches)):
            raise ValueError("independent forcing tree misses a Breaker branch")
        return 1 + sum(
            visit(
                branch["next"],
                after,
                breaker if branch["breaker"] is None
                else breaker | 1 << branch["breaker"],
                left - 1,
            )
            for branch in branches
        )

    return visit(tree, 0, 0, moves)


def residue(point, lattice):
    x, y = point
    a, b, c = lattice
    n = y // c
    return (x - b * n) % a, y % c


def independent_paired_geometry(row, screen_schema):
    cells = tuple(map(tuple, row["source_cells"]))
    a, b, c = row["source_lattice"]
    if (len(cells) != 12 or a * c != 12
            or len({residue(cell, (a, b, c)) for cell in cells}) != 12):
        raise ValueError("cold paired source is not an index-12 transversal")
    if screen_schema == "connectplay-paired-tile-defense-screen-v1":
        axis = row["pair_axis"]
        if axis == 0:
            shift, super_lattice = (a, 0), (2 * a, b, c)
        elif axis == 1:
            shift, super_lattice = (b, c), (a, (2 * b) % a, 2 * c)
        else:
            raise ValueError("invalid cold axis pairing")
        pairing = f"axis-{axis}"
        expected_shift = row["pair_shift"]
    elif screen_schema == "connectplay-paired-tile-diagonal-screen-v1":
        if (row.get("pair_subgroup") != "m+n-even"
                or row.get("pair_subgroup_mod2_kernel") != [1, 1]):
            raise ValueError("invalid cold diagonal pairing")
        shift, super_lattice = (a, 0), (2 * a, a + b, c)
        pairing = "m+n-even"
        expected_shift = row["pair_shift_physical"]
    else:
        raise ValueError("unsupported cold paired screen schema")
    merged = tuple(sorted({
        *cells,
        *((x + shift[0], y + shift[1]) for x, y in cells),
    }))
    if (len(merged) != 24 or list(shift) != expected_shift
            or [list(point) for point in merged] != row["paired_cells"]
            or list(super_lattice) != row["paired_lattice"]
            or len({residue(cell, super_lattice) for cell in merged}) != 24):
        raise ValueError("cold paired geometry differs from its source row")
    representatives = {
        residue(cell, super_lattice): (index, cell)
        for index, cell in enumerate(merged)
    }

    def locate(point):
        index, cell = representatives[residue(point, super_lattice)]
        aa, bb, cc = super_lattice
        dy = point[1] - cell[1]
        if dy % cc:
            raise ValueError("cold owner has nonintegral vertical coordinate")
        n = dy // cc
        dx = point[0] - cell[0] - bb * n
        if dx % aa:
            raise ValueError("cold owner has nonintegral horizontal coordinate")
        m = dx // aa
        return (m, n), index

    raw_lines = []
    for start, direction in product(merged, DIRECTIONS):
        parts = {}
        for offset in range(7):
            point = (start[0] + offset * direction[0],
                     start[1] + offset * direction[1])
            tile, index = locate(point)
            parts[tile] = parts.get(tile, 0) | 1 << index
        raw_lines.append(tuple(sorted({
            mask for mask in parts.values() if mask.bit_count() >= 2
        })))
    if len(raw_lines) != 96 or any(not line for line in raw_lines):
        raise ValueError("cold paired geometry has invalid rooted lines")
    lines = tuple(sorted(set(raw_lines)))
    pool = tuple(sorted({mask for line in lines for mask in line}))
    return pairing, lines, pool


def embedding_map(abstract, actual):
    if atom_counts(abstract) != atom_counts(actual):
        return None
    left = defaultdict(list)
    right = defaultdict(list)
    union = 0
    for mask in abstract:
        union |= mask
    while union:
        point = union & -union
        union -= point
        code = sum(1 << i for i, mask in enumerate(abstract) if mask & point)
        left[code].append(point.bit_length() - 1)
    union = 0
    for mask in actual:
        union |= mask
    while union:
        point = union & -union
        union -= point
        code = sum(1 << i for i, mask in enumerate(actual) if mask & point)
        right[code].append(point.bit_length() - 1)
    if left.keys() != right.keys():
        return None
    mapping = [None] * sum(map(len, left.values()))
    for code in sorted(left):
        for source, destination in zip(sorted(left[code]), sorted(right[code]), strict=True):
            mapping[source] = destination
    return tuple(mapping)


def independent_embeddings(pool, abstract):
    candidates = {
        index: tuple(mask for mask in pool
                     if mask.bit_count() == abstract[index].bit_count())
        for index in range(len(abstract))
    }
    intersections = {
        (max(i, j), min(i, j)): (abstract[i] & abstract[j]).bit_count()
        for i in range(len(abstract)) for j in range(i)
    }
    found = {}

    def extend(assigned):
        if len(assigned) == len(abstract):
            actual = tuple(assigned[i] for i in range(len(abstract)))
            mapping = embedding_map(abstract, actual)
            if mapping is not None:
                family = tuple(sorted(actual))
                record = {"targets": list(family), "edge_masks": list(actual),
                          "vertex_map": list(mapping)}
                old = found.get(family)
                if old is None or tuple(actual) < tuple(old["edge_masks"]):
                    found[family] = record
            return
        rows = []
        for index in range(len(abstract)):
            if index in assigned:
                continue
            viable = [
                mask for mask in candidates[index]
                if mask not in assigned.values() and all(
                    (mask & old).bit_count()
                    == intersections[max(index, old_index), min(index, old_index)]
                    for old_index, old in assigned.items()
                )
            ]
            rows.append((len(viable), index, viable))
        _, index, viable = min(rows)
        for mask in viable:
            assigned[index] = mask
            extend(assigned)
            del assigned[index]

    extend({})
    return tuple(found[family] for family in sorted(found))


def audit_case(task):
    case, proof_root_text, types_by_id = task
    proof_root = Path(proof_root_text)
    proof, proof_sha = read_record(
        proof_root / case["proof_file"], case["proof_file_sha256"]
    )
    if (proof.get("schema") != "connectplay-paired-structural-forcing-proof-v2"
            or proof_sha != case["proof_file_sha256"]
            or proof["screen_schema"] != case["screen_schema"]
            or proof["shape_class"] != case["shape_class"]
            or proof["source_lattice"] != case["source_lattice"]
            or proof["pairing"] != case["pairing"]):
        raise ValueError("cold forcing proof identity differs")
    pairing, lines, pool = independent_paired_geometry(
        proof["source_row"], proof["screen_schema"]
    )
    if (pairing != proof["pairing"] or proof["unique_line_classes"] != len(lines)
            or proof["target_variables"] != len(pool)):
        raise ValueError("cold forcing proof geometry metadata differs")
    pairs = tuple(
        [left, right]
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        ) if left & right
    )
    if tuple(proof["pair_forks"]) != pairs:
        raise ValueError("cold pair-fork clauses differ")
    expected = []
    for type_id, type_row in sorted(types_by_id.items()):
        rows = independent_embeddings(pool, tuple(type_row["abstract_targets"]))
        expected.extend({"type_id": type_id, **row} for row in rows)
    expected.sort(key=lambda item: (item["type_id"], item["targets"],
                                    item["edge_masks"]))
    if expected != proof["forcing_embeddings"]:
        raise ValueError("cold forcing embedding enumeration differs")
    by_type = Counter(row["type_id"] for row in expected)
    if (proof["forcing_embeddings_by_type"] != dict(sorted(by_type.items()))
            or case["forcing_embeddings"] != len(expected)):
        raise ValueError("cold forcing embedding counts differ")

    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for index, pair in enumerate(pairs):
        formulas[f"P{index}"] = z3.Or([z3.Not(variables[mask]) for mask in pair])
    for index, embedding in enumerate(expected):
        formulas[f"F{index}"] = z3.Or([
            z3.Not(variables[mask]) for mask in embedding["targets"]
        ])
    status = proof["status"]
    if status == "forcing_unsat":
        core = proof["unsat_core"]
        if (not core or len(core) != len(set(core))
                or any(label not in formulas for label in core)):
            raise ValueError("cold forcing UNSAT core labels differ")
        solver = z3.Solver()
        solver.add([formulas[label] for label in core])
        if solver.check() != z3.unsat:
            raise ValueError("cold forcing core is satisfiable")
    elif status == "forcing_sat":
        if proof["unsat_core"] is not None:
            raise ValueError("cold forcing SAT proof contains an UNSAT core")
        selected = set(proof["model_targets"])
        if (not selected <= set(pool)
                or any(not selected.intersection(line) for line in lines)
                or any(set(pair) <= selected for pair in pairs)
                or any(set(row["targets"]) <= selected for row in expected)):
            raise ValueError("cold forcing SAT model violates a clause")
    else:
        raise ValueError("unknown cold forcing status")
    return {
        "name": case["name"], "status": status,
        "forcing_embeddings": len(expected),
        "unsat_core_clauses": None if status == "forcing_sat"
        else len(proof["unsat_core"]),
    }


def audit_types(root, manifest, types_record, types_sha):
    if (types_record.get("schema") != "connectplay-short-forcing-types-v1"
            or types_record.get("board_size") != 24
            or manifest["forcing_types_sha256"] != types_sha):
        raise ValueError("cold forcing type catalog identity differs")
    source_rows = {
        row["path"]: row for row in types_record["source_manifests"]
    }
    observed = Counter()
    source_results = {}
    for path_text, source in source_rows.items():
        path = ROOT / path_text
        probe, probe_sha = read_record(path, source["sha256"])
        if (probe_sha != source["sha256"]
                or probe.get("schema")
                != "connectplay-paired-tile-defense-probe-manifest-v1"):
            raise ValueError("cold forcing source manifest differs")
        for case in probe["cases"]:
            result_path = path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            source_results[str(result_path.relative_to(ROOT))] = result, result_sha
            for core in result["search"]["cores"]:
                if len(core["targets"]) in (3, 4):
                    observed[canonical_incidence(tuple(core["targets"]))] += 1
    types = types_record["types"]
    if len(types) != 5 or len({row["type_id"] for row in types}) != 5:
        raise ValueError("cold forcing catalog does not contain five types")
    by_id = {}
    if set(observed) != {tuple(row["atom_counts"]) for row in types}:
        raise ValueError("cold forcing catalog omits a mined source type")
    source_attack_states = 0
    tree_nodes = 0
    for row in types:
        signature = tuple(row["atom_counts"])
        abstract = targets_from_atoms(signature)
        if (tuple(row["abstract_targets"]) != abstract
                or canonical_incidence(abstract) != signature
                or row["target_count"] != len(abstract)
                or row["union_cells"] != sum(signature)
                or row["maker_moves"] != len(abstract)
                or row["observed_source_cores"] != observed[signature]):
            raise ValueError("cold forcing abstract type differs")
        nodes = verify_tree(24, abstract, row["maker_moves"], row["forcing_tree"])
        if nodes != row["forcing_tree_nodes"]:
            raise ValueError("cold forcing tree node count differs")
        tree_nodes += nodes
        source = row["representative_source"]
        if (source["manifest_path"] not in source_rows
                or source["manifest_sha256"]
                != source_rows[source["manifest_path"]]["sha256"]):
            raise ValueError("cold forcing representative manifest differs")
        result, result_sha = source_results[source["result_path"]]
        core = result["search"]["cores"][source["core_index"]]
        if (result_sha != source["result_sha256"]
                or core["targets"] != source["targets"]
                or core["checked_states"] != source["checked_states"]
                or digest_value(core["attack"]) != source["attack_sha256"]
                or canonical_incidence(tuple(core["targets"])) != signature):
            raise ValueError("cold forcing representative attack differs")
        checked = replay_search_certificate(
            24, core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("cold forcing representative attack does not replay")
        source_attack_states += checked
        by_id[row["type_id"]] = row
    return by_id, source_attack_states, tree_nodes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new audit directory and 1..16 workers are required")
    root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(root / "manifest.json")
    if (manifest.get("schema")
            != "connectplay-paired-structural-forcing-manifest-v2"
            or manifest.get("input_cases") != len(manifest.get("cases", []))):
        raise ValueError("cold forcing proof manifest scope differs")
    types_record, types_sha = read_record(
        root / manifest["forcing_types_file"], manifest["forcing_types_sha256"]
    )
    types_by_id, attack_states, tree_nodes = audit_types(
        root, manifest, types_record, types_sha
    )
    tasks = [(case, str(root), types_by_id) for case in manifest["cases"]]
    audited = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_case, tasks, chunksize=1), 1):
            audited.append(row)
            if index % 20 == 0:
                print(json.dumps({"audited": index}), flush=True)
    status_counts = dict(sorted(Counter(row["status"] for row in audited).items()))
    if (status_counts != manifest["status_counts"]
            or sum(row["forcing_embeddings"] for row in audited)
            != manifest["forcing_embeddings"]):
        raise ValueError("cold forcing audited totals differ")
    args.output.mkdir(parents=True)
    report = {
        "schema": "connectplay-paired-structural-forcing-audit-v2",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "forcing_types_sha256": types_sha,
        "forcing_types": len(types_by_id),
        "forcing_tree_nodes": tree_nodes,
        "representative_attack_states": attack_states,
        "status_counts": status_counts,
        "forcing_embeddings": manifest["forcing_embeddings"],
        "cases": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "The auditor independently reconstructs geometry, embeddings, "
                    "forcing trees, source attacks, clauses, cores, and SAT models.",
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "status_counts": status_counts,
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
