from itertools import product

import pytest
import z3

from connectplay.block_coverage import line_report
from connectplay.block_grouped import verify_local_certificate
from connectplay.block_search import BandTiling, LocalGame
from connectplay.boundary_extension import (
    covered_ids,
    pairing_certificate,
    partial_record,
    perfect_matchings,
    physical_lines,
    search_joint_boundary,
    verify_search,
)
from connectplay.boundary_followup import (
    exact_recombine,
    family_implies_attack,
    footprint_frontier,
    lifted_attack_clause,
    minimize_attack,
    minimize_pool,
    verified_attack,
    verified_library,
)


def attack_record(size, targets):
    game = LocalGame(size, targets)
    proof = game.certificate(False)
    count = verify_local_certificate(size, targets, proof, False)
    return {"targets": targets, "attack": proof, "checked_states": count}


def test_lifted_attack_blocks_stronger_targets_even_without_exact_mask_variables():
    core = [3, 5]
    assert not LocalGame(4, core).safe()
    assert family_implies_attack(core, [1])
    assert not LocalGame(4, [1]).safe()
    assert not family_implies_attack(core, [3])
    variables = {(0, mask): z3.Bool(f"target_{mask}") for mask in (1, 3, 5)}
    solver = z3.Solver()
    solver.add(lifted_attack_clause(variables, 0, core), variables[0, 1])
    solver.add(z3.Not(variables[0, 3]), z3.Not(variables[0, 5]))
    assert solver.check() == z3.unsat


def test_long_tasks_are_removed_first_and_final_core_is_independently_replayed():
    source = attack_record(6, [3, 5, 56])
    calls = []

    def factory(size, targets, max_states, **kwargs):
        calls.append(targets)
        return LocalGame(size, targets, max_states, **kwargs)

    core, metadata = minimize_attack(6, source, game_factory=factory, seconds=2)
    assert set(calls[0]) == {3, 5}
    assert set(core["targets"]) == {3, 5}
    assert metadata["core_targets"] < metadata["original_targets"]
    assert verified_attack(6, core["targets"], core["attack"], core["checked_states"])
    with pytest.raises(ValueError, match="count mismatch"):
        verified_attack(6, core["targets"], core["attack"], 999)


def test_pool_deduplicates_source_families_and_shares_smaller_conflicts():
    sources = [attack_record(6, [3, 5]), attack_record(6, [3, 5, 56]),
               attack_record(6, [5, 3, 56])]
    cores, stats = minimize_pool(6, sources, game_factory=LocalGame, seconds=2)
    assert stats["source_attacks"] == 3
    assert stats["unique_families"] == 2
    assert stats["already_implied"] == 1
    assert len(cores) == 1
    assert stats["source_families_implied"] == 2


def test_exact_recombination_checks_all_assignments_and_keeps_each_gain_set():
    tiling = BandTiling(4, (0,), signs=(1,), phases=(0,), column_period=2)
    policies = [pairing_certificate(pairs) for pairs in perfect_matchings(range(4))]
    library = verified_library(4, [*policies, policies[0]])
    assert len(library) == 3
    lines = physical_lines(tiling, 3)
    required = {"one_gain": [0], "empty": [], "uncovered_vertical": [1]}
    results = exact_recombine(tiling, 3, library, required)
    for name in ("one_gain", "empty"):
        expected = []
        for first, second in product(library, repeat=2):
            candidate = [{**first, "kind": 0}, {**second, "kind": 1}]
            if set(required[name]) <= covered_ids(lines, candidate):
                expected.append(line_report(tiling, 3, candidate)["covered"])
        assert results[name]["best"]["coverage"]["covered"] == max(expected)
        assert results[name]["assignments_checked"] == 9
        assert results[name]["status"] == "optimal_within_library"
    assert results["uncovered_vertical"]["status"] == "infeasible_within_library"


def test_footprint_dominance_preserves_every_finite_gain_constrained_optimum():
    tiling = BandTiling(4, (0,), signs=(1,), phases=(0,), column_period=2)
    policies = [pairing_certificate(pairs) for pairs in perfect_matchings(range(4))]
    empty_game = LocalGame(4, [])
    policies.append({"targets": [], "defense": empty_game.certificate(True), "checked_states": 1})
    reduced, witness = footprint_frontier(tiling, 3, [*policies, policies[0]])
    assert len(reduced) < len(policies) + 1
    assert witness["discarded"]
    gains = {str(index): [index] for index in range(32)}
    before = exact_recombine(tiling, 3, policies, gains)
    after = exact_recombine(tiling, 3, reduced, gains)
    for name in gains:
        assert before[name]["status"] == after[name]["status"]
        if "best" in before[name]:
            assert before[name]["best"]["coverage"] == after[name]["best"]["coverage"]


def test_refined_search_imports_checked_attacks_and_verifies_lifted_bound():
    tiling = BandTiling(4, (0,), signs=(1,), phases=(0,))
    empty = LocalGame(4, [])
    initial = partial_record(tiling, 3, [{"kind": 0, "targets": [],
                                        "defense": empty.certificate(True), "checked_states": 1}])
    source = attack_record(4, [3, 6])
    result = search_joint_boundary(tiling, 3, initial, [], reuse_attacks=[source],
                                   lift_attacks=True, minimize_new_attacks=True,
                                   seconds=3, local_seconds=1, max_states=1000,
                                   max_rounds=30, verify_on_return=False)
    assert result["stats"]["reused_attacks"] == 1
    assert result["attack_clause_semantics"] == "protected_subsets_v1"
    assert result["best"]["coverage"]["covered"] > 0
    assert verify_search(result)
