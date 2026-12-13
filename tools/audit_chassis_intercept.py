"""Reproduce Direction-1 analysis: 15/16 shared-ring chassis + interception + counter-threats."""

from connectplay.chassis_intercept import (
    analyze_debt_block,
    analyze_surplus_block,
    gap_segment,
    run_potential_duel,
    simulate_two_mine_vs_gap_k6,
    single_target_spillover,
)
from connectplay.shared_ring import TARGETS


def main():
    print("=== 1. Debt-1 and Surplus-1 exact local games (outer labels 2..7) ===")
    for lbl in (2, 3, 4, 5, 6, 7):
        lost_01, cnt, done = analyze_debt_block(lbl)
        w_skip, b_skip = analyze_surplus_block(lbl)
        print(
            f"  label={lbl}: debt1=(lost_01={lost_01}, max_lost={cnt}, example={[TARGETS[i] for i in done]}), "
            f"surplus1=(white_skip={w_skip}, black_forced_skip={b_skip})"
        )

    print("\n=== 2. Real 7-in-a-row spillover when one target in (0,0) is lost ===")
    for t in TARGETS:
        total, leaked = single_target_spillover(t)
        print(f"  target={t}: leaked={len(leaked)}/{total}")

    print("\n=== 3. Disjointness of 7 gap segments crossing H={(c,0):c=0..6} ===")
    segs = [gap_segment(c, 0)[0] for c in range(7)]
    all_pts = [p for s in segs for p in s]
    print(f"  total_cells={len(all_pts)}, unique_cells={len(set(all_pts))}")

    print("\n=== 4. 2-mine 17-move attack vs chassis + K=6 gap interception ===")
    for center in (0, 1):
        out, move, max_wt = simulate_two_mine_vs_gap_k6(white_pick_center=center)
        print(f"  white_pick_center={center}: {out} at black_move={move}, max_white_live={max_wt}")

    print("\n=== 5. Adaptive red-team black vs PotentialChassisWhite(danger_cnt=5) ===")
    for sp in ((0, 0), (2, 2), (5, 5)):
        res = run_potential_duel(start_pt=sp, danger_cnt=5, max_moves=120)
        print(
            f"  start={sp}: {res['outcome']} at move={res['move']} "
            f"(debts={res['debts']}, debt_blocks={res['debt_blocks']})"
        )


if __name__ == "__main__":
    main()
