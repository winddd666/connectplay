import copy
import random
from itertools import product

import pytest

from connectplay.finite_policy_cover import (
    compile_coverages,
    fold_lines,
    prepare_problem,
    search_cover,
    verify_cover,
    verify_projection,
)


def test_exact_search_and_negative_dag_against_small_complete_products():
    rng = random.Random(76193)
    for _ in range(160):
        count, positions, policies = rng.randrange(1, 8), rng.randrange(1, 5), rng.randrange(1, 5)
        original = [[rng.randrange(1 << count) for _ in range(policies)]
                    for _ in range(positions)]
        best = 0
        for assignment in product(*original):
            covered = 0
            for bits in assignment:
                covered |= bits
            best = max(best, covered.bit_count())
        threshold = rng.randrange(1, count + 1)
        problem = prepare_problem(original, count, threshold)
        result = search_cover(problem, max_nodes=10000, max_seconds=2)
        checked = verify_cover(problem, result)
        assert checked["verified"]
        assert result["status"] == ("feasible" if best >= threshold else "infeasible")


def branch_example():
    # Any two of these three pairs cover at most three of four line classes,
    # while both the total-capacity and all-option-union root bounds equal four.
    problem = prepare_problem([[3, 5, 9], [3, 5, 9]], 4, 4)
    result = search_cover(problem)
    assert result["status"] == "infeasible" and len(result["nodes"]) > 1
    assert verify_cover(problem, result)["finite_period_optimum_proved"]
    return problem, result


@pytest.mark.parametrize("corruption", [
    "missing_branch", "false_leaf", "same_position", "extra_node",
])
def test_negative_proof_rejects_incomplete_or_invented_discharge(corruption):
    problem, result = branch_example()
    root = result["nodes"][result["root"]]
    if corruption == "missing_branch":
        root[3].pop()
    elif corruption == "false_leaf":
        root[2], root[3] = -1, []
    elif corruption == "same_position":
        child = result["nodes"][root[3][0]]
        child[0] = root[0]
    else:
        result["nodes"].append(copy.deepcopy(result["nodes"][0]))
    with pytest.raises(ValueError):
        verify_cover(problem, result)


def test_budget_exhaustion_has_no_negative_root_or_upper_bound():
    problem, _ = branch_example()
    result = search_cover(problem, max_nodes=0)
    assert result["status"] == "unknown" and result["root"] is None
    checked = verify_cover(problem, result)
    assert checked["coverage_upper_bound"] is None
    result["root"] = 0
    with pytest.raises(ValueError):
        verify_cover(problem, result)


def test_every_dropped_policy_needs_actual_superset_coverage_and_source_identity():
    original = [[1, 3, 4, 3]]
    problem = prepare_problem(original, 3, 3)
    assert verify_projection(problem, original)
    assert len(problem["positions"][0]["options"]) == 2
    bad = copy.deepcopy(problem)
    bad["positions"][0]["source_policy_to_superset_option"][2] = 0
    with pytest.raises(ValueError):
        verify_projection(bad, original)
    bad = copy.deepcopy(problem)
    bad["positions"][0]["options"][0]["equal_source_policies"].pop()
    with pytest.raises(ValueError):
        verify_projection(bad, original)


def test_real_line_self_overlap_folds_as_union_and_period_changes_are_rebuilt():
    lines = [(-5, 0, 0), (-3, 0, 0)]
    assert fold_lines(lines, 2, 1).bit_count() == 1
    assert fold_lines(lines, 4, 1).bit_count() == 2
    assert fold_lines(lines, 4, 1, (2, 0)) == fold_lines(lines, 4, 1)
    assert fold_lines([(0, 0, 0), (0, 0, 1)], 2, 1).bit_count() == 2


def test_catalog_projection_keeps_all_positions_and_target_subset_direction():
    occurrences = [{"kind": 0, "lines_by_intersection": [
        {"mask": 7, "real_lines": [{"start": [-5, 0], "direction": [1, 0]},
                                   {"start": [-3, 0], "direction": [1, 0]}]},
        {"mask": 12, "real_lines": [{"start": [0, 0], "direction": [0, 1]}]},
    ]}]
    ids, values = compile_coverages(occurrences, [[3], [12], [3, 12], [15]], (2, 1), (2, 1))
    assert ids == [[0, 0, 0], [1, 0, 0]]
    assert [bits.bit_count() for bits in values[0]] == [2, 1, 3, 0]
    assert values[0][0] == values[1][0]
    assert values[0][1] != values[1][1]


def test_success_requires_a_complete_actual_assignment():
    problem = prepare_problem([[3, 5], [3, 5]], 3, 3)
    result = search_cover(problem)
    assert result["status"] == "feasible"
    result["chosen_options"] = [0, 0]
    with pytest.raises(ValueError):
        verify_cover(problem, result)
