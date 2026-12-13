"""Nonbinary small-game controls and exact original-dual provenance checks."""

import hashlib
import json
from copy import deepcopy
from fractions import Fraction
from itertools import combinations
from pathlib import Path

import pytest
from test_local_capacity import CELLS, UnknownGame, direct_safe
from test_weighted_capacity import diagonal_initial

from connectplay.local_capacity import digest, make_capacity_problem
from connectplay.periodic_capacity import check_bound
from connectplay.rational_weighted_capacity import (
    bound_parameters,
    make_rational_weighted_problem,
    rational_weighted_report,
    search_rational_weighted_capacity,
    verify_rational_weighted_problem,
    verify_rational_weighted_result,
)
from connectplay.weighted_capacity import make_weighted_problem


def small_bound(maximum, *, other=False):
    weights = [Fraction(0)] * 16
    weights[4], weights[13 if other else 9] = Fraction(1, 2), Fraction(1)
    policy = {4 if maximum == Fraction(1, 2) else (13 if other else 9): 1}
    certificate = check_bound([[policy]], 16, weights)
    assert Fraction(*certificate["kind_maxima"][0]) == maximum
    return json.dumps({"geometry_index": 0, "tiling": None, "period": [2, 2],
                       "result": {"status": "bound_verified_above_threshold",
                                  "certificate": certificate}}).encode()


def problem(maximum=Fraction(1, 2), *, other=False):
    raw = small_bound(maximum, other=other)
    return make_rational_weighted_problem(CELLS, 3, raw, 0,
                expected_bound_sha256=hashlib.sha256(raw).hexdigest())


def direct_rational_score(question, targets):
    """Sum each real physical line using the original bound's rational weights."""
    record = json.loads(question["weight_source"]["source_record_json"])
    weights = list(map(lambda p: Fraction(*p), record["result"]["certificate"]["weights"]))
    width, height = record["period"]
    count = Fraction(0)
    for line in question["lines"]:
        x, y = line["start"]
        dx, dy = line["direction"]
        points = {(x + i * dx, y + i * dy) for i in range(question["k"])}
        if any(all(tuple(point) in points for j, point in enumerate(question["cells"])
                   if target >> j & 1) for target in targets):
            count += weights[((y % height) * width + x % width) * 4
                             + line["direction_index"]]
    return count


@pytest.fixture(scope="module")
def answers():
    return [search_rational_weighted_capacity(problem(value), initial=diagonal_initial(),
                 max_seconds=5, local_seconds=1, initial_phase=True)
            for value in (Fraction(1, 2), Fraction(1))]


def test_nonbinary_safe_and_exclusion_match_all_actual_four_cell_families(answers):
    question = problem()
    masks = verify_rational_weighted_problem(question)
    assert question["periodic_weights"]["scale"] == 2
    assert question["threshold"] == 2
    safe = []
    for count in range(len(masks) + 1):
        for targets in combinations(masks, count):
            score = direct_rational_score(question, targets)
            report = rational_weighted_report(question, targets)
            assert report["weighted_total"] == 2 * score
            assert Fraction(*report["rational_weighted_total"]) == score
            if direct_safe(4, targets):
                safe.append(report["weighted_total"])
    assert max(safe) == 2
    positive, negative = answers
    assert positive["status"] == "safe"
    assert positive["best_capacity"]["weighted_total"] == 2
    assert positive["best_capacity"]["total"] < 4
    assert negative["problem"]["threshold"] == 3
    assert negative["status"] == "threshold_infeasible"
    assert negative["weighted_capacity_upper_bound"] == 2
    assert negative["rational_weighted_capacity_upper_bound"] == [1, 1]
    for answer in answers:
        assert verify_rational_weighted_result(answer)["verified"]


def test_unknown_never_becomes_a_negative_cut_and_resume_is_source_bound():
    question = problem(Fraction(1))
    answer = search_rational_weighted_capacity(question, game_factory=UnknownGame,
                 skip_unresolved=True, max_seconds=5, local_seconds=1)
    assert answer["status"] == "exploration_exhausted"
    assert answer["unresolved"] and not answer["attack_pool"]
    assert answer["weighted_capacity_upper_bound"] is None
    assert answer["rational_weighted_capacity_upper_bound"] is None
    assert verify_rational_weighted_result(answer)["verified"]
    with pytest.raises(ValueError, match="resume problem"):
        search_rational_weighted_capacity(problem(Fraction(1), other=True), resume=answer)
    resumed = search_rational_weighted_capacity(question, resume=answer,
                                               max_seconds=5, local_seconds=1)
    assert resumed["status"] == "threshold_infeasible"
    assert verify_rational_weighted_result(resumed)["verified"]


def rehash(question):
    question["problem_sha256"] = digest({key: value for key, value in question.items()
                                         if key != "problem_sha256"})


@pytest.mark.parametrize("change", ["scale", "threshold", "old_maximum", "kind",
                                   "integer_weight", "real_weight", "lost_real_line",
                                   "folded_index", "source_weights", "source_sha"])
def test_forged_problem_rejected_after_rehash(change):
    question = problem()
    if change == "scale":
        question["periodic_weights"]["scale"] *= 2
        question["weight_source"]["scale"] *= 2
    elif change == "threshold":
        question["threshold"] += 1
    elif change == "old_maximum":
        question["weight_source"]["scaled_kind_maximum"] += 1
    elif change == "kind":
        question["weight_source"]["kind_index"] = 1
    elif change == "integer_weight":
        question["periodic_weights"]["values"][4] += 1
    elif change == "real_weight":
        question["line_weights"][0] += 1
    elif change == "lost_real_line":
        question["lines"].pop()
        question["line_weights"].pop()
        question["line_periodic_indices"].pop()
    elif change == "folded_index":
        question["line_periodic_indices"][0] += 1
    elif change == "source_weights":
        record = json.loads(question["weight_source"]["source_record_json"])
        record["result"]["certificate"]["weights"][4] = [1, 3]
        question["weight_source"]["source_record_json"] = json.dumps(record)
    else:
        question["weight_source"]["source_file_sha256"] = "0" * 64
    rehash(question)
    with pytest.raises(ValueError):
        verify_rational_weighted_problem(question)


def test_maximum_must_be_integral_under_the_weight_lcm_and_bound_bytes_are_fixed():
    raw = small_bound(Fraction(1, 2))
    record = json.loads(raw)
    certificate = record["result"]["certificate"]
    certificate["kind_maxima"][0] = [1, 3]
    weights = [Fraction(*p) for p in certificate["weights"]]
    upper = 16 - sum(weights) + Fraction(1, 3)
    certificate["upper_bound"] = [upper.numerator, upper.denominator]
    density = upper / 16
    certificate["density_upper_bound"] = [density.numerator, density.denominator]
    with pytest.raises(ValueError, match="not integral"):
        bound_parameters(json.dumps(record).encode(), 0)
    with pytest.raises(ValueError, match="byte SHA"):
        bound_parameters(raw + b"\n", 0, hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError, match="0/1"):
        make_weighted_problem(CELLS, 3, 1, (2, 2), [2] * 16)


def test_result_has_scaled_units_and_requires_replayed_negative_evidence(answers):
    negative = answers[1]
    for field, value in (("capacity_upper_bound", 2), ("weight_scale", 1),
                         ("weighted_capacity_upper_bound", 2.0),
                         ("rational_weighted_capacity_upper_bound", [1, 2])):
        bad = deepcopy(negative)
        bad[field] = value
        with pytest.raises(ValueError):
            verify_rational_weighted_result(bad)
    bad = deepcopy(negative)
    bad["attack_pool"] = []
    with pytest.raises(ValueError, match="UNSAT"):
        verify_rational_weighted_result(bad)


def test_real_293_half_weight_dual_binds_actual_kind_and_every_physical_line():
    project = Path(__file__).resolve().parents[1]
    path = project / ("certificates/defense-periodic-highs-v1/deployment-v2/completed/"
                      "results/case-001/geometry-001.json")
    raw = path.read_bytes()
    bound = json.loads(raw)
    catalog = json.loads((project / "certificates/defense-policy-capacity-v1/"
                          "capacity-target-universes.json").read_bytes())
    occurrences = [row for row in catalog["physical_occurrences"] if row["geometry_index"] == 1]
    for occurrence in occurrences:
        source = {key: occurrence[key] for key in ("geometry_index", "kind", "tile", "tiling")}
        question = make_rational_weighted_problem(occurrence["cells"], 7, raw,
            occurrence["kind"], source=source,
            expected_bound_sha256=hashlib.sha256(raw).hexdigest())
        assert question["periodic_weights"]["scale"] == 2
        maximum = Fraction(*bound["result"]["certificate"]["kind_maxima"][occurrence["kind"]])
        assert question["threshold"] == 2 * maximum + 1
        assert len(question["lines"]) == sum(len(row["real_lines"])
                                            for row in occurrence["lines_by_intersection"])
        targets = [row["mask"] for row in occurrence["lines_by_intersection"]]
        assert rational_weighted_report(question, targets)["weighted_total"] == (
            2 * direct_rational_score(question, targets))
        assert len(set(question["line_periodic_indices"])) < len(question["line_periodic_indices"])
        question["source"]["kind"] ^= 1
        rehash(question)
        with pytest.raises(ValueError, match="geometry and kind"):
            verify_rational_weighted_problem(question)


@pytest.mark.parametrize("change", ["translated_cells", "label_permutation",
                                   "same_kind_wrong_tile"])
def test_source_label_binding_rejects_a_complete_but_different_physical_problem(change):
    project = Path(__file__).resolve().parents[1]
    raw = (project / "certificates/defense-periodic-highs-v1/deployment-v2/completed/"
           "results/case-001/geometry-001.json").read_bytes()
    catalog = json.loads((project / "certificates/defense-policy-capacity-v1/"
                          "capacity-target-universes.json").read_bytes())
    occurrence = next(row for row in catalog["physical_occurrences"] if row["geometry_index"] == 1)
    source = {key: deepcopy(occurrence[key])
              for key in ("geometry_index", "kind", "tile", "tiling")}
    question = make_rational_weighted_problem(occurrence["cells"], 7, raw,
                                              occurrence["kind"], source=source)
    if change == "same_kind_wrong_tile":
        question["source"]["tile"][0] += 1
    else:
        if change == "translated_cells":
            question["cells"] = [[x + 1, y] for x, y in question["cells"]]
        else:
            question["cells"][0], question["cells"][1] = question["cells"][1], question["cells"][0]
        # Rebuild the complete geometry and all weights, not just a stale hash.
        plain = make_capacity_problem(question["cells"], 7, 1)
        question["lines"] = plain["lines"]
        width, height = question["periodic_weights"]["period"]
        question["line_periodic_indices"] = [
            4 * ((line["start"][1] % height) * width + line["start"][0] % width)
            + line["direction_index"] for line in question["lines"]]
        question["line_weights"] = [question["periodic_weights"]["values"][index]
                                    for index in question["line_periodic_indices"]]
    rehash(question)
    with pytest.raises(ValueError, match="source tiling and physical block labels differ"):
        verify_rational_weighted_problem(question)
