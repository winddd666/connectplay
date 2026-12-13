"""Every symbolic shortcut must produce a replayable all-replies attack."""

import json
from pathlib import Path
from random import Random
from time import monotonic

import pytest

pytest.importorskip("z3")

from connectplay.block_recursive import compile_attack, find_proof, proof_targets
from connectplay.block_search import (
    BandTiling,
    LocalGame,
    SearchLimit,
    TemplateLimit,
    replay_local,
    synthesize,
    verify_result,
)


def test_symbolic_attacks_cover_all_replies_and_padding():
    examples = [
        [(0, 1), (0, 2, 3), (0, 2, 4)],
        [(0, 1, 2), (0, 2, 3), (0, 4, 5), (0, 5, 6)],
        [(0, 1, 2), (0, 2, 3), (0, 4, 5), (0, 6, 7), (4, 6, 8)],
        [(0, 1), (2, 3, 4), (2, 4, 5), (0, 2, 6, 7), (0, 2, 7, 8)],
        [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5), (0, 5, 6), (0, 6, 1)],
    ]
    rng = Random(20260908)
    for edges in examples:
        for _ in range(4):
            labels = list(range(12))
            rng.shuffle(labels)
            targets = [sum(1 << labels[v] for v in edge) for edge in edges]
            proof = find_proof(targets)
            assert proof is not None
            core = proof_targets(proof)
            assert set(core) <= set(targets)
            assert replay_local(12, core, compile_attack(12, proof), False) > 0


def test_random_shortcuts_and_exhaustion():
    rng = Random(20260909)
    for _ in range(200):
        targets = rng.sample(range(1, 64), rng.randrange(1, 12))
        proof = find_proof(targets)
        if proof:
            core = proof_targets(proof)
            assert not LocalGame(6, core).safe()
            replay_local(6, core, compile_attack(6, proof), False)
    with pytest.raises(SearchLimit):
        find_proof([3, 5], max_nodes=0)
    with pytest.raises(TemplateLimit):
        find_proof([3, 5], deadline=monotonic() - 1)
    proof = find_proof([3, 5])
    with pytest.raises(SearchLimit):
        compile_attack(6, proof, max_states=0)
    with pytest.raises(TemplateLimit):
        compile_attack(6, proof, deadline=monotonic() - 1)


def test_center_can_leave_a_forced_reply_inside_a_wing():
    targets = [26, 37, 88, 168, 292]
    proof = find_proof(targets)
    assert proof["kind"] == "center_split"
    assert any(w["kind"] == "forced_pair" for w in proof["wings"])
    replay_local(10, proof_targets(proof), compile_attack(10, proof), False)


def test_reply_hitting_a_nested_target_invalidates_the_whole_wing():
    edges = [(0, 1, 2), (0, 1, 3, 4), (0, 1, 3, 5),
             (0, 6, 7), (0, 6, 8, 9), (0, 6, 8, 10)]
    targets = [sum(1 << v for v in edge) for edge in edges]
    proof = find_proof(targets)
    assert proof["kind"] == "center_split"
    assert all(w["kind"] == "forced_pair" for w in proof["wings"])
    rows = compile_attack(12, proof)
    replay_local(12, proof_targets(proof), rows, False)
    choices = {(b, w): m for b, w, m in rows}
    # White hits a later target of the first wing, leaving its initial pair untouched.
    assert choices[1, 1 << 4] == 6
    targets = [18, 5248, 4642, 70144, 34816, 18568, 280704]
    proof = find_proof(targets)
    assert proof is not None
    replay_local(20, proof_targets(proof), compile_attack(20, proof), False)


def test_archived_small_classes_compile_without_game_search():
    path = Path(__file__).resolve().parents[1] / "certificates/defense-round6/small-core-audit.json"
    for row in json.loads(path.read_text())["records"]:
        proof = find_proof(row["targets"])
        assert proof
        replay_local(row["size"], proof_targets(proof), compile_attack(row["size"], proof), False)


def test_structural_filter_never_claims_a_defense():
    tiling = BandTiling(4, (0, 1, 2), shared=True)
    result = synthesize(tiling, 8, recursive_forks=True, structural_only=True)
    assert result["status"] == "unknown_structural_filter"
    assert result["local_calls"] == 0
    verify_result(result)
    result = synthesize(tiling, 8, recursive_forks=True)
    assert result["status"] == "candidate"
    verify_result(result)
    with pytest.raises(ValueError, match="requires recursive"):
        synthesize(tiling, structural_only=True)
