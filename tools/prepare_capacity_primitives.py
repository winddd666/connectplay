"""Build complete elementary attacks and merge only independently replayed source results."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_grouped import verify_local_certificate
from connectplay.capacity_primitives import attack_antichain, construct_attack, primitive_families
from connectplay.local_capacity import (
    attack_clause,
    capacity_model,
    digest,
    verify_capacity_problem,
    verify_capacity_result,
)
from tools.prepare_anchored_coverage import read_bound, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_binding", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--binding-sha256", required=True)
    parser.add_argument("--seconds", type=float, default=300)
    args = parser.parse_args()
    if args.output.exists() or args.seconds <= 0:
        parser.error("a new output and a positive preparation budget are required")
    binding, binding_sha = read_bound(args.input_binding, args.binding_sha256)
    matrix, matrix_sha = read_bound(Path(binding["matrix"]["path"]), binding["matrix"]["sha256"])
    base = Path(binding["matrix"]["path"]).resolve().parent
    args.output.mkdir(parents=True)
    (args.output / "primitive-attacks").mkdir()
    started = monotonic()
    families, witnesses, sources, audit = {}, {}, [], []

    def register(witness, origin):
        fingerprint = digest(witness)
        item = witnesses.setdefault(fingerprint, {"witness": witness,
                                                 "fingerprint_sha256": fingerprint,
                                                 "sources": []})
        item["sources"].append(origin)

    for row in matrix["cases"]:
        problem, sha = read_bound(base / row["problem"]["path"], row["problem"]["sha256"])
        masks = verify_capacity_problem(problem)
        primitive = primitive_families(masks)
        counts = Counter(item["kind"] for item in primitive.values())
        expected = {0: (166, 568), 2: (121, 748)}[row["universe_index"]]
        if (counts["overlapping_pairs"], counts["two_pairs_and_triple"]) != expected:
            raise ValueError("complete elementary-family enumeration differs")
        for targets, item in primitive.items():
            entry = families.setdefault(targets, {**item, "sources": []})
            entry["sources"].append({"universe_index": row["universe_index"],
                                     "problem_file_sha256": sha,
                                     "problem_sha256": problem["problem_sha256"]})
        audit.append({"universe_index": row["universe_index"], "counts": dict(counts),
                      "problem_sha256": problem["problem_sha256"]})
    with (args.output / "primitive-events.jsonl").open("x", buffering=1) as events:
        for targets, item in sorted(families.items()):
            if monotonic() - started >= args.seconds:
                raise TimeoutError("bounded primitive preparation; completed proofs remain saved")
            witness = construct_attack(24, targets, item["plan"])
            # A direct replay is required for every constructed 24-cell proof.
            if verify_local_certificate(24, targets, witness["attack"], False) != (
                    witness["checked_states"]):
                raise ValueError("primitive replay mismatch")
            name = "primitive-attacks/" + digest(witness) + ".json.gz"
            sha = write_record(args.output / name, witness)
            origin = {"kind": "complete_primitive", "family": list(targets),
                      "construction": item, "proof_file": name, "proof_file_sha256": sha}
            register(witness, origin)
            events.write(json.dumps(origin, separators=(",", ":")) + "\n")
    primitive_states = sum(item["witness"]["checked_states"] for item in witnesses.values())
    for source in binding["results"]:
        result, sha = read_bound(Path(source["path"]), source["sha256"])
        prior, report_sha = read_bound(Path(source["verification_path"]),
                                       source["verification_sha256"])
        if (not prior["verified"] or prior["result_sha256"] != sha
                or prior["problem_sha256"] != result["problem_sha256"]
                or result["problem_sha256"] != source["problem_sha256"]
                or result["problem"]["size"] != 24):
            raise ValueError("source independent replay is not bound to this full result")
        replay = verify_capacity_result(result, max_solver_seconds=30)
        sources.append({**source, "independent_replay_sha256": report_sha,
                        "fresh_replay": replay})
        write_record(args.output / ("source-replay-" + str(len(sources)) + ".json"),
                     sources[-1])
        for index, witness in enumerate(result["attack_pool"]):
            register(witness, {"kind": "replayed_capacity_result", "result_sha256": sha,
                               "verification_sha256": report_sha, "attack_pool_index": index})
        if monotonic() - started >= args.seconds:
            raise TimeoutError("bounded source preparation; primitive proofs remain saved")
    by_family = {}
    for item in witnesses.values():
        family = tuple(sorted(set(item["witness"]["targets"])))
        previous = by_family.get(family)
        if previous is None or (item["witness"]["checked_states"], item["fingerprint_sha256"]) < (
                previous["witness"]["checked_states"], previous["fingerprint_sha256"]):
            by_family[family] = item
    retained, implications = attack_antichain(by_family)
    pool = {"schema": "connectplay-capacity-replayed-antichain-v1", "size": 24,
            "binding_sha256": binding_sha, "sources": sources,
            "attacks": [by_family[family] for family in retained],
            "primitive_family_count": len(families), "primitive_replay_states": primitive_states,
            "source_target_family_count": len(by_family), "retained_family_count": len(retained),
            "implication_rule": "for every retained attack target a, some source attack target b "
                                "is a subset of a; thus protection of source implies protection "
                                "of retained, and the retained negative cut implies the source cut"}
    pool_sha = write_record(args.output / "attacks.json.gz", pool)
    index_sha = write_record(args.output / "implication-index.json.gz", {
        "rule": pool["implication_rule"], "entries": [
            {"source_targets": list(family), "retained_targets": list(stronger),
             "retained_witness_sha256": by_family[stronger]["fingerprint_sha256"]}
            for family, stronger in sorted(implications.items())]})
    for row in [*matrix["cases"], *matrix["controls"]]:
        value, _ = read_bound(base / row["problem"]["path"], row["problem"]["sha256"])
        destination = args.output / row["problem"]["path"]
        if not destination.exists():
            actual = write_record(destination, value)
            if actual != row["problem"]["sha256"]:
                raise ValueError("prepared problem bytes changed unexpectedly")
    initial, _ = read_bound(base / matrix["files"]["initial"]["path"],
                            matrix["files"]["initial"]["sha256"])
    initial_sha = write_record(args.output / "initial.json", initial)
    matrix["files"] = {"initial": {"path": "initial.json", "sha256": initial_sha},
                       "attacks": {"path": "attacks.json.gz", "sha256": pool_sha}}
    # Fresh necessary preflights include every retained replayed attack; no heuristic cuts.
    for row in matrix["cases"]:
        problem, _ = read_bound(args.output / row["problem"]["path"], row["problem"]["sha256"])
        solver, variables = capacity_model(problem)
        solver.add([attack_clause(variables, item["witness"]["targets"])
                    for item in pool["attacks"]])
        solver.set(timeout=10_000)
        verdict = solver.check()
        row["necessary_preflight"] = str(verdict)
        row["local_oracle_calls"] = 0
        if verdict == z3.unsat:
            row["proof_basis"] = "complete capacity universe and fully replayed attacks"
    matrix.update(preparation={"source_matrix_sha256": matrix_sha,
                               "binding_sha256": binding_sha,
                               "primitive_counts": audit,
                               "primitive_union_count": len(families),
                               "source_target_family_count": len(by_family),
                               "retained_family_count": len(retained),
                               "implication_index_sha256": index_sha,
                               "seconds": round(monotonic() - started, 3),
                               "pid": os.getpid(), "session": os.getsid(0)},
                  scope="complete scalar capacity>=89 universes0/2 with replayed primitive "
                        "and first-batch attacks; model initial phase is only a preference")
    final_sha = write_record(args.output / "matrix.json", matrix)
    print(json.dumps({"matrix_sha256": final_sha, "preparation": matrix["preparation"],
                      "preflights": [row["necessary_preflight"] for row in matrix["cases"]]}),
          flush=True)


if __name__ == "__main__":
    main()
