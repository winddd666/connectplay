"""The finite candidate screen must preserve original choices and periodic unions."""

import itertools
import random
from copy import deepcopy

import pytest

from connectplay.static_pairing_pricing import price_above_kind_max
from tools.run_pairing_column_generation import check_pricing_identity, finite_candidate


def test_finite_screen_matches_all_unpruned_original_assignments():
    rng = random.Random(936688)
    for _ in range(160):
        actual = [
            [{line for line in range(12) if rng.randrange(3) == 0} for _ in range(8)]
            for _ in range(2)
        ]
        counts = [
            [{line: rng.randrange(1, 4) for line in policy} for policy in kind] for kind in actual
        ]
        result = finite_candidate(counts)
        optimum = max(
            len(actual[0][a] | actual[1][b]) for a, b in itertools.product(range(8), repeat=2)
        )
        assert result["coverage"] == optimum
        a, b = result["selection"]
        assert len(actual[0][a] | actual[1][b]) == optimum
        for kind, witnesses in enumerate(result["containment_witnesses"]):
            for witness in witnesses:
                assert actual[kind][witness["policy"]] <= actual[kind][witness["dominator"]]


def test_parent_requires_exact_original_problem_identity_even_for_valid_other_problem():
    original = {
        "cells": [[0, 0], [1, 0]],
        "period": [1, 1],
        "weights": [[1, 2], [0, 1], [0, 1], [0, 1]],
        "old_kind_maximum": [0, 1],
    }
    result = price_above_kind_max(
        original["cells"], original["period"], original["weights"], original["old_kind_maximum"]
    )
    check_pricing_identity(result, original)
    changed = deepcopy(original)
    changed["cells"][0][0] = -1
    with pytest.raises(ValueError, match="pricing response changed"):
        check_pricing_identity(result, changed)
