"""Tests for Recursive Hub-Split nested shared rings and Z3+CEGIS periodic-tile solver."""

from connectplay.nested_ring import (
    canonical_pts,
    cegis_solve_tile,
    nested_shared_ring_examples,
    verify_and_replay,
    voronoi_domain,
)
from connectplay.shared_ring import POINTS as SR_POINTS


def test_nested_shared_ring_examples_safe_and_replayable():
    examples = nested_shared_ring_examples()
    assert len(examples["nested_10_disjoint"][1]) == 15
    assert len(examples["nested_10_shared"][1]) == 15
    assert len(examples["hybrid_10"][1]) == 13
    assert len(examples["nested_8"][1]) == 11
    for name, (size, targets) in examples.items():
        safe, states = verify_and_replay(size, targets)
        assert safe is True, f"{name} should be White-safe"
        assert states > 0


def test_cegis_reproduces_shared_ring_exact_30_of_32():
    st30, targets30 = cegis_solve_tile(SR_POINTS, (8, 2, 1), 8, target_cov=30, time_budget=3.0)
    st31, _ = cegis_solve_tile(SR_POINTS, (8, 2, 1), 8, target_cov=31, time_budget=3.0)
    assert st30 == "sat"
    assert len(targets30) == 7
    assert st31 == "unsat"


def test_cegis_rules_out_representative_10_and_12_voronoi_above_15_16():
    dom10 = canonical_pts(voronoi_domain((10, 3, 1)))
    st10, _ = cegis_solve_tile(dom10, (10, 3, 1), 10, target_cov=38, time_budget=15.0)
    assert st10 == "unsat"

    dom12 = canonical_pts(voronoi_domain((4, 2, 3)))
    st12, _ = cegis_solve_tile(dom12, (4, 2, 3), 12, target_cov=46, time_budget=15.0)
    assert st12 == "unsat"
