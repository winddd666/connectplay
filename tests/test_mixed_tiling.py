"""Regression tests for periodic multi-tile (heterogeneous) exact cover + net coverage."""

from connectplay.mixed_tiling import build_tile_library, solve_mixed_tiling


def test_mixed_tiling_reproduces_shared_ring_on_area_8():
    lib = build_tile_library()
    assert len(lib) == 10
    st30, info30 = solve_mixed_tiling((8, 2, 1), 8, target_cov=30, library=lib, time_budget=3.0)
    st31, _ = solve_mixed_tiling((8, 2, 1), 8, target_cov=31, library=lib, time_budget=3.0)
    assert st30 == "sat"
    assert info30[0] == 30
    assert st31 == "unsat"


def test_mixed_tiling_rules_out_representative_lattices_above_15_16():
    lib = build_tile_library()
    cases = [
        ((10, 2, 1), 10, 38),
        ((12, 4, 1), 12, 46),
        ((14, 4, 1), 14, 53),
        ((4, 0, 4), 16, 61),
        ((18, 4, 1), 18, 68),
        ((20, 8, 1), 20, 76),
    ]
    for lat, area, target in cases:
        st, _ = solve_mixed_tiling(lat, area, target_cov=target, library=lib, time_budget=15.0)
        assert st == "unsat", f"expected unsat for lat={lat}, area={area}, target={target}"
