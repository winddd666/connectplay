"""Cold-audit the complete index-12 uniform lattice-cover batch."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import z3

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_shape_scope import grow_connected_shapes

ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
CENSUS_SCHEMA = "connectplay-lattice-uniform-cover-census-v1"
MANIFEST_SCHEMA = "connectplay-lattice-cover-manifest-v1"
PROBLEM_SCHEMA_V1 = "connectplay-lattice-cover-problem-v1"
PROBLEM_SCHEMA_V2 = "connectplay-lattice-cover-problem-v2"
RESULT_SCHEMA = "connectplay-lattice-cover-search-result-v1"
EXPECTED_CENSUS_SHA256 = (
    "44f55373e8d483f69a1696b5bb7e524a67483d25f72816dfe4a28da60228ce88"
)
EXPECTED_SOURCE_AUDITS = {
    "certificates/defense-twelve-shape-capacity-v1/"
    "independent-audit-v1/audit.json": (
        "c2323f62f2e04df7307485c39e853240f6c641bef06bd3a21f56d3269df74068"
    ),
    "certificates/defense-lattice-twelve-capacity-v1/"
    "independent-audit-v1/audit.json": (
        "bfa5eaab34ed883c70d561de6f1947de12e8696172756a971a9a404f509397be"
    ),
    "certificates/defense-lattice-twelve-capacity-v1/"
    "independent-retry-audit-v1/audit.json": (
        "1fbac87ee77630773f60c467ea180e5f9fdc61905ccdf01500a0c8b2eeee71da"
    ),
}
POSITIVE_PROBLEM = (
    ROOT / "certificates/defense-lattice-positive2302-cover-v1/prepared-v1/"
    "period-1x1.json.gz"
)
POSITIVE_PROBLEM_SHA256 = (
    "e9037df207dfaaf2cf1c22e70388e4abd90100a72357f0383cda485ada620183"
)
POSITIVE_PROBLEM_ID = (
    "ad28bdf1b69346eee2e7bb2af131a0a59c011c7aa6c064d293003c02ac22321c"
)
POSITIVE_PRIOR_AUDIT = (
    ROOT / "certificates/defense-lattice-positive2302-cover-v1/"
    "independent-audit-v1/audit.json"
)
POSITIVE_PRIOR_AUDIT_SHA256 = (
    "c445ae00145a4f393d590b09a94df3fde750ae80e158d3bbc45cafb0fdd49d67"
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def object_digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def local_path(path, *, must_exist=True):
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    candidate = candidate.resolve(strict=must_exist)
    candidate.relative_to(ROOT)
    return candidate


def safe_child(parent, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("invalid relative artifact path")
    result = (parent / name).resolve(strict=True)
    result.relative_to(parent)
    return result


def residue(point, lattice):
    x, y = point
    a, b, c = lattice
    quotient = y // c
    return (x - b * quotient) % a, y % c


def hnf_lattices(index=12):
    rows = []
    for a in range(1, index + 1):
        if index % a:
            continue
        c = index // a
        rows.extend((a, b, c) for b in range(a))
    return tuple(rows)


def hnf_witnesses(cells):
    return tuple(
        lattice
        for lattice in hnf_lattices()
        if len({residue(cell, lattice) for cell in cells}) == len(cells)
    )


def independent_lines(cells, lattice, length=7):
    """Build the 48 uniform quotient clauses without LatticeTiling."""
    representatives = {
        residue(cell, lattice): (index, cell)
        for index, cell in enumerate(cells)
    }
    if len(cells) != 12 or len(representatives) != 12:
        raise ValueError("shape is not an index-12 lattice transversal")
    a, b, c = lattice

    def owner(point):
        index, representative = representatives[residue(point, lattice)]
        dy = point[1] - representative[1]
        if dy % c:
            raise ValueError("owner vertical coordinate differs")
        n = dy // c
        dx = point[0] - representative[0] - b * n
        if dx % a:
            raise ValueError("owner horizontal coordinate differs")
        m = dx // a
        if (representative[0] + a * m + b * n,
                representative[1] + c * n) != point:
            raise ValueError("owner reconstruction differs")
        return (m, n), index

    raw = []
    for start in cells:
        for dx, dy in DIRECTIONS:
            parts = {}
            for offset in range(length):
                tile, index = owner(
                    (start[0] + offset * dx, start[1] + offset * dy)
                )
                parts[tile] = parts.get(tile, 0) | 1 << index
            # A uniform policy sees only the mask. Repeated equal masks from
            # different tiles therefore denote the same Boolean variable.
            masks = {mask for mask in parts.values() if mask.bit_count() >= 2}
            raw.append(tuple((0, mask) for mask in sorted(masks)))
    if len(raw) != 48:
        raise ValueError("uniform quotient does not have 48 rooted lines")
    lines = tuple(sorted(set(raw)))
    pool = tuple(sorted({item for line in lines for item in line}))
    return tuple(raw), lines, pool


def cnf_unsat(lines, cores):
    pool = sorted({item for line in lines for item in line})
    variables = {
        item: z3.Bool(f"x_{item[0]}_{item[1]}")
        for item in pool
    }
    solver = z3.Solver()
    solver.set(random_seed=0)
    for line in lines:
        solver.add(z3.Or([variables[item] for item in line]))
    attack_clauses = 0
    for core in cores:
        for kind in core["kinds"]:
            terms = [(kind, target) for target in core["targets"]]
            if any(item not in variables for item in terms):
                raise ValueError("attack clause uses a non-geometric target")
            solver.add(z3.Or([z3.Not(variables[item]) for item in terms]))
            attack_clauses += 1
    verdict = solver.check()
    if verdict == z3.unknown:
        raise ValueError("independent uniform CNF solver returned unknown")
    return verdict == z3.unsat, len(lines), attack_clauses, len(pool)


def rebuild_scope(census):
    unpruned, unpruned_counts = grow_connected_shapes(lattice_pruning=False)
    pruned, pruned_counts = grow_connected_shapes(lattice_pruning=True)
    filtered = tuple(shape for shape in unpruned if hnf_witnesses(shape))
    if (len(hnf_lattices()) != 28 or len(unpruned) != 63_600
            or len(filtered) != 2_712 or filtered != pruned
            or list(pruned_counts) != census.get("growth_counts")):
        raise ValueError("independent connected-shape scope differs")
    scope = {}
    witnesses = 0
    for shape_class, cells in enumerate(filtered):
        lattices = hnf_witnesses(cells)
        witnesses += len(lattices)
        for lattice in lattices:
            name = (
                f"uniform-{shape_class:04d}-"
                f"hnf-{lattice[0]}-{lattice[1]}-{lattice[2]}"
            )
            scope[name] = (shape_class, cells, lattice)
    if witnesses != 3_228 or len(scope) != witnesses:
        raise ValueError("independent HNF witness count differs")
    return scope, unpruned_counts, pruned_counts


def load_capacity_source(census_row, cells):
    result_path = local_path(census_row["capacity_result"])
    result, result_sha = read_record(
        result_path, census_row["capacity_result_sha256"]
    )
    if (result_sha != census_row["capacity_result_sha256"]
            or tuple(map(tuple, result["problem"]["cells"])) != cells):
        raise ValueError("capacity source belongs to another shape")
    attacks = {
        tuple(sorted(record["targets"])): record
        for record in result["attack_pool"]
    }
    return result_path, result_sha, attacks


def replay_core(core):
    if (set(core) != {"kind", "kinds", "targets", "attack", "checked_states",
                      "source_result_sha256"}
            or core["kind"] != 0 or core["kinds"] != [0]
            or not core["targets"]
            or len(set(core["targets"])) != len(core["targets"])):
        raise ValueError("uniform attack core fields differ")
    replayed = replay_search_certificate(
        12, core["targets"], core["attack"], defender=False
    )
    if replayed != core["checked_states"]:
        raise ValueError("uniform attack certificate replay differs")
    return replayed


def expected_standard_problem(census_row, cells, lattice, lines, pool):
    source_path, source_sha, attacks = load_capacity_source(census_row, cells)
    attack_keys = sorted(attacks, key=lambda row: (len(row), row))
    applicable = [
        targets for targets in attack_keys
        if all((0, target) in pool for target in targets)
    ]
    status = census_row["status"]
    if census_row["source_attack_records"] != len(attacks):
        raise ValueError("census capacity attack count differs")
    if status == "geometric_singletons":
        if (not any(not line for line in lines)
                or census_row["applicable_attacks"] != 0
                or census_row["unsat_core_clauses"] != 1
                or census_row["unsat_core_attack_targets"]
                or census_row["seed_model_targets"] is not None):
            raise ValueError("census singleton obstruction differs")
        selected = []
    elif status == "seed_unsat":
        if (any(not line for line in lines)
                or census_row["applicable_attacks"] != len(applicable)
                or census_row["seed_model_targets"] is not None):
            raise ValueError("census seed-UNSAT fields differ")
        target_rows = [tuple(row) for row in census_row["unsat_core_attack_targets"]]
        if (not target_rows or len(set(target_rows)) != len(target_rows)
                or any(row not in applicable for row in target_rows)
                or not len(target_rows) <= census_row["unsat_core_clauses"]
                <= len(lines) + len(target_rows)):
            raise ValueError("census seed-UNSAT core differs")
        selected = [
            {
                "kind": 0,
                "kinds": [0],
                **attacks[targets],
                "source_result_sha256": source_sha,
            }
            for targets in target_rows
        ]
        if not cnf_unsat(lines, selected)[0]:
            raise ValueError("census attack core is not independently UNSAT")
    else:
        raise ValueError("standard problem has an invalid census status")
    source = {
        "purpose": "uniform full-cover exclusion",
        "shape_class": census_row["shape_class"],
        "lattice": list(lattice),
        "census_sha256": EXPECTED_CENSUS_SHA256,
        "capacity_results": {
            str(source_path.relative_to(ROOT)): source_sha,
        },
    }
    problem = {
        "schema": PROBLEM_SCHEMA_V2,
        "tiling": {
            "cells": [list(cell) for cell in cells],
            "lattice": list(lattice),
            "kind_period": [1, 1],
        },
        "k": 7,
        "line_classes": 48,
        "target_variables": len(pool),
        "seed_cores": selected,
        "window": None,
        "source": source,
    }
    problem["problem_sha256"] = object_digest(problem)
    return problem, attacks, source_sha


def validate_seed_sat(census_row, lines, pool, attacks):
    applicable = [
        targets
        for targets in sorted(attacks, key=lambda row: (len(row), row))
        if all((0, target) in pool for target in targets)
    ]
    selected = set(census_row["seed_model_targets"])
    if (census_row["source_attack_records"] != len(attacks)
            or census_row["applicable_attacks"] != len(applicable)
            or census_row["unsat_core_clauses"] != 0
            or census_row["unsat_core_attack_targets"]
            or any(not any(mask in selected for _, mask in line) for line in lines)
            or any(all(target in selected for target in targets)
                   for targets in applicable)):
        raise ValueError("census seed-SAT witness differs")


def rebuild_positive_problem(census_row, cells, lattice, lines, pool):
    if (census_row["shape_class"] != 2302 or lattice != (6, 3, 2)
            or len(lines) != 37 or len(pool) != 41):
        raise ValueError("unexpected positive census witness")
    census_path, census_source_sha, census_attacks = load_capacity_source(
        census_row, cells
    )
    validate_seed_sat(census_row, lines, pool, census_attacks)
    reference, reference_sha = read_record(
        POSITIVE_PROBLEM, POSITIVE_PROBLEM_SHA256
    )
    if (reference_sha != POSITIVE_PROBLEM_SHA256
            or reference.get("problem_sha256") != POSITIVE_PROBLEM_ID):
        raise ValueError("positive reference problem identity differs")
    sources = reference.get("source", {}).get("capacity_results")
    if not isinstance(sources, dict) or len(sources) != 10:
        raise ValueError("positive capacity-source catalog differs")
    attacks = {}
    source_files = {}
    for relative, expected_sha in sources.items():
        source_path = local_path(relative)
        result, actual_sha = read_record(source_path, expected_sha)
        if (actual_sha != expected_sha
                or tuple(map(tuple, result["problem"]["cells"])) != cells):
            raise ValueError("positive capacity source differs")
        source_files[str(source_path.relative_to(ROOT))] = actual_sha
        for witness in result["attack_pool"]:
            key = frozenset(witness["targets"])
            attacks.setdefault(key, (witness, actual_sha))
    minimal = []
    for key in sorted(attacks, key=lambda item: (len(item), tuple(sorted(item)))):
        if not any(old <= key for old in minimal):
            minimal.append(key)
    rebuilt = [
        {
            "kind": 0,
            "kinds": [0],
            **attacks[key][0],
            "source_result_sha256": attacks[key][1],
        }
        for key in minimal
    ]
    if (len(rebuilt) != 1_207 or reference["seed_cores"] != rebuilt
            or reference["tiling"] != {
                "cells": [list(cell) for cell in cells],
                "lattice": list(lattice),
                "kind_period": [1, 1],
            }
            or reference["k"] != 7 or reference["line_classes"] != 48
            or reference["target_variables"] != len(pool)):
        raise ValueError("positive 1207-core expansion differs")
    prior_audit, prior_audit_sha = read_record(
        POSITIVE_PRIOR_AUDIT, POSITIVE_PRIOR_AUDIT_SHA256
    )
    prior_row = next(
        row for row in prior_audit.get("cases", [])
        if row.get("name") == "period-1x1"
    )
    if (prior_audit.get("verified") is not True
            or prior_audit_sha != POSITIVE_PRIOR_AUDIT_SHA256
            or prior_row["problem_file_sha256"] != POSITIVE_PROBLEM_SHA256
            or prior_row["problem_sha256"] != POSITIVE_PROBLEM_ID
            or prior_row["status"] != "excluded_local_games"):
        raise ValueError("prior positive cold audit differs")
    # The copied reference uses an earlier byte-identical class-2302 result.
    if (str(census_path.relative_to(ROOT)) not in sources
            and census_source_sha not in sources.values()):
        raise ValueError("positive census source is absent from expansion")
    return reference, source_files, prior_audit_sha, prior_row["result_sha256"]


def validate_census_row(row, shape_class, lattice, lines, pool):
    required = {
        "shape_class", "lattice", "status", "line_classes", "target_variables",
        "source_attack_records", "applicable_attacks", "unsat_core_clauses",
        "unsat_core_attack_targets", "seed_model_targets", "capacity_result",
        "capacity_result_sha256",
    }
    if (set(row) != required or row["shape_class"] != shape_class
            or row["lattice"] != list(lattice)
            or row["line_classes"] != len(lines)
            or row["target_variables"] != len(pool)):
        raise ValueError("census row differs from independent geometry")


def validate_case_artifacts(arguments):
    source_text, run_text, manifest_row, census_row, scope_row, lifecycle = arguments
    source, run = Path(source_text), Path(run_text)
    name = manifest_row["name"]
    shape_class, cells, lattice = scope_row
    raw_lines, lines, pool = independent_lines(cells, lattice)
    validate_census_row(census_row, shape_class, lattice, lines, pool)
    positive_sources = {}
    positive_prior_audit_sha = None
    prior_positive_result_sha = None
    if census_row["status"] == "seed_sat":
        expected_problem, positive_sources, positive_prior_audit_sha, (
            prior_positive_result_sha
        ) = rebuild_positive_problem(census_row, cells, lattice, lines, pool)
        source_kind = "expanded-positive2302"
        source_sha = census_row["capacity_result_sha256"]
    else:
        expected_problem, _, source_sha = expected_standard_problem(
            census_row, cells, lattice, lines, pool
        )
        source_kind = census_row["status"]
    expected_status = (
        "excluded_singleton_line"
        if source_kind == "geometric_singletons"
        else "excluded_local_games"
    )
    expected_manifest = {
        "name": name,
        "problem": f"{name}.json.gz",
        "file_sha256": manifest_row["file_sha256"],
        "problem_sha256": expected_problem["problem_sha256"],
        "period": [1, 1],
        "line_classes": 48,
        "target_variables": len(pool),
        "seed_cores": len(expected_problem["seed_cores"]),
        "shape_class": shape_class,
        "lattice": list(lattice),
        "source_kind": source_kind,
    }
    if manifest_row != expected_manifest:
        raise ValueError(f"{name}: manifest row differs")
    problem_path = safe_child(source / "prepared", manifest_row["problem"])
    problem, problem_file_sha = read_record(
        problem_path, manifest_row["file_sha256"]
    )
    if (problem != expected_problem or problem_file_sha != manifest_row["file_sha256"]
            or problem["problem_sha256"] != object_digest({
                key: value for key, value in problem.items()
                if key != "problem_sha256"
            })):
        raise ValueError(f"{name}: frozen problem differs")
    replay_states = sum(replay_core(core) for core in problem["seed_cores"])
    unsat, coverage_clauses, attack_clauses, variables = cnf_unsat(
        raw_lines, problem["seed_cores"]
    )
    if not unsat:
        raise ValueError(f"{name}: frozen uniform CNF is not UNSAT")

    case_root = safe_child(run, name)
    summary_path = safe_child(case_root, "summary.json")
    if (lifecycle != {
            **lifecycle,
            "case": name,
            "exit_code": 0,
            "hard_timeout": False,
            "direct_child_reaped": True,
            "summary_sha256": digest(summary_path),
            }):
        raise ValueError(f"{name}: lifecycle differs")
    summary = json.loads(summary_path.read_text())
    result_path = safe_child(case_root, "result.json.gz")
    result, result_sha = read_record(result_path, summary["result_sha256"])
    if (result.get("schema") != RESULT_SCHEMA
            or result.get("problem") != problem
            or result.get("problem_sha256") != problem["problem_sha256"]):
        raise ValueError(f"{name}: result question differs")
    search = result["search"]
    fixed_false = (
        "triple_forks", "centered_forks", "forcing_forks", "recursive_forks",
        "structural_only",
    )
    if (search.get("tiling") != problem["tiling"] or search.get("k") != 7
            or search.get("line_classes") != 48
            or search.get("target_variables") != len(pool)
            or search.get("window") is not None
            or search.get("cores") != problem["seed_cores"]
            or search.get("seed_cores") != len(problem["seed_cores"])
            or search.get("rounds") != 0 or search.get("local_calls") != 0
            or search.get("local_states") != 0
            or search.get("status") != expected_status
            or search.get("certificates")
            or any(search.get(flag) is not False for flag in fixed_false)):
        raise ValueError(f"{name}: result is not the frozen round-zero exclusion")
    verification_path = safe_child(case_root, "verification.json")
    verification, verification_sha = read_record(
        verification_path, summary["verification_sha256"]
    )
    if (verification.get("verified") is not True
            or verification.get("status") != expected_status
            or verification.get("result_sha256") != result_sha
            or verification.get("problem_sha256") != problem["problem_sha256"]
            or verification.get("attack_states") != replay_states
            or verification.get("defense_states") != 0):
        raise ValueError(f"{name}: stored verification differs")
    configuration_path = safe_child(case_root, "configuration.json")
    configuration, configuration_sha = read_record(configuration_path)
    native_sha = digest(source / "native/local_game_residual")
    if (configuration.get("problem_file_sha256") != problem_file_sha
            or configuration.get("problem_sha256") != problem["problem_sha256"]
            or configuration.get("native_sha256") != native_sha):
        raise ValueError(f"{name}: launch configuration differs")
    expected_summary = {
        "status": expected_status,
        "problem_sha256": problem["problem_sha256"],
        "line_classes": 48,
        "target_variables": len(pool),
        "rounds": 0,
        "local_calls": 0,
        "local_states": 0,
        "cores": len(problem["seed_cores"]),
        "seed_cores": len(problem["seed_cores"]),
        "certificates": 0,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "independently_verified": True,
    }
    if ({key: summary.get(key) for key in expected_summary} != expected_summary
            or not isinstance(summary.get("seconds"), (int, float))
            or summary["seconds"] < 0):
        raise ValueError(f"{name}: summary differs")
    if prior_positive_result_sha is not None and result_sha != prior_positive_result_sha:
        raise ValueError("positive rerun result differs from its prior audited result")
    return {
        "name": name,
        "shape_class": shape_class,
        "lattice": list(lattice),
        "source_kind": source_kind,
        "status": expected_status,
        "distinct_coverage_clauses": len(lines),
        "coverage_clauses": coverage_clauses,
        "attack_clauses": attack_clauses,
        "target_variables": variables,
        "seed_cores": len(problem["seed_cores"]),
        "attack_replay_states": replay_states,
        "capacity_result_sha256": source_sha,
        "positive_capacity_sources": positive_sources,
        "positive_prior_audit_sha256": positive_prior_audit_sha,
        "problem_file_sha256": problem_file_sha,
        "problem_sha256": problem["problem_sha256"],
        "configuration_sha256": configuration_sha,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "summary_sha256": digest(summary_path),
    }


def validate_source_audits(census):
    if census.get("source_audits") != EXPECTED_SOURCE_AUDITS:
        raise ValueError("census capacity-audit catalog differs")
    audited_files = {}
    audit_hashes = {}
    for relative, expected_sha in EXPECTED_SOURCE_AUDITS.items():
        path = local_path(relative)
        audit, actual_sha = read_record(path, expected_sha)
        if audit.get("verified") is not True or actual_sha != expected_sha:
            raise ValueError("capacity source audit is not verified")
        audit_hashes[relative] = actual_sha
        for name, file_sha in audit.get("input_files", {}).items():
            old = audited_files.setdefault(name, file_sha)
            if old != file_sha:
                raise ValueError("capacity audits disagree about an input file")
    capacity_sources = {
        row["capacity_result"]: row["capacity_result_sha256"]
        for row in census["rows"]
    }
    if any(audited_files.get(path) != sha for path, sha in capacity_sources.items()):
        raise ValueError("a census capacity source is absent from cold audits")
    return audit_hashes, capacity_sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployment", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--census", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.workers <= 16:
        parser.error("one to sixteen workers required")
    source = local_path(args.deployment) / "source"
    source = local_path(source)
    run = local_path(args.run)
    census_path = local_path(args.census)
    output = local_path(args.output, must_exist=False)
    if output.exists():
        parser.error("a new local output directory is required")
    census, census_sha = read_record(census_path, EXPECTED_CENSUS_SHA256)
    if (census_sha != EXPECTED_CENSUS_SHA256
            or census.get("schema") != CENSUS_SCHEMA
            or census.get("shape_classes") != 2_712
            or census.get("lattice_witnesses") != 3_228
            or census.get("witness_counts") != {
                "geometric_singletons": 1_683,
                "seed_sat": 1,
                "seed_unsat": 1_544,
            }
            or census.get("shape_counts") != {
                "all_seed_excluded": 2_711,
                "has_seed_sat": 1,
            }
            or len(census.get("rows", [])) != 3_228):
        raise ValueError("uniform census identity differs")
    audit_hashes, capacity_sources = validate_source_audits(census)
    scope, unpruned_counts, pruned_counts = rebuild_scope(census)
    census_rows = {}
    for row in census["rows"]:
        lattice = tuple(row["lattice"])
        name = (
            f"uniform-{row['shape_class']:04d}-"
            f"hnf-{lattice[0]}-{lattice[1]}-{lattice[2]}"
        )
        if name in census_rows:
            raise ValueError("duplicate census witness")
        census_rows[name] = row
    if census_rows.keys() != scope.keys():
        raise ValueError("census does not equal the rebuilt shape/HNF scope")

    source_manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    for relative, expected_sha in source_manifest.items():
        if digest(safe_child(source, relative)) != expected_sha:
            raise ValueError("frozen source differs")
    prepared_path = source / "prepared/manifest.json"
    manifest, manifest_sha = read_record(
        prepared_path, source_manifest["prepared/manifest.json"]
    )
    expected_header = {
        "schema": MANIFEST_SCHEMA,
        "scope": "all-index12-uniform-covers",
        "shape_classes": 2_712,
        "lattice_witnesses": 3_228,
        "census": str(census_path.relative_to(ROOT)),
        "census_sha256": census_sha,
        "source_counts": {
            "geometric_singletons": 1_683,
            "seed_unsat": 1_544,
            "expanded-positive2302": 1,
        },
    }
    if ({key: manifest.get(key) for key in expected_header} != expected_header
            or set(manifest) != {*expected_header, "cases"}
            or len(manifest["cases"]) != 3_228):
        raise ValueError("prepared manifest scope differs")
    manifest_rows = {}
    for row in manifest["cases"]:
        if row["name"] in manifest_rows:
            raise ValueError("duplicate prepared case")
        manifest_rows[row["name"]] = row
    if manifest_rows.keys() != scope.keys():
        raise ValueError("prepared manifest does not equal rebuilt scope")

    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lifecycles = {row["case"]: row for row in batch.get("results", [])}
    if (batch.get("schema") != "connectplay-lattice-cover-batch-v1"
            or len(lifecycles) != 3_228 or lifecycles.keys() != scope.keys()
            or not batch.get("all_exit_zero")
            or not batch.get("all_children_reaped")
            or not batch.get("no_hard_timeouts")
            or not batch.get("source_unchanged")
            or any(row.get("exit_code") != 0 or row.get("hard_timeout")
                   or not row.get("direct_child_reaped")
                   for row in lifecycles.values())):
        raise ValueError("batch lifecycle or complete case set differs")
    tasks = [
        (str(source), str(run), manifest_rows[name], census_rows[name],
         scope[name], lifecycles[name])
        for name in sorted(scope)
    ]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        audited = list(
            executor.map(validate_case_artifacts, tasks, chunksize=4)
        )
    counts = Counter(row["source_kind"] for row in audited)
    statuses = Counter(row["status"] for row in audited)
    if (counts != manifest["source_counts"]
            or statuses != {
                "excluded_local_games": 1_545,
                "excluded_singleton_line": 1_683,
            }):
        raise ValueError("cold-audited result classification differs")
    positive = next(row for row in audited if row["shape_class"] == 2302)
    report = {
        "schema": "connectplay-lattice-uniform-cover-independent-audit-v1",
        "verified": True,
        "excluded": True,
        "scope": "all 3228 index-12 translation-lattice witnesses of all 2712 "
                 "connected free twelve-cell shape classes, with one uniform, "
                 "independently safe local target family repeated on every tile",
        "all_connected_free_shapes": 63_600,
        "lattice_shape_classes": 2_712,
        "hnf_lattices": 28,
        "lattice_witnesses": 3_228,
        "unpruned_growth_counts": list(unpruned_counts),
        "pruned_growth_counts": list(pruned_counts),
        "source_counts": dict(sorted(counts.items())),
        "result_counts": dict(sorted(statuses.items())),
        "capacity_source_files": len(capacity_sources),
        "capacity_source_audits": audit_hashes,
        "census_sha256": census_sha,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": manifest_sha,
        "batch_summary_sha256": digest(batch_path),
        "native_sha256": digest(source / "native/local_game_residual"),
        "positive2302": {
            "problem_file_sha256": positive["problem_file_sha256"],
            "problem_sha256": positive["problem_sha256"],
            "capacity_sources": positive["positive_capacity_sources"],
            "prior_audit_sha256": positive["positive_prior_audit_sha256"],
            "seed_cores": positive["seed_cores"],
            "attack_replay_states": positive["attack_replay_states"],
            "result_sha256": positive["result_sha256"],
        },
        "cases": audited,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "This excludes uniform repeated local strategies on the declared "
                    "translation-lattice tilings. It does not exclude heterogeneous "
                    "tile policies, cross-tile responses, non-translation tilings, or "
                    "the unrestricted G7 game.",
    }
    output.mkdir(parents=True)
    report_sha = write_record(output / "audit.json", report)
    print(json.dumps({
        "verified": True,
        "shape_classes": 2_712,
        "lattice_witnesses": len(audited),
        "source_counts": dict(sorted(counts.items())),
        "result_counts": dict(sorted(statuses.items())),
        "audit_sha256": report_sha,
    }), flush=True)


if __name__ == "__main__":
    main()
