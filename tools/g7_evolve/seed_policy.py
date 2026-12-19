"""Initial seed policy for H_4^* (4 x inf) Persistent Local Pairing Ledger + Local Rewiring.

Domain Context (from Tracks 1-51):
- Target: Seam-free 4 x inf hypergraph H_4^* (horizontal/diagonal 4-edges + vertical 7-edges).
- Hard Contract enforced by harness:
  1. Committed ledger P is a set of pairwise disjoint empty cell pairs {u, v}.
  2. Whenever Maker plays on any cell u in P, the harness AUTOMATICALLY replies with its
     partner v and retires {u, v} (zero double-borrowing).
  3. This function is ONLY called when Maker plays on an UNCOMMITTED empty cell `black_move`.
  4. Must return `(white_move, new_ledger_pairs)` where:
     - `white_move` is an empty cell within vertical torus distance <= `max_radius` of `black_move`.
     - `new_ledger_pairs` is an iterable of disjoint empty `(u, v)` pairs (none touching `white_move`,
       `black`, or `white`).
     - At most `max_rewire` existing pairs from `ledger` may be removed/rewired, and EVERY added
       or removed pair must lie within vertical distance <= `max_radius` of `black_move`.
- Goal:
  Survive dual-center / multi-center attacks on 4 x 20 y-torus while keeping the residual
  uncovered Erdős-Selfridge potential (edges not hit by White and not containing any pair in P)
  strictly bounded in every 4 x 8 sliding window.
"""

from __future__ import annotations

from h4_env import H4Torus, W, cell_dy


# EVOLVE-BLOCK-START
def choose_response_and_pairs(
    torus: H4Torus,
    black: int,
    white: int,
    ledger: dict[int, int],
    black_move: int,
    max_radius: int = 4,
    max_rewire: int = 2,
) -> tuple[int, list[tuple[int, int]]]:
    """Baseline greedy local response + local pair locking inside the 4 x (2R+1) window."""
    L = torus.L
    occ = black | white
    by = black_move // W

    # Current committed pairs as a mutable set of normalized (u, v)
    pairs: set[tuple[int, int]] = set()
    for u, v in ledger.items():
        if u < v:
            pairs.add((u, v))

    pair_masks = [(1 << u) | (1 << v) for u, v in pairs]

    # Candidate empty cells within local window
    win_cells = [c for c in torus.window_cells(by, max_radius) if not (occ & (1 << c))]

    # Identify urgent uncovered live edges touching the window
    urgent_edges = []
    for e in torus.edges:
        if e.mask & white:
            continue
        if any((e.mask & pm) == pm for pm in pair_masks):
            continue
        rem_mask = e.mask & ~black
        rem = rem_mask.bit_count()
        # Focus on edges that already have Black stones or touch black_move
        if (e.mask & (1 << black_move)) or rem <= 3:
            urgent_edges.append((e, rem, rem_mask))

    # 1. Pick white_move among uncommitted local cells (fallback: rewire 1 pair if forced)
    uncommitted_win = [c for c in win_cells if c not in ledger]

    def score_white_cell(c: int) -> float:
        bit = 1 << c
        sc = 0.0
        for e, rem, _ in urgent_edges:
            if e.mask & bit:
                if rem == 1:
                    sc += 10000.0
                elif rem == 2:
                    sc += 40.0 if e.kind != "V7" else 30.0
                elif rem == 3:
                    sc += 6.0 if e.kind != "V7" else 4.0
                else:
                    sc += 1.0
        # Slight preference for staying close to black_move
        sc -= 0.15 * cell_dy(black_move, c, L)
        return sc

    if uncommitted_win:
        w_move = max(uncommitted_win, key=score_white_cell)
    else:
        # Must rewire one local pair to free a cell
        w_move = max(win_cells, key=score_white_cell)
        if w_move in ledger:
            p = ledger[w_move]
            pairs.discard((min(w_move, p), max(w_move, p)))

    new_white = white | (1 << w_move)
    occ_after = occ | (1 << w_move)

    # 2. Greedily lock up to 2 new disjoint pairs inside the local window to neutralize
    # remaining uncovered high-threat edges (especially rem == 2 or rem == 3).
    used_in_ledger: set[int] = set()
    for u, v in pairs:
        used_in_ledger.add(u)
        used_in_ledger.add(v)

    free_local = [c for c in win_cells if not (occ_after & (1 << c)) and c not in used_in_ledger]

    for _ in range(2):
        # Recompute active uncovered edges
        cur_pms = [(1 << u) | (1 << v) for u, v in pairs]
        active = []
        for e in torus.edges:
            if e.mask & new_white:
                continue
            if any((e.mask & pm) == pm for pm in cur_pms):
                continue
            rem_mask = e.mask & ~black
            rem = rem_mask.bit_count()
            if rem <= 3 or (e.mask & (1 << black_move)):
                wgt = 0.5 ** rem
                if rem == 2:
                    wgt *= 8.0
                elif rem == 3:
                    wgt *= 2.5
                active.append((e.mask, wgt))

        best_pair: tuple[int, int] | None = None
        best_gain = 0.05
        n_free = len(free_local)
        for i in range(n_free):
            u = free_local[i]
            for j in range(i + 1, n_free):
                v = free_local[j]
                if cell_dy(u, v, L) > max_radius + 1:
                    continue
                pm = (1 << u) | (1 << v)
                gain = 0.0
                for emask, wgt in active:
                    if (emask & pm) == pm:
                        gain += wgt
                if gain > best_gain:
                    best_gain = gain
                    best_pair = (u, v) if u < v else (v, u)

        if best_pair is None:
            break
        pairs.add(best_pair)
        free_local = [c for c in free_local if c not in best_pair]

    return w_move, sorted(pairs)
# EVOLVE-BLOCK-END
