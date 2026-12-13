"""Prepare two complete physical intersection universes and bounded native controls."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path

from connectplay.block_grouped import verify_defense, verify_local_certificate
from connectplay.local_capacity import (
    attack_clause,
    capacity_model,
    capacity_report,
    digest,
    make_capacity_problem,
)
from tools.prepare_anchored_coverage import read_bound, write_record

CATALOG = "certificates/defense-policy-capacity-v1/capacity-target-universes.json"
CATALOG_SHA = "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245"
INITIAL = "certificates/defense-policy-capacity-v1/safe-initial/old-policy-012.json"
INITIAL_SHA = "2482df424e263ceb91597534afd7df4fcde0d396c7804c32ef0286169b46eaa7"
ATTACKS = [
    ("certificates/defense-policy-capacity-v1/replayed-old-attacks.json",
     "21f4d182ff909ec170f334dd2f97e4be77abca7a7e3f1a49a866d7448900d67d"),
    ("certificates/defense-enhanced-037-1x2-v1/deployment-amax77/"
     "terminal-small-attack-pool.json.gz",
     "61196387464fd4094d3d332439c6b698265ab24f07ce4cf7b4585bbd5d63f874")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.nice(19)
    os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[:2]))
    catalog, catalog_sha = read_bound(Path(CATALOG), CATALOG_SHA)
    initial, initial_sha = read_bound(Path(INITIAL), INITIAL_SHA)
    if initial["size"] != 24 or len(initial["certificates"]) != 1:
        raise ValueError("unexpected capacity initial certificate")
    cert = initial["certificates"][0]
    checked_initial = verify_defense(24, cert)
    witnesses, sources = {}, []
    replayed_states = 0
    for name, sha in ATTACKS:
        pool, checked_sha = read_bound(Path(name), sha)
        if pool["size"] != 24:
            raise ValueError("non-24-cell refutation cannot enter the capacity oracle")
        sources.append({"path": name, "sha256": checked_sha})
        for item in pool["attacks"]:
            original = item.get("witness", item)
            witness = {key: original[key] for key in ("targets", "attack", "checked_states")}
            checked = verify_local_certificate(24, witness["targets"], witness["attack"], False)
            replayed_states += checked
            if checked != witness["checked_states"]:
                raise ValueError("reused capacity attack state count differs")
            witnesses[digest(witness)] = witness
    args.output.mkdir(parents=True)
    files = {}
    with (args.output / "initial.json").open("xb") as stream:
        stream.write(Path(INITIAL).read_bytes())
    files["initial"] = {"path": "initial.json", "sha256": initial_sha}
    pool = {"schema": "connectplay-local-attack-pool-v1", "size": 24,
            "witnesses": list(witnesses.values()), "sources": sources,
            "independently_replayed_states": replayed_states}
    files["attacks"] = {"path": "attacks.json.gz", "sha256": write_record(
        args.output / "attacks.json.gz", pool)}
    rows = []
    for index in (0, 2):
        universe = catalog["universes"][index]
        occurrence_index = universe["occurrence_indices"][0]
        occurrence = catalog["physical_occurrences"][occurrence_index]
        source = {key: occurrence[key] for key in (
            "geometry_index", "name", "kind", "tile", "tiling", "parent_sha256", "parent_path")}
        source.update(catalog_sha256=catalog_sha, universe_index=index,
                      universe_identity_sha256=universe["identity_sha256"],
                      physical_occurrence_index=occurrence_index,
                      independent_catalog_verification_sha256=catalog[
                          "independent_verification_sha256"])
        problem = make_capacity_problem(occurrence["cells"], 7, 89, source=source)
        masks = {line["intersection_mask"] for line in problem["lines"]}
        if masks != {row["mask"] for row in universe["candidates"]}:
            raise ValueError("capacity task lost a complete physical intersection")
        for row in universe["candidates"]:
            actual = [line for line in problem["lines"] if line["intersection_mask"] == row["mask"]]
            vector = [sum(line["direction_index"] == i for line in actual) for i in range(4)]
            if len(actual) != row["line_multiplicity"] or vector != row["by_direction"]:
                raise ValueError("capacity multiplicities differ from independent source catalog")
        if Counter((line["intersection_mask"], tuple(line["start"]), tuple(line["direction"]))
                   for line in problem["lines"]) != Counter(
                       (item["mask"], tuple(line["start"]), tuple(line["direction"]))
                       for item in occurrence["lines_by_intersection"]
                       for line in item["real_lines"]):
            raise ValueError("physical line identity or coordinate differs from source catalog")
        initial_capacity = capacity_report(problem, cert["targets"])
        if (initial_capacity["total"] != 88 or sorted(cert["targets"]) != (
                sorted(universe["initial_policy"]["targets"]))
                or initial_capacity["by_direction"] != universe["initial_policy"][
                    "physical_capacity"]["by_direction"]):
            raise ValueError("initial capacity88 binding differs")
        solver, variables = capacity_model(problem)
        solver.add([attack_clause(variables, witness["targets"]) for witness in witnesses.values()])
        solver.set(timeout=10_000)
        necessary = str(solver.check())
        name = f"universe-{index:03d}.json"
        row = {"name": f"universe-{index:03d}", "universe_index": index,
               "problem": {"path": name, "sha256": write_record(args.output / name, problem)},
               "problem_sha256": problem["problem_sha256"], "candidate_masks": len(masks),
               "physical_lines": len(problem["lines"]), "initial_capacity": initial_capacity,
               "necessary_preflight": necessary, "local_oracle_calls": 0}
        rows.append(row)
        print(json.dumps({key: row[key] for key in (
            "name", "candidate_masks", "physical_lines", "necessary_preflight")}), flush=True)
    controls = []
    for name, threshold, states, status in (
            ("positive", 4, 10000, "safe"), ("negative", 5, 10000, "threshold_infeasible"),
            ("unresolved", 5, 1, "local_limit")):
        problem = make_capacity_problem([(0, 0), (1, 0), (0, 1), (1, 1)], 3, threshold)
        path = f"control-{name}.json"
        controls.append({"name": name, "problem": {"path": path, "sha256": write_record(
            args.output / path, problem)}, "problem_sha256": problem["problem_sha256"],
            "max_states": states, "expected_status": status})
    matrix = {"schema": "connectplay-local-capacity-matrix-v1", "cases": rows,
              "controls": controls, "files": files, "catalog_sha256": catalog_sha,
              "initial_independently_checked_states": checked_initial,
              "attack_independently_checked_states": replayed_states,
              "different_attack_witnesses": len(witnesses),
              "scope": "complete scalar capacity>=89 questions for universes0 and2 only"}
    print(json.dumps({"matrix_sha256": write_record(args.output / "matrix.json", matrix),
                      "attacks": len(witnesses), "replayed_states": replayed_states}), flush=True)


if __name__ == "__main__":
    main()
