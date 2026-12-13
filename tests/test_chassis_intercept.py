"""Regression tests for Direction-1 analysis on the 15/16 shared-ring chassis."""

from connectplay.chassis_intercept import (
    analyze_debt_block,
    analyze_surplus_block,
    gap_segment,
    run_potential_duel,
    simulate_two_mine_vs_gap_k6,
    single_target_spillover,
)
from connectplay.shared_ring import TARGETS


def test_debt1_and_surplus1_exact_bounds():
    for lbl in (2, 3, 4, 5, 6, 7):
        lost_01, cnt, _ = analyze_debt_block(lbl)
        assert lost_01 == 0
        assert cnt == 1
        w_skip, b_skip = analyze_surplus_block(lbl)
        assert w_skip is True
        assert b_skip is False


def test_single_target_spillover_counts():
    counts = {
        t: (total, len(leaked))
        for t in TARGETS
        for total, leaked in [single_target_spillover(t)]
    }
    assert counts[(0, 1)] == (6, 6)
    for t in TARGETS[1:]:
        assert counts[t] == (5, 3)


def test_crossing_gap_segments_disjoint():
    segs = [gap_segment(c, 0)[0] for c in range(7)]
    all_pts = [p for s in segs for p in s]
    assert len(all_pts) == 56
    assert len(set(all_pts)) == 56


def test_two_mine_attack_defeats_k6_gap_interception():
    for center in (0, 1):
        out, move, max_wt = simulate_two_mine_vs_gap_k6(white_pick_center=center)
        assert out == "BLACK_WINS"
        assert move == 17
        assert max_wt <= 3


def test_potential_chassis_defeated_at_origin_by_debt_accumulation():
    res = run_potential_duel(start_pt=(0, 0), danger_cnt=5, max_moves=120)
    assert res["outcome"] == "BLACK_WINS"
    assert res["move"] == 72
    assert res["debt_blocks"] >= 10
