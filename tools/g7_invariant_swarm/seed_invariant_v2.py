"""Round-2 Flywheel Seed Invariant using Worst-Case Effective Remaining (`sv.edge_eff_rem`).

Key mathematical upgrade (from strict Z3 audit of Round 1):
- `sv.edge_eff_rem[e.idx] = sv.edge_rem[e.idx] - sv.edge_single_cnt[e.idx]` treats every
  single-endpoint paired cell in edge `e` as a worst-case Black stone.
- Because retiring a pair `{u, v}` (Black plays u, White replies v) turns `u` into Black
  (already counted!) and `v` into White (kills edges through `v`!), any monotone constraint
  built purely from `(edge_live, edge_eff_rem)` AUTOMATICALLY preserves Phi under ledger
  retirement (passing the exact universal Z3 `PROVED_UNSAT` gate)!
- Warning: avoid naive stone-count rules like `|B| <= |W| + |P| + c` that can break when a
  pair `{u, v}` straddles a window boundary (`u` inside, `v` outside)! Instead, if you count
  stones, weight paired cells conservatively or rely on `edge_eff_rem`.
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
    """Monotone worst-case `edge_eff_rem` invariant (ledger-retirement safe by construction)."""
    edges = win["edges"]

    eff2_flags = []
    eff3_flags = []
    es_terms = []

    for e in edges:
        live = sv.edge_live[e.idx]
        erem = sv.edge_eff_rem[e.idx]

        # 1. Worst-case effective remaining must stay >= 2 on every live uncovered edge
        solver.add(z3.Implies(live, erem >= 2))

        is_e2 = z3.And(live, erem == 2)
        is_e3 = z3.And(live, erem <= 3)
        eff2_flags.append(is_e2)
        eff3_flags.append(is_e3)

        # 2. Monotone worst-case ES potential (empty 4x7 window = 124)
        w_expr = z3.If(
            z3.Not(live),
            0,
            z3.If(
                erem <= 2,
                32,
                z3.If(
                    erem == 3,
                    16,
                    z3.If(
                        erem == 4,
                        8,
                        z3.If(erem == 5, 4, z3.If(erem == 6, 2, 1)),
                    ),
                ),
            ),
        )
        es_terms.append(w_expr)

    # 3. At most 1 live edge with effective_rem == 2 per 4x7 window
    solver.add(z3.AtMost(*eff2_flags, 1))

    # 4. At most 4 live edges with effective_rem <= 3 per 4x7 window
    solver.add(z3.AtMost(*eff3_flags, 4))

    # 5. Monotone worst-case ES cap per 4x7 window
    solver.add(z3.Sum(es_terms) <= 152)
# EVOLVE-BLOCK-END
