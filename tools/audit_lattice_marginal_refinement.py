"""Cold-audit full-attack-pool one-site marginal refinements."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from connectplay.block_grouped import verify_local_certificate
from connectplay.immutable_records import read_record, write_record
from tools.audit_lattice_marginals import (
    independent_lines,
    independent_system,
    verify_farkas,
    verify_feasible,
)

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_attacks(records, pool):
    rows = sorted({tuple(sorted(set(record["targets"]))) for record in records},
                  key=lambda row: (len(row), row))
    if any(not row for row in rows):
        raise ValueError("empty source attack target family")
    return tuple(row for row in rows if all(mask in pool for mask in row))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proofs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    proof_root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(proof_root / "manifest.json")
    if (manifest.get("schema")
            != "connectplay-lattice-one-site-full-pool-manifest-v1"
            or manifest.get("input_witnesses") != 226
            or manifest.get("input_shape_classes") != 143):
        raise ValueError("full-pool marginal manifest scope differs")
    parent_path = ROOT / manifest["parent_proofs"]["path"]
    parent, parent_sha = read_record(
        parent_path, manifest["parent_proofs"]["sha256"]
    )
    parent_audit, parent_audit_sha = read_record(
        ROOT / manifest["parent_audit"]["path"],
        manifest["parent_audit"]["sha256"],
    )
    if (parent_sha != manifest["parent_proofs"]["sha256"]
            or parent_audit_sha != manifest["parent_audit"]["sha256"]
            or parent_audit.get("verified") is not True
            or parent_audit.get("proof_manifest_sha256") != parent_sha):
        raise ValueError("full-pool parent proof binding differs")
    parent_cases = {
        (row["shape_class"], tuple(row["lattice"])): row
        for row in parent["cases"] if row["status"] == "marginal_feasible"
    }
    cases = {(row["shape_class"], tuple(row["lattice"])): row
             for row in manifest["cases"]}
    if cases.keys() != parent_cases.keys() or len(cases) != 226:
        raise ValueError("full-pool cases differ from parent survivors")

    counts = Counter()
    by_shape = defaultdict(list)
    audited = []
    replay_cache = {}
    replay_states = 0
    for sequence, key in enumerate(sorted(cases)):
        case = cases[key]
        parent_case = parent_cases[key]
        if (case["cells"] != parent_case["cells"]
                or case["capacity_result"] != parent_case["capacity_result"]
                or case["capacity_result_sha256"]
                != parent_case["capacity_result_sha256"]):
            raise ValueError("full-pool case differs from parent")
        source, source_sha = read_record(
            ROOT / case["capacity_result"], case["capacity_result_sha256"]
        )
        if (source_sha != case["capacity_result_sha256"]
                or source["problem"]["cells"] != case["cells"]):
            raise ValueError("full-pool capacity source differs")
        lines, singleton_lines = independent_lines(case["cells"], case["lattice"])
        if singleton_lines:
            raise ValueError("parent marginal survivor gained singleton geometry")
        pool = {mask for line in lines for mask in line}
        attacks = canonical_attacks(source["attack_pool"], pool)
        variables, attacks, constraints = independent_system(
            case["cells"], case["lattice"], attacks
        )
        proof_path = (proof_root / case["proof_file"]).resolve(strict=True)
        if not proof_path.is_relative_to(proof_root):
            raise ValueError("full-pool proof escaped its directory")
        proof, proof_sha = read_record(proof_path, case["proof_file_sha256"])
        if (proof.get("schema") != "connectplay-lattice-one-site-full-pool-proof-v1"
                or proof["parent_proof_manifest_sha256"] != parent_sha
                or proof["parent_audit_sha256"] != parent_audit_sha
                or proof["shape_class"] != case["shape_class"]
                or proof["cells"] != case["cells"]
                or proof["lattice"] != case["lattice"]
                or proof["capacity_result_sha256"] != source_sha
                or proof["variables"] != list(variables)
                or proof["attack_targets"] != [list(row) for row in attacks]
                or proof["source_attack_records"]
                != len({tuple(sorted(set(row["targets"])))
                        for row in source["attack_pool"]})
                or proof["applicable_attack_records"] != len(attacks)
                or proof["status"] != case["status"]):
            raise ValueError("full-pool proof identity differs")
        status = proof["status"]
        used_attacks = set()
        rhs = None
        if status == "marginal_feasible":
            if proof["certificate"] is not None:
                raise ValueError("feasible full-pool proof has a Farkas certificate")
            verify_feasible(proof["feasible_values"], variables, constraints)
        elif status == "marginal_infeasible":
            if proof["feasible_values"] is not None:
                raise ValueError("infeasible full-pool proof has a feasible point")
            used_attacks, rhs = verify_farkas(
                proof["certificate"], variables, constraints
            )
            source_attacks = {
                tuple(sorted(set(row["targets"]))): row
                for row in source["attack_pool"]
            }
            for index in used_attacks:
                targets = attacks[index]
                cache_key = source_sha, targets
                if cache_key not in replay_cache:
                    record = source_attacks.get(targets)
                    if record is None:
                        raise ValueError("used full-pool attack is absent from source")
                    checked = verify_local_certificate(
                        12, record["targets"], record["attack"], False
                    )
                    if checked != record["checked_states"]:
                        raise ValueError("used full-pool attack replay differs")
                    replay_cache[cache_key] = checked
                    replay_states += checked
        else:
            raise ValueError("invalid full-pool marginal status")
        counts[status] += 1
        by_shape[case["shape_class"]].append(status)
        audited.append({
            "shape_class": case["shape_class"], "lattice": case["lattice"],
            "status": status, "proof_file_sha256": proof_sha,
            "used_attack_records": len(used_attacks),
            "farkas_rhs": None if rhs is None else [rhs.numerator, rhs.denominator],
        })
        if (sequence + 1) % 25 == 0:
            print(json.dumps({"audited": sequence + 1,
                              "counts": dict(counts)}), flush=True)
    shape_counts = Counter()
    for statuses in by_shape.values():
        shape_counts[
            "full_pool_survivor" if "marginal_feasible" in statuses
            else "newly_excluded"
        ] += 1
    if (dict(sorted(counts.items())) != manifest["witness_counts"]
            or dict(sorted(shape_counts.items())) != manifest["shape_counts"]):
        raise ValueError("full-pool audited totals differ")
    args.output.mkdir(parents=True)
    report = {
        "schema": "connectplay-lattice-one-site-full-pool-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "parent_proof_manifest_sha256": parent_sha,
        "parent_audit_sha256": parent_audit_sha,
        "witness_counts": dict(sorted(counts.items())),
        "shape_counts": dict(sorted(shape_counts.items())),
        "unique_replayed_attacks": len(replay_cache),
        "attack_replay_states": replay_states,
        "cases": audited,
        "boundary": "Full-pool marginal survivors remain necessary-condition survivors.",
        "current_auditor_sha256": digest(Path(__file__)),
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "witness_counts": dict(counts),
                      "shape_counts": dict(shape_counts),
                      "unique_replayed_attacks": len(replay_cache),
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
