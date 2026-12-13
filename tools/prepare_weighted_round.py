"""Prepare a fresh binary-weight pricing round, bound to an explicit new global certificate."""

import argparse
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

from connectplay.local_capacity import digest
from connectplay.weighted_capacity import make_weighted_problem, weighted_report
from tools.prepare_anchored_coverage import read_bound, write_record
from tools.prepare_local_capacity import CATALOG, CATALOG_SHA


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--bound", nargs=2, required=True, metavar=("PATH", "SHA256"))
    parser.add_argument("--initial", nargs=2, action="append", required=True,
                        metavar=("POOL_PATH", "SHA256"))
    parser.add_argument("--predecessor-release", nargs=2, required=True,
                        metavar=("PATH", "SHA256"))
    parser.add_argument("--controls-matrix", nargs=2, required=True, metavar=("PATH", "SHA256"))
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a fresh output directory is required")
    source_path, source_sha = args.bound
    record, _ = read_bound(Path(source_path), source_sha)
    catalog, catalog_sha = read_bound(Path(CATALOG), CATALOG_SHA)
    release, release_sha = read_bound(Path(args.predecessor_release[0]),
                                       args.predecessor_release[1])
    controls_path = Path(args.controls_matrix[0])
    controls_matrix, _ = read_bound(controls_path, args.controls_matrix[1])
    if (record["result"]["status"] != "bound_verified" or release["size"] != 24
            or not release["source_verification"]["full_report"]["verified"]
            or release["source_result"]["sha256"]
            != release["source_verification"]["full_report"]["result_sha256"]):
        raise ValueError("pricing source lacks a checked bound or complete predecessor replay")
    certificate = record["result"]["certificate"]
    weights = [Fraction(*entry) for entry in certificate["weights"]]
    if any(weight not in (0, 1) for weight in weights):
        raise ValueError("this frozen pricing schema requires binary rational weights")
    weights = list(map(int, weights))
    maxima = [Fraction(*entry) for entry in certificate["kind_maxima"]]
    if any(value.denominator != 1 for value in maxima):
        raise ValueError("binary weights must have integral actual-library maxima")
    args.output.mkdir(parents=True)
    files = {}
    for role, path, sha in (("periodic_weights", source_path, source_sha),
                            ("predecessor_release", args.predecessor_release[0], release_sha)):
        name = role + ".json"
        with (args.output / name).open("xb") as stream:
            stream.write(Path(path).read_bytes())
        files[role] = {"path": name, "sha256": sha}
    initial_items = []
    for pool_index, (path, sha) in enumerate(args.initial):
        pool, _ = read_bound(Path(path), sha)
        if pool["size"] != 24 or not pool["certificates"]:
            raise ValueError("pricing initial pool must contain actual24-cell certificates")
        role = f"initial-{pool_index:03d}"
        name = role + (".json.gz" if path.endswith(".gz") else ".json")
        with (args.output / name).open("xb") as stream:
            stream.write(Path(path).read_bytes())
        files[role] = {"path": name, "sha256": sha}
        for cert_index, cert in enumerate(pool["certificates"]):
            initial_items.append((role, cert_index, cert))
    control_roles = ["control_initial"]
    for role in control_roles:
        entry = controls_matrix["files"][role]
        raw = (controls_path.parent / entry["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("control source bytes differ")
        with (args.output / entry["path"]).open("xb") as stream:
            stream.write(raw)
        files[role] = entry
    for row in controls_matrix["controls"]:
        ref = row["problem"]
        raw = (controls_path.parent / ref["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != ref["sha256"]:
            raise ValueError("control physical problem differs")
        with (args.output / ref["path"]).open("xb") as stream:
            stream.write(raw)
    rows = []
    for occurrence_index, occurrence in enumerate(catalog["physical_occurrences"]):
        if occurrence["geometry_index"] != record["geometry_index"]:
            continue
        kind = occurrence["kind"]
        if occurrence["tiling"] != record["tiling"] or not 0 <= kind < len(maxima):
            raise ValueError("new weight record and actual physical block geometry differ")
        source = {key: occurrence[key] for key in (
            "geometry_index", "name", "kind", "tile", "tiling", "parent_sha256", "parent_path")}
        source.update(catalog_sha256=catalog_sha, physical_occurrence_index=occurrence_index,
                      universe_index=occurrence["universe_index"],
                      independent_catalog_verification_sha256=catalog[
                          "independent_verification_sha256"])
        problem = make_weighted_problem(occurrence["cells"], 7, int(maxima[kind]) + 1,
            record["period"], weights, source=source, weight_source={
                "periodic_bound_record": record, "canonical_record_sha256": digest(record),
                "source_file_sha256": source_sha, "source_path": source_path,
                "scope": "new question uses these exact proposed weights; prior library bound "
                         "is not asserted for policies synthesized after its frozen source"})
        if Counter((line["intersection_mask"], tuple(line["start"]), tuple(line["direction"]))
                   for line in problem["lines"]) != Counter(
                       (item["mask"], tuple(line["start"]), tuple(line["direction"]))
                       for item in occurrence["lines_by_intersection"]
                       for line in item["real_lines"]):
            raise ValueError("new weighted question lost an actual physical line")
        role, cert_index, cert = max(initial_items, key=lambda entry: weighted_report(
            problem, entry[2]["targets"])["weighted_total"])
        # A single selected initial avoids ambiguity in the batch-level expected report.
        selected_role = f"selected-kind-{kind:03d}"
        selected_path = selected_role + ".json.gz"
        files[selected_role] = {"path": selected_path, "sha256": write_record(
            args.output / selected_path, {"size": 24, "certificates": [cert],
                "source_pool": files[role], "source_certificate_index": cert_index})}
        name = f"kind-{kind:03d}"
        rows.append({"name": name, "kind": kind, "threshold": problem["threshold"],
            "problem": {"path": name + ".json", "sha256": write_record(
                args.output / (name + ".json"), problem)},
            "problem_sha256": problem["problem_sha256"], "initial": selected_role,
            "initial_capacity": weighted_report(problem, cert["targets"]),
            "raw_capacity_minimum": None, "candidate_masks": len({line["intersection_mask"]
                for line in problem["lines"]}), "physical_lines": len(problem["lines"])})
    if len(rows) != len(maxima) or [row["kind"] for row in rows] != list(range(len(maxima))):
        raise ValueError("weighted physical kind coverage differs")
    matrix = {"schema": "connectplay-weighted-capacity-matrix-v2", "cases": rows,
              "controls": controls_matrix["controls"], "files": files,
              "catalog_sha256": catalog_sha, "source_result": release["source_result"],
              "source_verification": {key: release["source_verification"][key]
                                      for key in ("path", "sha256")},
              "scope": "complete newly bound binary periodic weighted pricing; no raw floor; "
                       "all selected initial certificates must be replayed in the new guard"}
    print(json.dumps({"matrix_sha256": write_record(args.output / "matrix.json", matrix),
                      "thresholds": [row["threshold"] for row in rows],
                      "initial_weighted": [row["initial_capacity"]["weighted_total"]
                                           for row in rows]}))


if __name__ == "__main__":
    main()
