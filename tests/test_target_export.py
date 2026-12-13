import pytest

from connectplay.target_export import audit_scope, maximal_targets


def test_dominance_is_universal_and_keeps_incomparable_policies():
    # Equal source-geometry scores would not distinguish these incomparable masks.
    kept, witnesses = maximal_targets([[3], [7], [12], [15]])
    assert kept == [0, 2]
    assert {row["dominated_policy"] for row in witnesses} == {1, 3}
    for row in witnesses:
        for subset in row["target_subset_witnesses"]:
            strong, weak = subset["stronger_target"], subset["weaker_target"]
            assert strong & weak == strong
    with pytest.raises(ValueError, match="deduplicate"):
        maximal_targets([[3, 12], [12, 3]])


def test_guided_closure_never_upgrades_unsearched_or_unknown_candidates():
    matrix = {"counts": {"candidate_queries": 3}, "seeds": [{"double_gap_index": 1,
              "candidates": [{"id": str(i), "phase": 1} for i in range(3)]}]}
    summary = {"seed": 1, "phase": "all", "status": "selected_scope_exhausted",
               "candidate_statuses": {"0": "safe", "1": "unsafe",
                                      "2": "ineligible_by_attack_rule"},
               "counts": {"safe": 1, "unsafe": 1, "ineligible_by_attack_rule": 1},
               "closed_within_attack_guided_scope": True}
    audit = audit_scope(matrix, [summary])
    assert audit["all_declared_guided_scopes_closed"]
    assert not audit["full_one_swap_closure"]
    assert not audit["ineligible_is_exclusion"]
    summary["candidate_statuses"]["1"] = "unknown"
    summary["counts"] = {"safe": 1, "unknown": 1, "ineligible_by_attack_rule": 1}
    summary["closed_within_attack_guided_scope"] = False
    assert not audit_scope(matrix, [summary])["all_declared_guided_scopes_closed"]
    summary["closed_within_attack_guided_scope"] = True
    with pytest.raises(ValueError, match="reported guided closure"):
        audit_scope(matrix, [summary])


def test_streamed_standard_pool_retains_replayable_full_proof_and_hash_binding(tmp_path):
    import gzip
    import hashlib
    import json

    from connectplay.block_grouped import verify_defense
    from tools.export_target_strengthening import write_pool
    from tools.search_policy_recombine import extract

    cert = {"targets": [3 << (2 * i) for i in range(12)], "checked_states": 36,
            "components": [{"cells": [2 * i, 2 * i + 1], "certificate": {
                "targets": [3], "defense": [[1, 0, 1], [2, 0, 0]], "checked_states": 3}}
                for i in range(12)]}
    source = tmp_path / "answer.json.gz"
    source.write_bytes(gzip.compress(json.dumps({"certificate": cert}).encode()))
    records = [{"path": str(source), "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}]
    policies = [{"target_identity": sorted(cert["targets"]), "source_indices": [0],
                 "representative_source": 0}]
    output = tmp_path / "pool.json.gz"
    write_pool(output, policies, records, [0], "snapshot")
    pool = json.loads(gzip.decompress(output.read_bytes()))
    assert pool["size"] == 24 and pool["policy_sources"] == [[0]]
    assert verify_defense(24, extract(pool)[0]) == 36
    records[0]["sha256"] = "changed"
    with pytest.raises(ValueError, match="verified source changed"):
        write_pool(tmp_path / "rejected.json.gz", policies, records, [0], "snapshot")
