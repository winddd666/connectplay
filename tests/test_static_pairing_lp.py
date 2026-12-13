import json
import random
from copy import deepcopy
from fractions import Fraction
from itertools import combinations
from pathlib import Path

import pytest

from connectplay.static_pairing_lp import (
    certificate_from_values,
    check_dual,
    check_fractional_witness,
    rational,
    semantic_sha256,
)
from connectplay.static_pairing_lp_highs import recover


def matchings(vertices):
    if not vertices:
        yield []
        return
    first, *rest = vertices
    for i, second in enumerate(rest):
        for tail in matchings(rest[:i] + rest[i + 1 :]):
            yield [(first, second), *tail]


def problem(size, masks, *, residues=None, signatures=None):
    residues = list(range(len(masks))) if residues is None else residues
    return {
        "size": size,
        "line_count": max(residues, default=0) + 1,
        "kinds": [
            {
                "line_masks": masks,
                "residues": residues,
                "policy_signatures": [0] if signatures is None else signatures,
            }
        ],
    }


def uniform_pair_dual(value, weights):
    kind, size = value["kinds"][0], value["size"]
    b = [weights[r] for r in kind["residues"]]
    largest = max(
        sum(q for m, q in zip(kind["line_masks"], b, strict=True) if m >> a & 1 and m >> c & 1)
        for a, c in combinations(range(size), 2)
    )
    u = [largest / 2] * size
    return certificate_from_values(value, weights, [([0] * len(b), b, u, sum(u))])


def matching_value(value, weights, matching):
    size, kind = value["size"], value["kinds"][0]
    all_pairs = list(combinations(range(size), 2))
    x = [int(pair in matching) for pair in all_pairs]
    y = [
        int(any(mask >> a & 1 and mask >> b & 1 for a, b in matching))
        for mask in kind["line_masks"]
    ]
    return check_fractional_witness(kind, size, weights, x, y)


def test_every_four_cell_weight_family_and_every_matching():
    masks = [m for m in range(1, 16) if m.bit_count() >= 2]
    value = problem(4, masks)
    full = list(matchings(list(range(4))))
    assert len(full) == 3
    for family in range(1 << len(masks)):
        weights = [Fraction((family >> i) & 1) for i in range(len(masks))]
        cert = uniform_pair_dual(value, weights)
        bound = rational(check_dual(value, cert)["kinds"][0]["matching_relaxation_bound"])
        for matching in full:
            assert matching_value(value, weights, matching) <= bound


def test_every_six_cell_matching_random_rational_line_weights():
    masks = [m for m in range(1, 64) if m.bit_count() >= 2]
    value = problem(6, masks)
    full = list(matchings(list(range(6))))
    assert len(full) == 15
    rng = random.Random(1506)
    for _ in range(96):
        weights = [Fraction(rng.randrange(7), 6) for _ in masks]
        cert = uniform_pair_dual(value, weights)
        bound = rational(check_dual(value, cert)["kinds"][0]["matching_relaxation_bound"])
        for matching in full:
            assert matching_value(value, weights, matching) <= bound


def test_fractional_odd_cycle_is_not_an_integral_matching():
    value = problem(4, [3, 5, 6])
    weights = [Fraction(1)] * 3
    cert = certificate_from_values(
        value, weights, [([0, 0, 0], weights, [Fraction(1, 2)] * 3 + [0], Fraction(3, 2))]
    )
    assert check_dual(value, cert)["kinds"][0]["matching_relaxation_bound"] == [3, 2]
    pairs = list(combinations(range(4), 2))
    x = [Fraction(1, 2) if max(pair) < 3 else 0 for pair in pairs]
    assert check_fractional_witness(
        value["kinds"][0], 4, weights, x, [Fraction(1, 2)] * 3
    ) == Fraction(3, 2)
    assert max(matching_value(value, weights, m) for m in matchings(list(range(4)))) == 1


def test_four_cell_or_cap_prevents_pair_double_counting():
    value = problem(4, [15])
    weights = [Fraction(1)]
    cert = certificate_from_values(value, weights, [([1], [0], [0] * 4, 1)])
    assert check_dual(value, cert)["kinds"][0]["matching_relaxation_bound"] == [1, 1]
    x = [1, 0, 0, 0, 0, 1]
    assert check_fractional_witness(value["kinds"][0], 4, weights, x, [1]) == 1
    with pytest.raises(ValueError, match="OR cap"):
        check_fractional_witness(value["kinds"][0], 4, weights, x, [2])


def test_distinct_actual_lines_with_same_residue_keep_multiplicity():
    value = problem(4, [3, 3], residues=[0, 0])
    cert = certificate_from_values(value, [Fraction(1)], [([0, 0], [1, 1], [1, 1, 0, 0], 2)])
    assert check_dual(value, cert)["kinds"][0]["matching_relaxation_bound"] == [2, 1]
    bad = deepcopy(cert)
    bad["local_duals"][0]["u"] = [[1, 2], [1, 2], [0, 1], [0, 1]]
    bad["local_duals"][0]["t"] = [1, 1]
    bad["upper_bound"] = [1, 1]
    with pytest.raises(ValueError, match="cell pair"):
        check_dual(value, bad)


def test_floating_recovery_repairs_both_local_duals_and_ignores_t():
    value = problem(4, [3, 5, 6], signatures=[7])
    # q[3], t[1], a[3], b[3], u[4]. The fake t and deficient u cannot survive.
    vector = [1.0000001, 1, 1, -999, 0, 0, 0, 1, 1, 1, 0.499, 0.499, 0.499, 0]
    cert = recover(value, vector, [(4, 7, 10)], denominator=1000)
    checked = check_dual(value, cert)
    assert checked["kinds"][0]["declared_policy_maximum"] == [3, 1]
    assert rational(checked["kinds"][0]["kind_bound"]) >= 3
    with pytest.raises(ValueError, match="nonfinite"):
        recover(value, [float("nan"), *vector[1:]], [(4, 7, 10)], denominator=1000)


def test_every_dual_layer_and_identity_rejects_tampering():
    value = problem(4, [3, 5, 6])
    cert = certificate_from_values(
        value, [Fraction(1)] * 3, [([0] * 3, [1] * 3, [Fraction(1, 2)] * 3 + [0], Fraction(3, 2))]
    )
    variants = []
    for key, val in [("a", []), ("b", [[0, 1]] * 3), ("u", [[0, 1]] * 4), ("t", [1, 1])]:
        bad = deepcopy(cert)
        bad["local_duals"][0][key] = val
        variants.append(bad)
    for key, val in [
        ("problem_sha256", "0" * 64),
        ("weights", [[2, 1]] * 3),
        ("upper_bound", [0, 1]),
        ("local_duals", []),
    ]:
        bad = deepcopy(cert)
        bad[key] = val
        variants.append(bad)
    for bad in variants:
        with pytest.raises(ValueError):
            check_dual(value, bad)
    bad_value = deepcopy(value)
    bad_value["kinds"][0]["line_masks"][0] = 1
    cert["problem_sha256"] = semantic_sha256(bad_value)
    with pytest.raises(ValueError, match="intersection"):
        check_dual(bad_value, cert)


def test_real_25_residue_weights_contain_both_complete_pairing_12_controls():
    from connectplay.label_transport import line_catalog

    root = (
        Path(__file__).resolve().parents[1]
        / "certificates/defense-label-transport-v1/g0-weighted25-pairing-control"
    )
    for number in (0, 1):
        actual = json.loads((root / f"kind-{number}/problem.json").read_bytes())
        positive = json.loads((root / f"kind-{number}/result.json").read_bytes())
        rows = line_catalog(actual["cells"])
        width, height = actual["period"]
        value = problem(
            24,
            [row[3] for row in rows],
            residues=[4 * ((y % height) * width + x % width) + d for x, y, d, _ in rows],
        )
        value["line_count"] = 192
        weights = list(map(Fraction, actual["weights"]))
        b = [weights[r] for r in value["kinds"][0]["residues"]]
        cert = certificate_from_values(
            value, weights, [([0] * len(b), b, [Fraction(1, 2)] * 24, 12)]
        )
        assert check_dual(value, cert)["kinds"][0]["matching_relaxation_bound"] == [12, 1]
        matching = [tuple(pair) for pair in positive["pairs"]]
        assert matching_value(value, weights, matching) == 12
        cert["local_duals"][0]["t"] = [5 - number, 1]
        with pytest.raises(ValueError, match="matching relaxation"):
            check_dual(value, cert)
