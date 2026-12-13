import copy
import itertools
import random

import pytest
import z3

from connectplay.block_search import LocalGame
from connectplay.joint_structure import (
    SplitSearch,
    candidate_partitions,
    hypergraph_isomorphism,
    isomorphism_classes,
    refute_static_split,
    root_split_certificate,
    static_pairing,
    static_split_defense,
    verify_pairing,
    verify_static_split_refutation,
    verify_structure,
)


def test_pairing_matches_independent_smt():
    rng = random.Random(913)
    size = 6
    pairs = list(itertools.combinations(range(size), 2))
    variables = {pair: z3.Bool(f"p_{pair[0]}_{pair[1]}") for pair in pairs}
    for _ in range(30):
        targets = rng.sample(range(1, 1 << size), rng.randrange(1, 10))
        solver = z3.Solver()
        for cell in range(size):
            solver.add(z3.PbEq([(v, 1) for p, v in variables.items() if cell in p], 1))
        for target in targets:
            solver.add(z3.Or([v for p, v in variables.items()
                              if all(target >> cell & 1 for cell in p)]))
        answer = static_pairing(size, targets)
        assert (answer["status"] == "safe") == (solver.check() == z3.sat)
        if answer["pairs"] is not None:
            verify_pairing(size, targets, answer["pairs"])


def test_isomorphism_checked_and_complete_small():
    targets = [3, 12, 21, 42]
    permutation = [4, 2, 5, 1, 0, 3]
    other = [sum(1 << permutation[i] for i in range(6) if t >> i & 1) for t in targets]
    mapping = hypergraph_isomorphism(6, targets, other)
    assert mapping is not None
    assert sorted(mapping) == list(range(6))
    assert hypergraph_isomorphism(6, [3, 6, 5], [3, 6, 12]) is None
    groups = isomorphism_classes(6, [{"targets": targets}, {"targets": other}])
    assert len(groups) == 1
    assert len(groups[0]["members"]) == 2


def test_candidate_partitions_cover_residual_cells():
    for black, white in ((0, 0), (1, 16), (1, 2), (5, 18)):
        for partition in candidate_partitions(8, black, white, max_swaps=1):
            left, right = map(set, partition)
            assert not left & right
            assert len(left) % 2 == len(right) % 2 == 0
            assert left | right == {i for i in range(8) if not (black | white) >> i & 1}


def test_split_strategy_and_tampering():
    targets = [3, 12, 48, 192]
    search = SplitSearch(8, targets, seconds=10)
    strategy = search.solve(0)
    assert strategy["type"] == "split"
    assert verify_structure(8, targets, strategy)["split_leaves"] == 1
    forged = copy.deepcopy(strategy)
    forged["components"][0]["cells"][0] = 7
    with pytest.raises(ValueError, match="partition"):
        verify_structure(8, targets, forged)
    with pytest.raises(ValueError, match="protected"):
        verify_structure(8, [3, 12, 48, 192, 17], strategy)
    certificate = root_split_certificate(8, targets, strategy, expanded=True)
    assert set(certificate["targets"]) == set(targets)
    with pytest.raises(ValueError, match="permutation"):
        root_split_certificate(8, targets, strategy, mapping=[0] * 8)


def test_conditional_cross_reply_certificate():
    targets = [15, 240, 17]
    search = SplitSearch(8, targets, seconds=15)
    strategy = search.solve(1)
    assert strategy is not None
    assert strategy["type"] == "replies"
    assert verify_structure(8, targets, strategy)["tree_nodes"] == 9
    assert LocalGame(8, targets).safe()
    root = next(row for row in strategy["replies"] if row["black"] == 0)
    assert root["white"] == 4
    forged = copy.deepcopy(strategy)
    forged["replies"].pop()
    with pytest.raises(ValueError, match="black branch"):
        verify_structure(8, targets, forged)
    forged = copy.deepcopy(strategy)
    forged["replies"][0]["white"] = forged["replies"][0]["black"]
    with pytest.raises(ValueError, match="response"):
        verify_structure(8, targets, forged)


def test_small_constructed_strategies_match_full_game():
    rng = random.Random(912)
    possible = [mask for mask in range(1, 256) if 2 <= mask.bit_count() <= 4]
    for _ in range(12):
        targets = rng.sample(possible, 5)
        search = SplitSearch(8, targets, seconds=10)
        strategy = search.solve(1)
        if strategy is not None:
            verify_structure(8, targets, strategy)
            assert LocalGame(8, targets).safe()


def test_shared_cache_contains_checked_certificates():
    cache = {}
    targets = [3, 12, 48, 192]
    first = static_split_defense(8, targets, seconds=2, cache=cache)
    assert first is not None
    assert all("certificate" in entry for entry in cache.values() if entry["safe"])
    second = static_split_defense(8, targets, seconds=2, cache=cache, max_states=0)
    assert second == first


def test_static_refutation_exhausts_assignments_with_checked_attacks():
    proof = refute_static_split(8, [5, 10, 80, 160, 51])
    assert proof is not None
    assert verify_static_split_refutation(proof)["allocations"] == 2
    forged = copy.deepcopy(proof)
    forged["attacks"].pop()
    with pytest.raises(ValueError, match="incomplete"):
        verify_static_split_refutation(forged)
    forged = copy.deepcopy(proof)
    forged["attacks"][0]["targets"] = [1]
    with pytest.raises(ValueError, match="escapes"):
        verify_static_split_refutation(forged)
    assert refute_static_split(8, [3, 12, 48, 192]) is None


def test_static_refutation_does_not_claim_global_unsafety():
    targets = [15, 240, 17]
    proof = refute_static_split(8, targets)
    assert verify_static_split_refutation(proof)["allocations"] == 0
    assert LocalGame(8, targets).safe()
