from copy import deepcopy

import pytest

from connectplay.block_grouped import verify_local_certificate
from connectplay.block_search import LocalGame
from connectplay.constrained_capacity import (
    make_constrained_problem,
    search_constrained_capacity,
    verify_constrained_result,
)
from connectplay.local_capacity import digest

CELLS = [(0, 0), (1, 0), (0, 1), (1, 1)]


def pair_defense():
    game = LocalGame(4, [3, 12])
    proof = game.certificate(True)
    return {"targets": list(game.targets), "defense": proof,
            "checked_states": verify_local_certificate(4, list(game.targets), proof, True)}


def problem(horizontal):
    return make_constrained_problem(CELLS, 3, [
        {"name": "total", "directions": [0, 1, 2, 3],
         "minimum": 4 if horizontal else 5},
        {"name": "horizontal", "directions": [0], "minimum": 2 if horizontal else 1},
    ])


def test_simultaneous_positive_and_negative_are_independently_replayed():
    positive = search_constrained_capacity(problem(True), initial=pair_defense(), max_seconds=5)
    negative = search_constrained_capacity(problem(False), max_seconds=5)
    assert positive["status"] == "safe"
    assert negative["status"] == "constraints_infeasible"
    assert verify_constrained_result(positive)["verified"]
    assert verify_constrained_result(negative)["constraints_infeasible"]


def test_constraint_and_attack_tampering_are_rejected():
    result = search_constrained_capacity(problem(False), max_seconds=5)
    bad = deepcopy(result)
    bad["problem"]["constraints"][0]["minimum"] += 1
    bad["problem"]["problem_sha256"] = digest(
        {key: value for key, value in bad["problem"].items() if key != "problem_sha256"}
    )
    with pytest.raises(ValueError):
        verify_constrained_result(bad)
    bad = deepcopy(result)
    bad["attack_pool"] = []
    with pytest.raises(ValueError, match="UNSAT"):
        verify_constrained_result(bad)


def test_verified_attack_pool_can_be_reused_without_changing_the_question():
    first = search_constrained_capacity(problem(False), max_seconds=5)
    resumed = search_constrained_capacity(
        problem(False), reuse_attacks=first["attack_pool"], max_seconds=5
    )
    assert resumed["status"] == "constraints_infeasible"
    assert resumed["rounds"] == 0
    assert resumed["reused_attack_records"] == len(first["attack_pool"])
    assert verify_constrained_result(resumed)["constraints_infeasible"]


def test_attack_pool_can_be_reused_across_constraints_on_the_same_geometry():
    source = search_constrained_capacity(problem(False), max_seconds=5)
    other = make_constrained_problem(CELLS, 3, [
        {"name": "total", "directions": [0, 1, 2, 3], "minimum": 5},
    ])
    reused = search_constrained_capacity(
        other, reuse_attacks=source["attack_pool"], max_seconds=5
    )
    assert reused["reused_attack_records"] == len(source["attack_pool"])
    assert verify_constrained_result(reused)["verified"]
