"""Initial seed Z3 finite-window inductive invariant Phi(W) for H_4^* (4 x inf).

Each 4 x 7 window `win` contains:
- `win["cells"]`: list of 28 cell IDs in the 4 x 7 window
- `win["edges"]`: list of StripEdge objects completely contained in the 4 x 7 window
  (7 H4 edges, 4 D4+ edges, 4 D4- edges, 4 V7 edges = 19 edges total).

Available Z3 symbolic arrays on `sv` (Z3StripVars):
- `sv.B[c]`, `sv.W[c]`: Bool, cell c has Black / White stone
- `sv.P[pid]`: Bool, candidate pair pid = (u, v) is committed in ledger P
- `sv.cell_paired[c]`: Bool, cell c belongs to some committed pair in P
- `sv.edge_live[e.idx]`: Bool, edge e has NO White stone AND NO committed pair fully inside e
- `sv.edge_rem[e.idx]`: Int, number of non-Black cells in e (when live, equals empty count)
- `sv.edge_poisoned[e.idx]`: Bool, edge is live AND some empty cell of e is paired with an outside cell

Objective:
Design a finite window invariant `Phi(W)` that:
1. Holds on the empty board (Base Case) and forbids any all-Black edge (Safety).
2. Is STRONG enough to exclude doomed edge configurations (so Maker cannot force a local breakdown).
3. Is FLEXIBLE enough that for EVERY legal edge state S |= Phi and EVERY uncommitted Black move b
   on the center row, there EXISTS a local White reply + bounded ledger update (radius=3, rewire<=1)
   keeping ALL overlapping 4 x 7 windows inside Phi!
"""

from __future__ import annotations

import z3
from inv_env import H4StripGeometry, Z3StripVars


# EVOLVE-BLOCK-START
def add_window_invariant(
    solver: z3.Solver,
    geom: H4StripGeometry,
    sv: Z3StripVars,
    win: dict,
) -> None:
    """Seed invariant inspired by Round 2/3 structural findings:
    1. Zero live uncovered rem <= 1 edges (no immediate Maker win).
    2. Zero live uncovered rem == 2 edges that are poisoned (single-endpoint paired).
    3. At most 1 live uncovered rem == 2 edge per 4 x 7 window (forbids intersecting rem=2 forks).
    4. Bounded integer residual ES potential inside the 4 x 7 window.
    """
    edges = win["edges"]

    rem2_flags = []
    es_terms = []

    for e in edges:
        live = sv.edge_live[e.idx]
        rem = sv.edge_rem[e.idx]

        # 1. No live uncovered edge may reach rem <= 1
        solver.add(z3.Implies(live, rem >= 2))

        # 2. No live rem == 2 edge may be single-endpoint poisoned
        is_rem2 = z3.And(live, rem == 2)
        solver.add(z3.Implies(is_rem2, z3.Not(sv.edge_poisoned[e.idx])))
        rem2_flags.append(is_rem2)

        # 4. Scaled integer ES weight (scale = 128 -> rem=2: 32, rem=3: 16, rem=4: 8, rem=5: 4, rem=6: 2, rem=7: 1)
        w_expr = z3.If(
            z3.Not(live),
            0,
            z3.If(
                rem == 2,
                32,
                z3.If(
                    rem == 3,
                    16,
                    z3.If(
                        rem == 4,
                        8,
                        z3.If(rem == 5, 4, z3.If(rem == 6, 2, 1)),
                    ),
                ),
            ),
        )
        es_terms.append(w_expr)

    # 3. At most 1 uncovered rem == 2 edge in any 4 x 7 window
    solver.add(z3.AtMost(*rem2_flags, 1))

    # Empty 4x7 window has 15 four-edges (15*8=120) + 4 seven-edges (4*1=4) = 124.
    # Cap window residual ES at 160 (= 1.250 in exact ES units).
    solver.add(z3.Sum(es_terms) <= 160)
# EVOLVE-BLOCK-END
