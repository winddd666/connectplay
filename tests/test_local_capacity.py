from copy import deepcopy
from functools import lru_cache
from itertools import combinations

import pytest

from connectplay.block_search import LocalGame, SearchLimit
from connectplay.local_capacity import (
    capacity_report,
    digest,
    make_capacity_problem,
    search_capacity,
    verify_capacity_problem,
    verify_capacity_result,
)

CELLS = [(0, 0), (1, 0), (0, 1), (1, 1)]


def direct_safe(size, targets):
    """Independent exhaustive bitboard minimax, without local-game pruning or proofs."""
    full = (1 << size) - 1

    @lru_cache(None)
    def black_wins(black, white):
        if any(black & target == target for target in targets):
            return True
        empty = full ^ (black | white)
        if not empty:
            return False
        moves = [1 << cell for cell in range(size) if empty & (1 << cell)]
        if (black | white).bit_count() % 2 == 0:
            return any(black_wins(black | move, white) for move in moves)
        return all(black_wins(black, white | move) for move in moves)

    return not black_wins(0, 0)


def checked_pairing():
    game = LocalGame(4, [3, 12])
    proof = game.certificate(True)
    from connectplay.block_grouped import verify_local_certificate

    return {"targets": list(game.targets), "defense": proof,
            "checked_states": verify_local_certificate(4, list(game.targets), proof, True)}


@pytest.fixture(scope="module")
def results():
    return [search_capacity(make_capacity_problem(CELLS, 3, threshold), max_seconds=5,
                            local_seconds=1, max_states=10_000,
                            initial=checked_pairing() if threshold == 5 else None)
            for threshold in (4, 5)]


def test_capacity_exactly_matches_every_small_family(results):
    problem = make_capacity_problem(CELLS, 3, 1)
    masks = verify_capacity_problem(problem)
    families = [targets for count in range(len(masks) + 1)
                for targets in combinations(masks, count)]
    assert len(families) == 64
    optimum = max(capacity_report(problem, targets)["total"] for targets in families
                  if direct_safe(4, targets))
    assert optimum == 4
    positive, negative = results
    assert positive["status"] == "safe" and positive["local_calls"] > 0
    assert positive["best_capacity"]["total"] == optimum
    assert negative["status"] == "threshold_infeasible"
    assert negative["best_capacity"]["total"] == optimum
    assert negative["capacity_upper_bound"] == optimum
    assert not negative["threshold_reached"]
    for result in results:
        assert verify_capacity_result(result)["verified"]


def test_arbitrary_smaller_targets_have_complete_intersection_representative():
    problem = make_capacity_problem([(0, 0), (1, 0), (2, 0), (3, 0)], 3, 1)
    universe = verify_capacity_problem(problem)
    arbitrary = [mask for mask in range(1, 16) if mask.bit_count() >= 2]
    witnessed_smaller_target = False
    for count in range(4):
        for targets in combinations(arbitrary, count):
            if not direct_safe(4, targets):
                continue
            replacement = [mask for mask in universe
                           if any(target & mask == target for target in targets)]
            assert direct_safe(4, tuple(replacement))
            assert capacity_report(problem, targets) == capacity_report(problem, replacement)
            witnessed_smaller_target |= bool(set(targets) - set(universe) and replacement)
    assert witnessed_smaller_target


class UnknownGame(LocalGame):
    def safe(self):
        raise SearchLimit("deliberately unresolved exact-control oracle")


class NoProofGame(LocalGame):
    def certificate(self, defender):
        raise SearchLimit("oracle verdict exists, but no complete certificate")


def test_unsafe_oracle_verdict_without_proof_is_not_a_cut():
    result = search_capacity(make_capacity_problem(CELLS, 3, 5), game_factory=NoProofGame,
                             max_seconds=5, local_seconds=1)
    assert result["status"] == "local_limit"
    assert result["attack_pool"] == []
    assert result["unresolved"][0]["stage"] == "certificate"
    assert result["unresolved"][0]["oracle_verdict"] is False
    assert result["capacity_upper_bound"] is None
    assert verify_capacity_result(result)["verified"]


def test_unknown_skips_cannot_prove_infeasibility():
    problem = make_capacity_problem(CELLS, 3, 5)
    result = search_capacity(problem, game_factory=UnknownGame, max_seconds=5,
                             local_seconds=1, skip_unresolved=True)
    assert result["status"] == "exploration_exhausted"
    assert result["unresolved"] and result["heuristic_skips"] > 0
    assert result["attack_pool"] == []
    assert result["capacity_upper_bound"] is None
    assert verify_capacity_result(result)["verified"]
    resumed = search_capacity(problem, resume=result, max_seconds=5, local_seconds=1)
    assert resumed["status"] == "threshold_infeasible"
    assert verify_capacity_result(resumed)["verified"]


def test_initial_phase_changes_no_proof_constraints():
    problem = make_capacity_problem(CELLS, 3, 5)
    events = []
    unknown = search_capacity(problem, game_factory=UnknownGame, initial=checked_pairing(),
                              initial_phase=True, skip_unresolved=True, max_seconds=5,
                              local_seconds=1, on_event=events.append)
    assert unknown["status"] == "exploration_exhausted"
    assert unknown["capacity_upper_bound"] is None
    preference = [event for event in events if event["event"] == "initial_phase"]
    assert len(preference) == 1 and preference[0]["hard_constraints_added"] == 0
    assert verify_capacity_result(unknown)["verified"]
    solved = search_capacity(problem, initial=checked_pairing(), initial_phase=True,
                             max_seconds=5, local_seconds=1)
    assert solved["status"] == "threshold_infeasible"
    assert solved["capacity_upper_bound"] == 4
    assert verify_capacity_result(solved)["verified"]


def test_saved_unknown_and_different_resume_geometry():
    problem = make_capacity_problem(CELLS, 3, 5)
    result = search_capacity(problem, game_factory=UnknownGame, max_seconds=5, local_seconds=1)
    assert result["status"] == "local_limit"
    assert result["unresolved"][0]["requested"]
    other = make_capacity_problem([(x + 10, y) for x, y in CELLS], 3, 5)
    with pytest.raises(ValueError, match="resume problem"):
        search_capacity(other, resume=result)


def test_tampered_geometry_even_with_recomputed_hash_is_rejected(results):
    result = deepcopy(results[0])
    result["problem"]["cells"][0] = [20, 20]
    result["problem"]["problem_sha256"] = digest({
        key: value for key, value in result["problem"].items() if key != "problem_sha256"})
    result["problem_sha256"] = result["problem"]["problem_sha256"]
    with pytest.raises(ValueError, match="coordinate enumeration"):
        verify_capacity_result(result)


def test_tampered_capacity_threshold_and_attack_are_rejected(results):
    positive, negative = results
    changed = deepcopy(positive)
    changed["best_capacity"]["total"] += 1
    with pytest.raises(ValueError, match="actual physical lines"):
        verify_capacity_result(changed)
    changed = deepcopy(negative)
    changed["threshold_reached"] = True
    with pytest.raises(ValueError, match="below-threshold"):
        verify_capacity_result(changed)
    changed = deepcopy(negative)
    changed["attack_pool"] = []
    with pytest.raises(ValueError, match="UNSAT"):
        verify_capacity_result(changed)
    changed = deepcopy(negative)
    changed["attack_pool"][0]["targets"] = [15]
    with pytest.raises(ValueError):
        verify_capacity_result(changed)
