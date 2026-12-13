from copy import deepcopy
from itertools import combinations

import pytest
from test_local_capacity import CELLS, UnknownGame, direct_safe

from connectplay.block_grouped import verify_local_certificate
from connectplay.block_search import LocalGame
from connectplay.local_capacity import digest
from connectplay.weighted_capacity import (
    INDEX_CONVENTION,
    make_weighted_problem,
    search_weighted_capacity,
    verify_weighted_problem,
    verify_weighted_result,
    weighted_report,
)


def problem(threshold, *, other=False):
    weights = [0] * 16
    weights[4] = weights[9 if not other else 13] = 1
    return make_weighted_problem(CELLS, 3, threshold, (2, 2), weights)


def diagonal_initial():
    game = LocalGame(4, [6, 9])
    proof = game.certificate(True)
    return {"targets": list(game.targets), "defense": proof,
            "checked_states": verify_local_certificate(4, list(game.targets), proof, True)}


@pytest.fixture(scope="module")
def answers():
    return [search_weighted_capacity(problem(threshold), initial=diagonal_initial(),
                                     initial_phase=True, max_seconds=5, local_seconds=1)
            for threshold in (1, 2)]


def direct_weighted_count(question, targets):
    """Explicit cells on every finite physical line, independent of masks and reports."""
    width, height = question["periodic_weights"]["period"]
    weights = question["periodic_weights"]["values"]
    count = 0
    for line in question["lines"]:
        x, y = line["start"]
        dx, dy = line["direction"]
        points = {(x + i * dx, y + i * dy) for i in range(question["k"])}
        if any(all(tuple(point) in points for j, point in enumerate(question["cells"])
                   if target >> j & 1) for target in targets):
            count += weights[((y % height) * width + x % width) * 4
                             + line["direction_index"]]
    return count


def test_exact_weighted_objective_and_no_unweighted_floor(answers):
    question = problem(1)
    masks = verify_weighted_problem(question)
    safe_scores = []
    for count in range(len(masks) + 1):
        for targets in combinations(masks, count):
            score = direct_weighted_count(question, targets)
            assert weighted_report(question, targets)["weighted_total"] == score
            if direct_safe(4, targets):
                safe_scores.append(score)
    assert max(safe_scores) == 1
    initial = weighted_report(question, diagonal_initial()["targets"])
    assert initial["total"] == 4 and initial["weighted_total"] == 0
    positive, negative = answers
    assert positive["status"] == "safe" and positive["local_calls"] > 0
    assert positive["best_capacity"]["weighted_total"] == 1
    assert positive["best_capacity"]["total"] < initial["total"]
    assert negative["status"] == "threshold_infeasible" and negative["local_calls"] > 0
    assert negative["weighted_capacity_upper_bound"] == 1
    assert negative["best_capacity"]["total"] == 4
    for result in answers:
        assert "capacity_upper_bound" not in result
        assert verify_weighted_result(result)["verified"]


def test_unknown_cannot_prove_weighted_exclusion_and_resume_is_bound():
    question = problem(2)
    result = search_weighted_capacity(question, game_factory=UnknownGame,
                                     skip_unresolved=True, max_seconds=5, local_seconds=1)
    assert result["status"] == "exploration_exhausted"
    assert result["unresolved"] and result["heuristic_skips"] > 0
    assert result["weighted_capacity_upper_bound"] is None and not result["attack_pool"]
    assert verify_weighted_result(result)["verified"]
    with pytest.raises(ValueError, match="resume problem"):
        search_weighted_capacity(problem(2, other=True), resume=result)
    solved = search_weighted_capacity(question, resume=result, max_seconds=5, local_seconds=1)
    assert solved["status"] == "threshold_infeasible"
    assert verify_weighted_result(solved)["verified"]


def rehash(question):
    question["problem_sha256"] = digest({key: value for key, value in question.items()
                                        if key != "problem_sha256"})


def test_weight_tampering_rejected_even_with_new_problem_hash(answers):
    question = problem(1)
    question["line_weights"][0] = 1
    rehash(question)
    with pytest.raises(ValueError, match="coordinate folding"):
        verify_weighted_problem(question)
    question = problem(1)
    question["periodic_weights"]["index_convention"] = INDEX_CONVENTION + "(transposed)"
    rehash(question)
    with pytest.raises(ValueError, match="weight function"):
        verify_weighted_problem(question)
    for field, value in (("capacity_upper_bound", 1), ("weighted_capacity_upper_bound", 0)):
        result = deepcopy(answers[1])
        result[field] = value
        with pytest.raises(ValueError):
            verify_weighted_result(result)
    result = deepcopy(answers[1])
    result["attack_pool"] = []
    with pytest.raises(ValueError, match="UNSAT"):
        verify_weighted_result(result)


@pytest.mark.parametrize("period,weights", [((2, 2), [1]), ((0, 2), []),
                                          ((2, 2), [True] * 16), ((2, 2), [0] * 16)])
def test_invalid_weight_functions(period, weights):
    with pytest.raises(ValueError, match="weight function"):
        make_weighted_problem(CELLS, 3, 1, period, weights)
