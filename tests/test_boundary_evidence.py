from copy import deepcopy

import pytest

from connectplay.block_search import BandTiling
from connectplay.boundary_evidence import (
    BoundaryPolicyManager,
    reference,
    reference_partial,
    replay_policy,
    verify_reference_partial,
)
from connectplay.boundary_extension import (
    pairing_certificate,
    search_joint_boundary,
    verify_search,
    write_new_record,
)
from connectplay.boundary_followup import exact_recombine


def test_referenced_partial_replays_real_policies_and_checks_coverage(tmp_path):
    tiling = BandTiling(4, (0,), signs=(1,), phases=(0,), column_period=2)
    certificate = pairing_certificate([(0, 1), (2, 3)])
    path = tmp_path / "policy.json.gz"
    write_new_record(path, certificate)
    policy = reference(path, certificate)
    result = exact_recombine(tiling, 3, [policy], {"seed": [0]},
                             partial_factory=reference_partial)["seed"]
    assert result["status"] == "optimal_within_library"
    assert verify_reference_partial(result["best"])
    tampered = deepcopy(result["best"])
    tampered["coverage"]["covered"] += 1
    with pytest.raises(ValueError, match="coverage"):
        verify_reference_partial(tampered)
    tampered = deepcopy(result["best"])
    tampered["certificates"][1]["kind"] = 0
    with pytest.raises(ValueError, match="every strategy kind"):
        verify_reference_partial(tampered)


def test_reference_checks_full_source_hash_and_extracted_policy_identity(tmp_path):
    certificate = pairing_certificate([(0, 1), (2, 3)])
    path = tmp_path / "parent.json.gz"
    write_new_record(path, {"certificates": [certificate]})
    policy = reference(path, certificate, selector=("certificates", 0))
    assert replay_policy(policy, 4)["verified"]
    wrong = deepcopy(policy)
    wrong["source"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="hash mismatch"):
        replay_policy(wrong, 4)
    wrong = deepcopy(policy)
    wrong["targets"] = [5, 10]
    with pytest.raises(ValueError, match="metadata mismatch"):
        replay_policy(wrong, 4)


def test_reference_search_stores_real_proofs_and_replays_without_its_memory_cache(tmp_path):
    from connectplay.block_search import LocalGame

    tiling = BandTiling(4, (0,), signs=(1,), phases=(0,))
    game = LocalGame(4, [])
    empty = {"targets": [], "defense": game.certificate(True), "checked_states": 1}
    path = tmp_path / "empty.json.gz"
    write_new_record(path, empty)
    initial = reference_partial(tiling, 3, [{**reference(path, empty), "kind": 0}])
    paths = []

    def witness(record):
        path = tmp_path / f"witness-{len(paths)}.json.gz"
        sha = write_new_record(path, record)
        paths.append(path)
        return {"path": str(path), "sha256": sha}

    result = search_joint_boundary(tiling, 3, initial, [], seconds=3, max_rounds=40,
                                   max_states=1000, local_seconds=1,
                                   lift_attacks=True, minimize_new_attacks=True,
                                   policy_manager=BoundaryPolicyManager(), on_witness=witness,
                                   verify_on_return=False)
    assert result["schema"] == "connectplay-boundary-reference-search-v1"
    assert result["best"]["coverage"]["covered"] > 0
    assert result["safe_pool"]
    assert all("source" in policy and "defense" not in policy for policy in result["safe_pool"])
    assert verify_search(result)
    tampered = deepcopy(result)
    tampered["safe_pool"][0]["source"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="hash mismatch"):
        verify_search(tampered)
