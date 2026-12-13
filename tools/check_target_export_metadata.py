"""Check downloaded proof bindings, every physical signature, and universal pruning witnesses."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.target_strengthening import canonical_targets, physical_signature


def read(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    if not __debug__:
        raise ValueError("metadata verification requires Python assertions to be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.artifacts
    result, index, snapshot = (read(root / name) for name in (
        "export-result.json", "policy-index.json", "answer-snapshot.json"))
    assert result["verified"] and result["all_safe_sources_replayed"]
    assert digest(args.matrix) == snapshot["source_matrix_sha256"]
    matrix = read(args.matrix)
    seeds = {s["double_gap_index"]: s for s in matrix["seeds"]}
    frozen = {a["candidate_id"]: a for a in snapshot["answers"]}
    assert len(frozen) == len(snapshot["answers"])
    expected_safe = {a["candidate_id"] for a in snapshot["answers"] if a["status"] == "safe"}
    records, policies = index["sources"], index["policies"]
    assert {r["candidate_id"] for r in records} == expected_safe
    assert len(records) == len(expected_safe) == result["safe_sources"]
    events = {}
    for line in (root / "export-events.jsonl").read_text().splitlines():
        event = json.loads(line)
        if event["event"] == "safe_replay_finished":
            assert event["candidate_id"] not in events
            events[event["candidate_id"]] = event
    control = read(root / "acceptance.json")
    assert control["verified"] and set(control["negative_controls_rejected"]) == {
        "candidate_identity", "physical_signature"}
    assert set(events) == expected_safe - {control["positive_candidate"]}
    assert result["scope_audit"] == read(root / "scope-audit.json")
    physical_count = 0
    for row in records:
        cid = row["candidate_id"]
        assert row["verified"] and row["status"] == "independently_replayed_safe"
        for key in ("path", "sha256", "bytes", "seed", "matrix_sha256"):
            assert row[key] == frozen[cid][key]
        report = root / "replays" / f"{cid}.json"
        assert read(report) == row
        proof_hash = (control["replay_report_sha256"] if cid == control["positive_candidate"]
                      else events[cid]["sha256"])
        assert digest(report) == proof_hash
        seed = seeds[row["seed"]]
        candidate = next(c for c in seed["candidates"] if c["id"] == cid)
        assert canonical_targets(matrix["size"], row["targets"]) == candidate["requested"]
        assert row["fixed_gap_targets"] == seed["fixed_gap_targets"]
        assert row["eligible_modifications"] and all(
            modification in candidate["modifications"]
            for modification in row["eligible_modifications"])
        assert row["physical_coverage"] == physical_signature(matrix, seed, row["targets"])
        physical_count += len(row["physical_coverage"])
    source_indices = []
    for policy in policies:
        source_indices.extend(policy["source_indices"])
        assert policy["representative_source"] in policy["source_indices"]
        for source in policy["source_indices"]:
            assert sorted(set(records[source]["targets"])) == policy["target_identity"]
    assert sorted(source_indices) == list(range(len(records)))
    identities = [tuple(p["target_identity"]) for p in policies]
    assert len(set(identities)) == len(identities) == result["unique_policies"]
    retained = index["retained_policy_indices"]
    assert len(set(retained)) == len(retained) == result["maximal_policies"]
    discarded = set(range(len(policies))) - set(retained)
    witnesses = index["dominance_witnesses"]
    assert {w["dominated_policy"] for w in witnesses} == discarded
    assert len(witnesses) == len(discarded)
    for witness in witnesses:
        assert witness["retained_policy"] in retained
        weak = identities[witness["dominated_policy"]]
        strong = identities[witness["retained_policy"]]
        pairs = witness["target_subset_witnesses"]
        assert {p["weaker_target"] for p in pairs} == set(weak)
        assert len(pairs) == len(weak)
        for pair in pairs:
            a, b = pair["stronger_target"], pair["weaker_target"]
            assert a in strong and (a | b) == b
    for i in retained:
        for j in retained:
            if i != j:
                assert not all(any((a | b) == b for a in identities[j]) for b in identities[i])
    for name, expected in result["libraries"].items():
        assert digest(root / name) == expected["sha256"]
        assert (root / name).stat().st_size == expected["bytes"]
    report = {"verified": True, "independent_replay_reports": len(records),
              "fresh_physical_signatures": physical_count,
              "source_answer_hash_bindings": len(frozen),
              "unique_target_families": len(policies), "universally_retained": len(retained),
              "universal_dominance_witnesses": len(witnesses),
              "guarded_export_result_sha256": digest(root / "export-result.json"),
              "policy_index_sha256": digest(root / "policy-index.json"),
              "library_hashes": result["libraries"], "large_proofs_replayed_locally": False,
              "proof_basis": "Complete proof replays in the independently guarded export"}
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
