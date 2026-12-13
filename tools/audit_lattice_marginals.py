"""Independently audit exact one-site lattice marginal and Farkas records."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path

from connectplay.block_grouped import verify_local_certificate
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_lines(cells, lattice):
    cells = tuple(tuple(point) for point in cells)
    a, b, c = lattice
    if (len(cells) != 12 or len(set(cells)) != 12 or a < 1 or c < 1
            or not 0 <= b < a or a * c != 12):
        raise ValueError("invalid independent lattice geometry")

    def residue(point):
        n = point[1] // c
        return (point[0] - b * n) % a, point[1] % c

    representatives = {residue(cell): (index, cell)
                       for index, cell in enumerate(cells)}
    if len(representatives) != 12:
        raise ValueError("shape is not a lattice transversal")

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
        return (m, n), index

    raw = []
    singleton_lines = []
    for start, direction in product(cells, DIRECTIONS):
        parts = {}
        for offset in range(7):
            point = (start[0] + offset * direction[0],
                     start[1] + offset * direction[1])
            tile, index = owner(point)
            parts[tile] = parts.get(tile, 0) | 1 << index
        ordered = tuple(mask for _, mask in sorted(parts.items()))
        protected = tuple(mask for mask in ordered if mask.bit_count() >= 2)
        raw.append(protected)
        if not protected:
            singleton_lines.append(ordered)
    if len(raw) != 48:
        raise ValueError("independent quotient line count differs")
    return tuple(raw), tuple(singleton_lines)


def independent_system(cells, lattice, attacks):
    lines, singleton_lines = independent_lines(cells, lattice)
    if singleton_lines:
        raise ValueError("singleton geometry does not have a marginal system")
    variables = tuple(sorted({mask for line in lines for mask in line}))
    pool = set(variables)
    attacks = tuple(sorted({tuple(sorted(set(row))) for row in attacks},
                           key=lambda row: (len(row), row)))
    if any(not row or any(mask not in pool for mask in row) for row in attacks):
        raise ValueError("independent marginal attacks differ")
    constraints = {}

    def add(key, relation, coefficients, rhs):
        coefficients = {mask: coefficient for mask, coefficient in coefficients.items()
                        if coefficient}
        if key in constraints:
            raise ValueError("duplicate independent constraint key")
        constraints[key] = relation, coefficients, Fraction(rhs)

    for mask in variables:
        add(f"lower:{mask}", "le", {mask: -1}, 0)
        add(f"upper:{mask}", "le", {mask: 1}, 1)
    for smaller in variables:
        for larger in variables:
            if smaller != larger and smaller & larger == smaller:
                add(f"upward:{smaller}:{larger}", "le",
                    {smaller: 1, larger: -1}, 0)
    for index, attack in enumerate(attacks):
        add(f"attack:{index}", "le", {mask: 1 for mask in attack},
            len(attack) - 1)
    for index, line in enumerate(lines):
        add(f"line:{index}", "eq", dict(Counter(line)), 1)
    return variables, attacks, constraints


def value_map(record, variables):
    if (not isinstance(record, list)
            or any(not isinstance(row, list) or len(row) != 3 for row in record)):
        raise ValueError("invalid exact feasible point")
    values = {}
    for mask, numerator, denominator in record:
        if (type(mask) is not int or type(numerator) is not int
                or type(denominator) is not int or denominator <= 0 or mask in values):
            raise ValueError("invalid exact feasible coordinate")
        values[mask] = Fraction(numerator, denominator)
    if set(values) != set(variables):
        raise ValueError("feasible point variable set differs")
    return values


def verify_feasible(record, variables, constraints):
    values = value_map(record, variables)
    for relation, coefficients, rhs in constraints.values():
        lhs = sum(coefficient * values[mask]
                  for mask, coefficient in coefficients.items())
        if ((relation == "le" and lhs > rhs)
                or (relation == "eq" and lhs != rhs)):
            raise ValueError("stored rational point violates a marginal constraint")


def verify_farkas(record, variables, constraints):
    if (not isinstance(record, dict)
            or set(record) != {"terms", "rhs_numerator", "rhs_denominator"}
            or not isinstance(record["terms"], list)):
        raise ValueError("invalid exact Farkas record")
    total = {mask: Fraction() for mask in variables}
    rhs = Fraction()
    used_attacks = set()
    seen = set()
    for term in record["terms"]:
        if (not isinstance(term, dict)
                or set(term) != {"constraint", "numerator", "denominator"}):
            raise ValueError("invalid Farkas term")
        key = term["constraint"]
        if (key in seen or key not in constraints
                or type(term["numerator"]) is not int
                or type(term["denominator"]) is not int
                or term["denominator"] <= 0):
            raise ValueError("unknown, repeated or malformed Farkas term")
        seen.add(key)
        multiplier = Fraction(term["numerator"], term["denominator"])
        relation, coefficients, bound = constraints[key]
        if not multiplier or (relation == "le" and multiplier < 0):
            raise ValueError("invalid Farkas multiplier sign")
        for mask, coefficient in coefficients.items():
            total[mask] += multiplier * coefficient
        rhs += multiplier * bound
        if key.startswith("attack:"):
            used_attacks.add(int(key.split(":")[1]))
    if any(total.values()) or rhs >= 0:
        raise ValueError("Farkas combination does not prove 0 <= negative")
    if rhs != Fraction(record["rhs_numerator"], record["rhs_denominator"]):
        raise ValueError("stored Farkas right-hand side differs")
    return used_attacks, rhs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proofs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    proof_root = args.proofs.resolve(strict=True)
    manifest_path = proof_root / "manifest.json"
    manifest, manifest_sha = read_record(manifest_path)
    if (manifest.get("schema") != "connectplay-lattice-one-site-marginal-manifest-v1"
            or manifest.get("capacity_at_most_48_shape_classes") != 2709
            or manifest.get("capacity_at_most_48_lattice_witnesses") != 3225):
        raise ValueError("marginal proof manifest scope differs")
    census_path = ROOT / manifest["census"]["path"]
    shape_path = ROOT / manifest["shape_manifest"]["path"]
    census, census_sha = read_record(census_path, manifest["census"]["sha256"])
    shapes_record, shape_sha = read_record(
        shape_path, manifest["shape_manifest"]["sha256"]
    )
    if census_sha != manifest["census"]["sha256"] or shape_sha != (
            manifest["shape_manifest"]["sha256"]):
        raise ValueError("marginal input identity differs")
    audited_input_files = {}
    for name, expected in manifest["source_audits"].items():
        audit, _ = read_record(ROOT / name, expected)
        if audit.get("verified") is not True:
            raise ValueError("upstream source audit is not verified")
        audited_input_files.update(audit.get("input_files", {}))
    shapes = {row["class_index"]: row for row in shapes_record["shapes"]}
    census_rows = {
        (row["shape_class"], tuple(row["lattice"])): row for row in census["rows"]
        if row["shape_class"] not in set(manifest["excluded_capacity_49_shape_classes"])
    }
    cases = {(row["shape_class"], tuple(row["lattice"])): row
             for row in manifest["cases"]}
    if census_rows.keys() != cases.keys() or len(cases) != 3225:
        raise ValueError("marginal cases do not bind the census rows")

    source_cache = {}
    replay_cache = {}
    audited = []
    counts = Counter()
    by_shape = defaultdict(list)
    replay_states = 0
    for sequence, key in enumerate(sorted(cases)):
        case = cases[key]
        census_row = census_rows[key]
        shape = shapes[case["shape_class"]]
        if (case["cells"] != shape["cells"]
                or case["census_sha256"] != census_sha
                or case["capacity_result"] != census_row["capacity_result"]
                or case["capacity_result_sha256"]
                != census_row["capacity_result_sha256"]
                or audited_input_files.get(case["capacity_result"])
                != case["capacity_result_sha256"]):
            raise ValueError("marginal case source binding differs")
        lines, singleton_lines = independent_lines(case["cells"], case["lattice"])
        status = case["status"]
        used_attack_count = 0
        proof_sha = None
        farkas_rhs = None
        if status == "geometric_singletons":
            if (census_row["status"] != status or not singleton_lines
                    or case["proof_file"] is not None
                    or case["proof_file_sha256"] is not None):
                raise ValueError("singleton obstruction record differs")
            for singleton_line in singleton_lines:
                if any(mask.bit_count() != 1 for mask in singleton_line):
                    raise ValueError("claimed singleton line has a larger intersection")
                for mask in singleton_line:
                    cell = mask.bit_length() - 1
                    if verify_local_certificate(
                            12, [mask], [[0, 0, cell]], False) != 1:
                        raise ValueError("singleton attack replay differs")
        else:
            if census_row["status"] != "seed_unsat":
                raise ValueError("a marginal system came from another census status")
            proof_path = (proof_root / case["proof_file"]).resolve(strict=True)
            if not proof_path.is_relative_to(proof_root):
                raise ValueError("marginal proof escaped its immutable directory")
            proof, proof_sha = read_record(proof_path, case["proof_file_sha256"])
            attacks = census_row["unsat_core_attack_targets"]
            variables, attacks, constraints = independent_system(
                case["cells"], case["lattice"], attacks
            )
            if (proof.get("schema")
                    != "connectplay-lattice-one-site-marginal-proof-v1"
                    or proof["census_sha256"] != census_sha
                    or proof["shape_class"] != case["shape_class"]
                    or proof["cells"] != case["cells"]
                    or proof["lattice"] != case["lattice"]
                    or proof["capacity_result_sha256"]
                    != case["capacity_result_sha256"]
                    or proof["variables"] != list(variables)
                    or proof["attack_targets"] != [list(row) for row in attacks]
                    or proof["raw_line_orbits"] != len(lines)
                    or proof["status"] != status):
                raise ValueError("marginal proof does not bind independent geometry")
            if status == "marginal_feasible":
                if proof["certificate"] is not None:
                    raise ValueError("feasible marginal also contains a Farkas proof")
                verify_feasible(proof["feasible_values"], variables, constraints)
            elif status == "marginal_infeasible":
                if proof["feasible_values"] is not None:
                    raise ValueError("infeasible marginal also contains a feasible point")
                used_attacks, farkas_rhs = verify_farkas(
                    proof["certificate"], variables, constraints
                )
                used_attack_count = len(used_attacks)
                source_key = case["capacity_result_sha256"]
                if source_key not in source_cache:
                    result_path = (ROOT / case["capacity_result"]).resolve(strict=True)
                    if not result_path.is_relative_to(ROOT.resolve()):
                        raise ValueError("capacity result escaped the project root")
                    result, result_sha = read_record(result_path, source_key)
                    if (result_sha != source_key
                            or result["problem"]["cells"] != case["cells"]):
                        raise ValueError("capacity result geometry differs")
                    source_cache[source_key] = {
                        tuple(sorted(set(record["targets"]))): record
                        for record in result["attack_pool"]
                    }
                source_attacks = source_cache[source_key]
                for attack_index in used_attacks:
                    targets = attacks[attack_index]
                    replay_key = source_key, targets
                    if replay_key not in replay_cache:
                        if targets not in source_attacks:
                            raise ValueError("Farkas attack is absent from its source result")
                        record = source_attacks[targets]
                        checked = verify_local_certificate(
                            12, record["targets"], record["attack"], False
                        )
                        if checked != record["checked_states"]:
                            raise ValueError("Farkas attack replay count differs")
                        replay_cache[replay_key] = checked
                        replay_states += checked
            else:
                raise ValueError("unknown marginal proof status")
        counts[status] += 1
        by_shape[case["shape_class"]].append(status)
        audited.append({
            "shape_class": case["shape_class"], "lattice": case["lattice"],
            "status": status, "proof_file_sha256": proof_sha,
            "used_attack_records": used_attack_count,
            "farkas_rhs": None if farkas_rhs is None else [
                farkas_rhs.numerator, farkas_rhs.denominator
            ],
        })
        if (sequence + 1) % 250 == 0:
            print(json.dumps({"audited_witnesses": sequence + 1,
                              "counts": dict(counts)}), flush=True)
    shape_counts = Counter()
    for statuses in by_shape.values():
        excluded = all(status in {"geometric_singletons", "marginal_infeasible"}
                       for status in statuses)
        shape_counts["marginal_excluded" if excluded else "marginal_survivor"] += 1
    if (dict(sorted(counts.items())) != manifest["witness_counts"]
            or dict(sorted(shape_counts.items())) != manifest["shape_counts"]):
        raise ValueError("audited marginal totals differ from the manifest")
    args.output.mkdir(parents=True)
    report = {
        "schema": "connectplay-lattice-one-site-marginal-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "census_sha256": census_sha,
        "shape_manifest_sha256": shape_sha,
        "witness_counts": dict(sorted(counts.items())),
        "shape_counts": dict(sorted(shape_counts.items())),
        "unique_replayed_attacks": len(replay_cache),
        "attack_replay_states": replay_states,
        "cases": audited,
        "theorem_scope": "arbitrary heterogeneous and nonperiodic independently safe "
                         "local target families on each fixed index-12 translation tiling",
        "boundary": "The marginal-survivor rows are necessary-condition survivors, not "
                    "full defenses.",
        "current_auditor_sha256": digest(Path(__file__)),
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "witness_counts": dict(counts),
                      "shape_counts": dict(shape_counts),
                      "unique_replayed_attacks": len(replay_cache),
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
