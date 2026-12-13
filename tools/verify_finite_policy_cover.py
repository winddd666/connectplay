"""Cold-check saved coverage DAGs after rebuilding all physical options from inputs."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import monotonic

from connectplay.declared_policy_release import check_release_binding, linked_release_sources
from connectplay.finite_policy_cover import verify_cover, verify_projection
from tools.run_finite_policy_cover import geometry_period, independent_coverages


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    started = monotonic()
    inputs, input_sha = read(args.batch / "inputs.json")
    summary, summary_sha = read(args.batch / "summary.json")
    if input_sha != summary["input_binding_sha256"]:
        raise ValueError("saved finite summary changed its exact input scope")
    for name, row in inputs["input_files"].items():
        raw = (args.batch / "inputs" / name).read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("frozen finite input/source file changed")
    catalog, catalog_sha = read(args.batch / "inputs/catalog.json")
    old, old_sha = read(args.batch / "inputs/old-policy-targets.json")
    if (catalog_sha != "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245"
            or old_sha != catalog["policy_targets_sha256"]):
        raise ValueError("finite input is not the audited physical/source catalog")
    policies = [row["targets"] for row in old["policies"]]
    releases = sorted(name for name in inputs["input_files"] if name.startswith("release-"))
    for index, name in enumerate(releases):
        release, _ = read(args.batch / "inputs" / name)
        linked = {filename: (args.batch / "inputs/linked" / Path(name).stem / filename).read_bytes()
                  for filename in linked_release_sources(release)}
        basis = check_release_binding(release, linked, catalog)
        identity = inputs["identities"][len(old["policies"]) + index]
        if "verification_kind" in identity and any(identity.get(key) != value
                                                   for key, value in basis.items()):
            raise ValueError("finite identity misstates the exact declared proof basis")
        policies.append(release["targets"])
    if policies != inputs["policies"] or len(policies) != inputs["policy_count"]:
        raise ValueError("finite policy list does not equal the complete bound sources")
    allowed_geometries = inputs["geometries"]
    if allowed_geometries is None:
        allowed_geometries = sorted({o["geometry_index"] for o in catalog["physical_occurrences"]})
    expected = {(number, tuple(period)) for number in allowed_geometries
                for period in inputs["periods"]}
    observed, reports = set(), []
    for brief in summary["results"]:
        path = args.batch / brief["file"]
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != brief["sha256"] or len(raw) != brief["bytes"]:
            raise ValueError("saved finite proof bytes changed")
        record = json.loads(gzip.decompress(raw))
        number, repeats = record["geometry_index"], tuple(record["repetitions"])
        identity = number, repeats
        if identity not in expected or identity in observed:
            raise ValueError("finite result is outside the scope or duplicates a completed case")
        observed.add(identity)
        occurrence = sorted((o for o in catalog["physical_occurrences"]
                             if o["geometry_index"] == number), key=lambda o: o["kind"])
        period = geometry_period(occurrence)
        if record["input_binding_sha256"] != input_sha or list(period) != record["base_period"]:
            raise ValueError("proof binds a different physical period or source list")
        originals = independent_coverages(occurrence, policies, period, repeats)
        line_count = 4 * period[0] * period[1] * repeats[0] * repeats[1]
        problem = record["problem"]
        position_ids = [[bx, by, o["kind"]] for by in range(repeats[1])
                        for bx in range(repeats[0]) for o in occurrence]
        if (problem["line_count"] != line_count or problem["threshold"] != 11 * line_count // 12 + 1
                or problem["policy_count"] != len(policies)
                or problem["position_ids"] != position_ids):
            raise ValueError("finite proof changed physical positions or the requested threshold")
        verify_projection(problem, originals)
        checked = verify_cover(problem, record["result"])
        if checked != record["verification"] or checked != brief["verification"]:
            raise ValueError("cold finite verification differs from the saved report")
        if brief["status"] != checked["status"] or brief["line_count"] != line_count:
            raise ValueError("finite summary misstates the mathematical status")
        reports.append({"geometry_index": number, "period": list(repeats),
                        "file_sha256": brief["sha256"], **checked})
    if (summary["planned"] != len(expected) or summary["completed"] != len(observed)
            or summary["not_started"] != len(expected - observed)
            or summary["counts"] != dict(Counter(row["status"] for row in reports))):
        raise ValueError("finite closure statistics omit or misclassify a planned case")
    if read(args.batch / "summary.json")[1] != summary_sha or read(
            args.batch / "inputs.json")[1] != input_sha:
        raise ValueError("finite batch changed during cold verification")
    result = {"verified": True, "summary_sha256": summary_sha, "input_sha256": input_sha,
              "checked_cases": len(reports), "reports": reports,
              "not_started": len(expected - observed), "seconds": monotonic() - started,
              "all_original_policy_options_rebuilt_before_negative_replay": True,
              "game_proofs_replayed": False,
              "verifier_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"verified": True, "cases": len(reports), "seconds": result["seconds"],
                      "report_sha256": read(args.output)[1]}))


if __name__ == "__main__":
    main()
