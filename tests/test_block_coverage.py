"""Partial coverage is a checked lower bound, never an incomplete global defense."""

from copy import deepcopy
from itertools import product

import pytest

pytest.importorskip("z3")

from connectplay.block_coverage import (
    compose_library,
    diagnose_gaps,
    line_report,
    search_coverage,
    verify_partial,
    verify_repairs,
)
from connectplay.block_search import BandTiling, LocalGame, intersections, replay_local
from connectplay.zetters import TARGETS


def zetters_initial():
    game = LocalGame(12, TARGETS)
    rows = game.certificate(True)
    count = replay_local(12, list(TARGETS), rows, True)
    return [{"kind": kind, "targets": list(TARGETS), "defense": rows, "checked_states": count}
            for kind in (0, 1)]


def test_known_eight_and_seven_coverage_and_forgery():
    tiling = BandTiling(4, (0, 1, 2))
    initial = zetters_initial()
    assert line_report(tiling, 8, initial)["covered"] == 96
    result = search_coverage(tiling, initial=initial, max_rounds=0)
    assert result["coverage"]["covered"] == 88
    assert len(result["coverage"]["gaps"]) == 8
    verify_partial(result)
    forged = deepcopy(result)
    forged["coverage"]["covered"] = 96
    with pytest.raises(ValueError, match="coverage"):
        verify_partial(forged)
    forged = deepcopy(result)
    forged["coverage"]["gaps"][0]["parts"][0]["points"][0][0] += 24
    with pytest.raises(ValueError, match="coordinates"):
        verify_partial(forged)
    forged = deepcopy(result)
    forged["upper_bound"] = 87
    with pytest.raises(ValueError, match="bounds"):
        verify_partial(forged)
    forged = deepcopy(result)
    forged.pop("upper_bound")
    forged["status"] = "optimal"
    with pytest.raises(ValueError, match="upper bound"):
        verify_partial(forged)


def test_small_optimum_against_exhaustive_target_families():
    tiling = BandTiling(2, (0, 0), shared=True)
    lines = intersections(tiling, 3)
    pool = sorted({mask for line in lines for _, mask in line})
    optimum = 0
    for flags in product((False, True), repeat=len(pool)):
        targets = [t for t, enabled in zip(pool, flags, strict=True) if enabled]
        if LocalGame(4, targets).safe():
            coverage = sum(any(t & mask == t for _, mask in line for t in targets)
                           for line in lines)
            optimum = max(optimum, coverage)
    result = search_coverage(tiling, 3)
    verify_partial(result)
    assert result["status"] == "optimal"
    assert result["coverage"]["covered"] == result["upper_bound"] == optimum


def test_known_missing_lines_cannot_be_added_to_unchanged_zetters_targets():
    result = search_coverage(BandTiling(4, (0, 1, 2)), initial=zetters_initial(), max_rounds=0)
    repairs = diagnose_gaps(result)
    assert repairs and all(r["status"] == "conflict" for r in repairs)
    for repair in repairs:
        replay_local(12, repair["targets"], repair["choices"], False)
    result["repairs"] = repairs
    verify_repairs(result)
    forged = deepcopy(result)
    forged["repairs"][0]["targets"].pop()
    with pytest.raises(ValueError, match="changed existing"):
        verify_repairs(forged)


def test_local_exhaustion_retains_certified_incumbent():
    result = search_coverage(BandTiling(4, (0, 1, 2)), initial=zetters_initial(), max_states=0)
    assert result["status"] == "local_limit"
    assert result["coverage"]["covered"] == 88
    verify_partial(result)


def test_library_reuses_known_defense_but_does_not_claim_global_optimality():
    result = compose_library(BandTiling(4, (0, 1, 2), column_period=2), 7, zetters_initial())
    verify_partial(result)
    assert result["coverage"]["covered"] == 176
    assert result["coverage"]["total"] == 192
    assert result["library_size"] == 1
    assert result["status"] == "library_optimal"
    assert "upper_bound" not in result


def test_minimization_limit_keeps_valid_nonminimal_attack():
    result = search_coverage(BandTiling(4, (0, 1, 2)), initial=zetters_initial(),
                             max_rounds=1, minimize_states=0)
    verify_partial(result)
    assert result["coverage"]["covered"] == 88
    assert len(result["attacks"]) == 1
    assert result["minimize_calls"] > 0
    assert result["minimize_limits"] == result["minimize_calls"]
