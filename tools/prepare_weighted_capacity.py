"""Bind root's exact periodic gap weights to complete physical local capacity problems."""

import argparse
from collections import Counter
from pathlib import Path

from connectplay.block_grouped import verify_local_certificate
from connectplay.block_search import LocalGame
from connectplay.local_capacity import digest
from connectplay.weighted_capacity import make_weighted_problem, weighted_report
from tools.prepare_anchored_coverage import read_bound, write_record
from tools.prepare_local_capacity import CATALOG, CATALOG_SHA, INITIAL, INITIAL_SHA

PILOT = ("certificates/defense-capacity89-recombine-v1/"
         "three-policy-g0-control/geometry-000.json")
PILOT_SHA = "c987ebcb6bf7d44f7cf948013225c95c2c87bbba2063598189d04e1aec4439de"
INITIAL42 = "certificates/defense-policy-capacity-v1/safe-initial/old-policy-042.json"
INITIAL42_SHA = "8d13a8ca5a429b79e9d6e49208023fbe425a4e92a1a9cb5c2c1069d16c3cddfb"
RELEASE = ("certificates/defense-local-capacity90-v2/releases/"
           "universe-000-capacity90-v1/release.json")
RELEASE_SHA = "27a9b98a00460f3757a160a5c71c4d9c5be846a918f155321f85fcb0381fdff1"
POLICY = str(Path(RELEASE).with_name("policy.json.gz"))
POLICY_SHA = "78f116afbb43097f801734ff20c152bf5c9e8769cd22120abdeb8077bdea923f"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    catalog, catalog_sha = read_bound(Path(CATALOG), CATALOG_SHA)
    pilot, pilot_sha = read_bound(Path(PILOT), PILOT_SHA)
    release, release_sha = read_bound(Path(RELEASE), RELEASE_SHA)
    initial, initial_sha = read_bound(Path(INITIAL), INITIAL_SHA)
    initial42, initial42_sha = read_bound(Path(INITIAL42), INITIAL42_SHA)
    capacity90, capacity90_sha = read_bound(Path(POLICY), POLICY_SHA)
    cert90 = capacity90["certificates"][0]
    if (cert90["targets"] != release["targets"]
            or digest(cert90) != release["certificate_semantic_sha256"]
            or capacity90["source_result_sha256"] != release["source_result"]["sha256"]):
        raise ValueError("released capacity90 policy and exact targets differ")
    rational = pilot["result"]["certificate"]["weights"]
    if any(denominator != 1 or numerator not in (0, 1) for numerator, denominator in rational):
        raise ValueError("this pricing schema requires explicit binary periodic weights")
    weights = [numerator for numerator, _ in rational]
    weight_source = {"periodic_bound_record": pilot, "canonical_record_sha256": digest(pilot),
                     "source_file_sha256": pilot_sha, "source_path": PILOT,
                     "scope": "these fixed weights originated in the 283-policy bound; "
                              "the old bound itself is not claimed for newer policies"}
    args.output.mkdir(parents=True)
    files = {}
    for role, path, sha in (("old_initial", INITIAL, initial_sha),
                             ("old42_initial", INITIAL42, initial42_sha),
                             ("capacity90_initial", POLICY, capacity90_sha),
                             ("capacity90_release", RELEASE, release_sha),
                             ("periodic_weights", PILOT, pilot_sha)):
        name = role + (".json.gz" if path.endswith(".gz") else ".json")
        with (args.output / name).open("xb") as stream:
            stream.write(Path(path).read_bytes())
        files[role] = {"path": name, "sha256": sha}
    rows = []
    for occurrence_index, occurrence in enumerate(catalog["physical_occurrences"]):
        if occurrence["geometry_index"] != 0:
            continue
        kind = occurrence["kind"]
        source = {key: occurrence[key] for key in (
            "geometry_index", "name", "kind", "tile", "tiling", "parent_sha256", "parent_path")}
        source.update(catalog_sha256=catalog_sha, physical_occurrence_index=occurrence_index,
                      universe_index=occurrence["universe_index"],
                      independent_catalog_verification_sha256=catalog[
                          "independent_verification_sha256"])
        problem = make_weighted_problem(occurrence["cells"], 7, (18, 26)[kind],
                                        pilot["period"], weights, source=source,
                                        weight_source=weight_source)
        if Counter((line["intersection_mask"], tuple(line["start"]), tuple(line["direction"]))
                   for line in problem["lines"]) != Counter(
                       (item["mask"], tuple(line["start"]), tuple(line["direction"]))
                       for item in occurrence["lines_by_intersection"]
                       for line in item["real_lines"]):
            raise ValueError("weighted question lost a physical intersection or multiplicity")
        old_score = weighted_report(problem, initial["certificates"][0]["targets"])
        old42_score = weighted_report(problem, initial42["certificates"][0]["targets"])
        new_score = weighted_report(problem, cert90["targets"])
        if (old_score["weighted_total"] != (16, 25)[kind]
                or new_score["weighted_total"] != (14, 23)[kind]
                or (old42_score if kind == 0 else old_score)["weighted_total"]
                != (17, 25)[kind]):
            raise ValueError("independent old and new physical weight scores differ")
        name = f"kind-{kind:03d}"
        rows.append({"name": name, "kind": kind, "threshold": problem["threshold"],
                     "problem": {"path": name + ".json", "sha256": write_record(
                         args.output / (name + ".json"), problem)},
                     "initial": "old42_initial" if kind == 0 else "old_initial",
                     "problem_sha256": problem["problem_sha256"],
                     "initial_capacity": old42_score if kind == 0 else old_score,
                     "old_policy_capacity": old_score, "new90_policy_capacity": new_score,
                     "masks": len({line["intersection_mask"] for line in problem["lines"]}),
                     "physical_lines": len(problem["lines"]), "raw_capacity_minimum": None})
    if [row["kind"] for row in rows] != [0, 1]:
        raise ValueError("source geometry must contain exactly two expected actual block kinds")
    controls = []
    small_weights = [0] * 16
    small_weights[4] = small_weights[9] = 1
    game = LocalGame(4, [6, 9])
    proof = game.certificate(True)
    small_initial = {"size": 4, "certificates": [{"targets": list(game.targets), "defense": proof,
        "checked_states": verify_local_certificate(4, list(game.targets), proof, True)}]}
    files["control_initial"] = {"path": "control-initial.json", "sha256": write_record(
        args.output / "control-initial.json", small_initial)}
    for name, threshold, states, status in (("positive", 1, 10000, "safe"),
            ("negative", 2, 10000, "threshold_infeasible"), ("unresolved", 2, 1, "local_limit")):
        problem = make_weighted_problem([(0, 0), (1, 0), (0, 1), (1, 1)], 3,
                                        threshold, (2, 2), small_weights)
        path = f"control-{name}.json"
        controls.append({"name": name, "problem": {"path": path, "sha256": write_record(
            args.output / path, problem)}, "max_states": states, "expected_status": status,
            "problem_sha256": problem["problem_sha256"]})
    matrix = {"schema": "connectplay-weighted-capacity-matrix-v1", "cases": rows,
              "controls": controls, "files": files, "catalog_sha256": catalog_sha,
              "source_result": release["source_result"],
              "source_verification": {key: release["source_verification"][key]
                                      for key in ("path", "sha256")},
              "scope": "new physical weighted thresholds18 and26 for the explicitly bound "
                       "58 periodic classes; no raw capacity floor; new proofs replayed in guard"}
    print(write_record(args.output / "matrix.json", matrix))


if __name__ == "__main__":
    main()
