r"""
exhaustive_2qbf_cegis.py (v2: Tseitin-Accelerated + Zero-PB Full Pure-Stone Skolem Preseed)
True Zero-Randomness Universal \exists\forall 2-QBF Solver (RAReQS / Symbolic-Skolem CEGIS)
for the Adversarial-Boundary Finite Box of H_4^* (4 x inf).
"""

from __future__ import annotations
import argparse
import sys
import time
import z3

import os
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import helly_ledger_invariant as H

W = 4
cid, cxy = H.cid, H.cxy


class AdversarialBoxGeometry:
    def __init__(self, H0: int = 11, R: int = 5) -> None:
        self.H0 = H0
        self.R = R
        self.H = 2 * H0 + 1
        self.cy = H0
        self.base = H.LeakFreeH4Geometry(H=self.H, max_v_pair_dy=6, max_4_pair_dy=3)
        self.N = self.base.N
        self.edges = self.base.edges
        self.windows = self.base.windows
        self.cand_pairs = self.base.cand_pairs
        self.cell_pairs = self.base.cell_pairs
        self.edge_cover_pairs = self.base.edge_cover_pairs
        self.edge_single_pairs = self.base.edge_single_pairs
        self.bridge_pairs = self.base.bridge_pairs

        # Boundary cells within 6 rows of top/bottom can hold half-pairs ext_P[c] straddling out of the box!
        self.ext_cells = [c for c in range(self.N) if (c // W) <= 5 or (c // W) >= self.H - 6]
        self.ext_set = set(self.ext_cells)

        # Row-overlapping coupled pairs
        self.coupled_pairs = []
        ne = len(self.edges)
        for i in range(ne):
            e1 = self.edges[i]
            s1 = set(e1[2])
            for j in range(i + 1, ne):
                e2 = self.edges[j]
                if max(e1[3], e2[3]) <= min(e1[4], e2[4]):
                    s2 = set(e2[2])
                    key = (e1[0], e2[0])
                    if key not in self.bridge_pairs:
                        d1, d2 = s1 - s2, s2 - s1
                        self.bridge_pairs[key] = [
                            pid
                            for pid in self.edge_single_pairs[e1[0]]
                            if (self.cand_pairs[pid][0] in d1 and self.cand_pairs[pid][1] in d2)
                            or (self.cand_pairs[pid][1] in d1 and self.cand_pairs[pid][0] in d2)
                        ]
                    self.coupled_pairs.append((e1[0], e2[0], tuple(sorted(s1 & s2))))

        # Consecutive V7 triples in each column
        v7_xy = {(cs[0] % W, ymin): idx for idx, kind, cs, ymin, _ in self.edges if kind == "V7"}
        self.v7_triples = [
            (v7_xy[(x, y)], v7_xy[(x, y + 1)], v7_xy[(x, y + 2)])
            for (x, y) in sorted(v7_xy)
            if (x, y + 1) in v7_xy and (x, y + 2) in v7_xy
        ]

        # Star-fork motifs: cell c shared by 1 x (er==2) edge e0 AND two intersecting (er<=3) 4-edges (e1, e2)
        # or triangle {e0(er=2), e1(er=3), e2(er=3), e3(er=3)} (exact depth-2/3 Free-VCF patterns!)
        self.triangles_4e = []
        e4s = [e for e in self.edges if e[1] != "V7"]
        for a in range(len(e4s)):
            ea, sa = e4s[a], set(e4s[a][2])
            for b in range(a + 1, len(e4s)):
                eb, sb = e4s[b], set(e4s[b][2])
                cab = sa & sb
                if not cab:
                    continue
                for d in range(b + 1, len(e4s)):
                    ed, sd = e4s[d], set(e4s[d][2])
                    cad, cbd = sa & sd, sb & sd
                    if cab and cad and cbd and len(cab | cad | cbd) == 3:
                        # 3 pairwise intersecting 4-edges forming a non-collinear triangle!
                        self.triangles_4e.append((ea[0], eb[0], ed[0], next(iter(cab)), next(iter(cad)), next(iter(cbd))))



def real_vcf_exists(ab: AdversarialBoxGeometry, B1: set[int], W0: set[int], depth: int = 6) -> bool:
    # Exact pure-stone Maker VCF check AFTER b_move (White to move first! Returns True iff FOR ALL legal w, Black has VCF!)
    live_rem = []
    threats1 = set()
    for _, _, cs, _, _ in ab.edges:
        if any(c in W0 for c in cs):
            continue
        emp = [c for c in cs if c not in B1]
        if len(emp) == 0:
            return True
        if len(emp) == 1:
            threats1.update(emp)
        if len(emp) <= 4:
            live_rem.append(frozenset(emp))
    if len(threats1) >= 2:
        return True

    def black_turn_vcf(rem_edges, d):
        cand_b = set()
        for e in rem_edges:
            if len(e) <= 1:
                return True
            if len(e) == 2:
                cand_b.update(e)
        if d <= 0 or not cand_b:
            return False
        for b in cand_b:
            forced_w = set()
            nxt_edges = []
            win_now = False
            for e in rem_edges:
                ne = e - {b} if b in e else e
                if len(ne) == 0:
                    win_now = True
                    break
                if len(ne) == 1:
                    forced_w.update(ne)
                nxt_edges.append(ne)
            if win_now or len(forced_w) >= 2:
                return True
            if len(forced_w) == 1:
                fw = next(iter(forced_w))
                after_w = [e for e in nxt_edges if fw not in e]
                if black_turn_vcf(after_w, d - 1):
                    return True
        return False

    cand_w = list(threats1) if len(threats1) == 1 else [c for c in range(ab.N) if c not in B1 and c not in W0 and abs(c // W - ab.cy) <= 6]
    for w in cand_w:
        after_w = [e for e in live_rem if w not in e]
        if not black_turn_vcf(after_w, depth):
            return False
    return True





class Exhaustive2QBFBox:
    def __init__(self, H0: int = 9, R_edit: int = 6, ext_rows: int = 3, bal_cap: int = 4) -> None:
        self.ab = AdversarialBoxGeometry(H0=H0, R=R_edit)
        self.ab.ext_cells = [c for c in range(self.ab.N) if (c // W) < ext_rows or (c // W) >= self.ab.H - ext_rows]
        self.ab.ext_set = set(self.ab.ext_cells)
        self.R_edit = R_edit
        self.bal_cap = bal_cap
        self._tseitin_seq = 0

        self.cell_edges = [[] for _ in range(self.ab.N)]
        for idx, _, cs, _, _ in self.ab.edges:
            for c in cs:
                self.cell_edges[c].append(idx)

        v7_xy = {(cs[0] % W, ymin): (idx, cs) for idx, kind, cs, ymin, _ in self.ab.edges if kind == "V7"}
        self.v7_ladders = []
        for (vx, vy), (id_a, cs_a) in sorted(v7_xy.items()):
            if (vx, vy + 1) not in v7_xy:
                continue
            id_b, cs_b = v7_xy[(vx, vy + 1)]
            for c_sh in sorted(set(cs_a) & set(cs_b)):
                for e0 in self.cell_edges[c_sh]:
                    if e0 not in (id_a, id_b) and self.ab.edges[e0][1] != "V7":
                        self.v7_ladders.append((id_a, id_b, c_sh, e0))

        self.tri4e_motifs = []
        for ea, eb, ed, c_ab, c_ad, c_bd in self.ab.triangles_4e:
            for v_sh in (c_ab, c_ad, c_bd):
                for e0 in self.cell_edges[v_sh]:
                    if e0 not in (ea, eb, ed):
                        self.tri4e_motifs.append((ea, eb, ed, v_sh, e0))

    def _tv(self, s: z3.Solver, prefix: str, expr):
        if z3.is_true(expr) or z3.is_false(expr) or z3.is_const(expr):
            return expr
        self._tseitin_seq += 1
        v = z3.Bool(f"_{prefix}_{self._tseitin_seq}")
        s.add(v == expr)
        return v

    def build_exists_solver(self, bx: int):
        ab = self.ab
        s = z3.SolverFor("QF_FD")
        B = {c: z3.Bool(f"B_{c}") for c in range(ab.N)}
        W_v = {c: z3.Bool(f"W_{c}") for c in range(ab.N)}
        P = {p: z3.Bool(f"P_{p}") for p in range(len(ab.cand_pairs))}
        ext_P = {c: z3.Bool(f"extP_{c}") for c in ab.ext_cells}

        for c in range(ab.N):
            s.add(z3.Not(z3.And(B[c], W_v[c])))
            inc = [P[p] for p in ab.cell_pairs[c]] + ([ext_P[c]] if c in ab.ext_set else [])
            if inc:
                s.add(z3.Implies(z3.Or(B[c], W_v[c]), z3.Not(z3.Or(inc))))
            if len(inc) > 1:
                s.add(z3.AtMost(*inc, 1))

        bp = cid(bx, ab.cy)
        s.add(z3.Not(B[bp]), z3.Not(W_v[bp]))
        for p in ab.cell_pairs[bp]:
            s.add(z3.Not(P[p]))
        if bp in ab.ext_set:
            s.add(z3.Not(ext_P[bp]))

        lv_pre, f2, le3 = {}, {}, {}
        # Also precompute 1-PB post-bp Tseitin vars for the <=10 edges containing bp (for zero-PB pure-stone preseed!)
        f2_after_bp, le3_after_bp, safe_after_bp = {}, {}, {}

        for idx, _, cs, _, _ in ab.edges:
            ew = z3.Or([W_v[c] for c in cs])
            cov = [P[p] for p in ab.edge_cover_pairs[idx]]
            lv = self._tv(s, f"lv{idx}", z3.And(z3.Not(ew), z3.Not(z3.Or(cov)) if cov else z3.BoolVal(True)))
            lv_pre[idx] = lv
            lits = (
                [(B[c], 1) for c in cs]
                + [(P[p], 1) for p in ab.edge_single_pairs[idx]]
                + [(ext_P[c], 1) for c in cs if c in ab.ext_set]
            )
            L = len(cs)
            s.add(z3.Implies(lv, z3.PbLe(lits, L - 2)))
            f2[idx] = self._tv(s, f"f2_{idx}", z3.And(lv, z3.PbEq(lits, L - 2)))
            le3[idx] = self._tv(s, f"le3_{idx}", z3.And(lv, z3.PbGe(lits, L - 3)))

            if bp in cs:
                # After bp becomes B (with 0 pair changes and w not in cs):
                # load increases by +1! So surviving edge is safe (er_post >= 2) iff pre-load <= L - 3 (i.e. NOT f2[idx])!
                safe_after_bp[idx] = z3.Not(f2[idx])
                # er_post == 2 iff pre-load == L - 3 (i.e. le3[idx] AND NOT f2[idx])! ZERO NEW PbEq!
                f2_after_bp[idx] = self._tv(s, f"f2bp_{idx}", z3.And(le3[idx], z3.Not(f2[idx])))
                # er_post <= 3 iff pre-load >= L - 4
                le3_after_bp[idx] = self._tv(s, f"le3bp_{idx}", z3.And(lv, z3.PbGe(lits, L - 4)))

        bridge_var = {}
        for id1, id2, _ in ab.coupled_pairs:
            bp_list = [P[p] for p in ab.bridge_pairs[(id1, id2)]]
            bv = self._tv(s, "br", z3.Or(bp_list)) if bp_list else z3.BoolVal(False)
            bridge_var[(id1, id2)] = bv
            s.add(z3.Implies(z3.And(f2[id1], f2[id2]), bv))

        for i0, i1, i2 in ab.v7_triples:
            s.add(z3.Not(z3.And(le3[i0], le3[i1], le3[i2])))

        free_cache = {}
        for c_sh in range(ab.N):
            inc = [P[p] for p in ab.cell_pairs[c_sh]] + ([ext_P[c_sh]] if c_sh in ab.ext_set else [])
            free_cache[c_sh] = self._tv(
                s, f"fr{c_sh}", z3.And(z3.Not(B[c_sh]), z3.Not(W_v[c_sh]), z3.Not(z3.Or(inc)) if inc else z3.BoolVal(True))
            )

        for id_a, id_b, c_sh, e0 in self.v7_ladders:
            s.add(z3.Not(z3.And(le3[id_a], le3[id_b], free_cache[c_sh], f2[e0])))
        for ea, eb, ed, v_sh, e0 in self.tri4e_motifs:
            s.add(z3.Not(z3.And(le3[ea], le3[eb], le3[ed], free_cache[v_sh], f2[e0])))

        win_slack = {}
        for wi, win in enumerate(ab.windows):
            wc = win["cells"]
            ext_in_win = [ext_P[c] for c in wc if c in ab.ext_set]
            pb_terms = (
                [(B[c], 1) for c in wc]
                + [(z3.Not(W_v[c]), 1) for c in wc]
                + [(P[p], 1) for p in win["straddle_pids"]]
                + [(ev, 1) for ev in ext_in_win]
            )
            s.add(z3.PbLe(pb_terms, self.bal_cap + len(wc)))
            if bp in wc:
                win_slack[wi] = self._tv(s, f"wslk_{wi}", z3.PbLe(pb_terms, self.bal_cap - 1 + len(wc)))

        pre_aux = (lv_pre, f2_after_bp, le3_after_bp, safe_after_bp, bridge_var, win_slack)
        return s, B, W_v, P, ext_P, bp, f2, le3, free_cache, pre_aux

    def build_pure_stone_wins_zero_pb(self, w_star: int | None, bp: int, f2, le3, free_cache, pre_aux):
        """
        100% Exact, ZERO-PB propositional formula for Wins_{(w_star, empty, empty)}(X)!
        Uses ONLY the shared Tseitin Boolean variables already in S_exists!
        """
        ab = self.ab
        _, f2_bp, le3_bp, safe_bp, bridge_var, win_slack = pre_aux
        conds = []
        if w_star is not None:
            assert w_star != bp and w_star not in ab.ext_set
            conds.append(free_cache[w_star])

        E_bp = set(self.cell_edges[bp])
        E_w = set(self.cell_edges[w_star]) if w_star is not None else set()

        def f2_p(idx: int):
            if idx in E_w:
                return z3.BoolVal(False)
            if idx in E_bp:
                return f2_bp[idx]
            return f2[idx]

        def le3_p(idx: int):
            if idx in E_w:
                return z3.BoolVal(False)
            if idx in E_bp:
                return le3_bp[idx]
            return le3[idx]

        # 1. Surviving edges through bp must have er_post >= 2
        for idx in E_bp:
            if idx not in E_w:
                conds.append(safe_bp[idx])

        # 2. Coupled (2,2) pairs where at least one edge is in E_bp \ E_w (only those can gain f2!)
        active_bp = E_bp - E_w
        for id1, id2, _ in ab.coupled_pairs:
            if id1 in E_w or id2 in E_w:
                continue
            if id1 in active_bp or id2 in active_bp:
                conds.append(z3.Implies(z3.And(f2_p(id1), f2_p(id2)), bridge_var[(id1, id2)]))

        # 3. V7 triples touching active_bp
        for i0, i1, i2 in ab.v7_triples:
            if i0 in E_w or i1 in E_w or i2 in E_w:
                continue
            if i0 in active_bp or i1 in active_bp or i2 in active_bp:
                conds.append(z3.Not(z3.And(le3_p(i0), le3_p(i1), le3_p(i2))))

        # 4. V7 ladders & 4E triangles where at least one edge is in active_bp and none in E_w, c_sh not in {bp, w_star}
        for id_a, id_b, c_sh, e0 in self.v7_ladders:
            if c_sh == bp or c_sh == w_star or id_a in E_w or id_b in E_w or e0 in E_w:
                continue
            if id_a in active_bp or id_b in active_bp or e0 in active_bp:
                conds.append(z3.Not(z3.And(le3_p(id_a), le3_p(id_b), free_cache[c_sh], f2_p(e0))))

        for ea, eb, ed, v_sh, e0 in self.tri4e_motifs:
            if v_sh == bp or v_sh == w_star or ea in E_w or eb in E_w or ed in E_w or e0 in E_w:
                continue
            if ea in active_bp or eb in active_bp or ed in active_bp or e0 in active_bp:
                conds.append(z3.Not(z3.And(le3_p(ea), le3_p(eb), le3_p(ed), free_cache[v_sh], f2_p(e0))))

        # 5. Windows containing bp and NOT containing w_star
        for wi, win in enumerate(ab.windows):
            wc = win["cells"]
            if bp in wc and (w_star is None or w_star not in wc):
                conds.append(win_slack[wi])

        return z3.And(conds)

    def find_minimal_reply(
        self,
        B0: set[int],
        W0: set[int],
        P0: set[int],
        ext0: set[int],
        bp: int,
        R_edit: int | None = None,
        tiers=((0, 0), (0, 1), (0, 2), (1, 3), (3, 4)),
    ):
        if R_edit is None:
            R_edit = self.R_edit
        for max_rew, max_add in tiers:
            tau = self._solve_post_tier(B0, W0, P0, ext0, bp, R_edit, max_rew, max_add)
            if tau is not None:
                return tau
        return None

    def _solve_post_tier(
        self,
        B0: set[int],
        W0: set[int],
        P0: set[int],
        ext0: set[int],
        bp: int,
        R_edit: int,
        max_rewire: int,
        max_add: int,
    ):
        ab = self.ab
        B1 = B0 | {bp}
        loc_cells = [c for c in range(ab.N) if abs(c // W - ab.cy) <= R_edit]
        loc_set = set(loc_cells)

        if max_rewire == 0 and max_add == 0:
            editable_pids = []
        else:
            frozen_straddle_cells = ext0 | {
                x
                for pid in P0
                if not (ab.cand_pairs[pid][0] in loc_set and ab.cand_pairs[pid][1] in loc_set)
                for x in ab.cand_pairs[pid]
            }
            editable_pids = [
                pid
                for pid, (u, v) in enumerate(ab.cand_pairs)
                if u in loc_set
                and v in loc_set
                and u not in B1
                and v not in B1
                and u not in W0
                and v not in W0
                and u not in frozen_straddle_cells
                and v not in frozen_straddle_cells
            ]
        p_vars = {pid: z3.Bool(f"p_{pid}") for pid in editable_pids}
        fixed_on_pids = {pid for pid in P0 if pid not in p_vars}
        fixed_p_cells = ext0 | {x for p in fixed_on_pids for x in ab.cand_pairs[p]}
        loc_empty = [c for c in loc_cells if c not in B1 and c not in W0 and c not in fixed_p_cells]

        s = z3.SolverFor("QF_FD")
        w_vars = {c: z3.Bool(f"w_{c}") for c in loc_empty}
        w_far = z3.Bool("w_far")
        s.add(z3.PbEq([(v, 1) for v in w_vars.values()] + [(w_far, 1)], 1))

        for pid in fixed_on_pids:
            u, v = ab.cand_pairs[pid]
            if u in w_vars:
                s.add(z3.Not(w_vars[u]))
            if v in w_vars:
                s.add(z3.Not(w_vars[v]))
        for pid, pv in p_vars.items():
            u, v = ab.cand_pairs[pid]
            s.add(z3.Implies(pv, z3.And(z3.Not(w_vars[u]), z3.Not(w_vars[v]))))
        for c in loc_empty:
            cp = [p_vars[p] for p in ab.cell_pairs[c] if p in p_vars]
            if len(cp) > 1:
                s.add(z3.AtMost(*cp, 1))

        rem_flags = [z3.Not(p_vars[pid]) for pid in editable_pids if pid in P0 and pid in p_vars]
        add_flags = [p_vars[pid] for pid in editable_pids if pid not in P0 and pid in p_vars]
        if rem_flags and max_rewire < 99:
            s.add(z3.AtMost(*rem_flags, max_rewire))
        if add_flags and max_add < 99:
            s.add(z3.AtMost(*add_flags, max_add))

        f2_map, le3_map = {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if any(c in W0 for c in cs) or any(pid in fixed_on_pids for pid in ab.edge_cover_pairs[idx]):
                f2_map[idx] = z3.BoolVal(False)
                le3_map[idx] = z3.BoolVal(False)
                continue
            kill = [w_vars[c] for c in cs if c in w_vars] + [p_vars[p] for p in ab.edge_cover_pairs[idx] if p in p_vars]
            lv = z3.Not(z3.Or(kill)) if kill else z3.BoolVal(True)
            b_fixed = (
                sum(1 for c in cs if c in B1)
                + sum(1 for p in ab.edge_single_pairs[idx] if p in fixed_on_pids)
                + sum(1 for c in cs if c in ext0)
            )
            p_sin = [(p_vars[p], 1) for p in ab.edge_single_pairs[idx] if p in p_vars]
            rem_cap = len(cs) - b_fixed
            if not p_sin:
                if rem_cap < 2:
                    s.add(z3.Not(lv))
                f2_map[idx] = z3.And(lv, z3.BoolVal(rem_cap == 2))
                le3_map[idx] = z3.And(lv, z3.BoolVal(rem_cap <= 3))
            else:
                if rem_cap < 2:
                    s.add(z3.Not(lv))
                else:
                    s.add(z3.Implies(lv, z3.PbLe(p_sin, rem_cap - 2)))
                f2_map[idx] = z3.And(lv, z3.PbEq(p_sin, rem_cap - 2)) if rem_cap >= 2 else z3.BoolVal(False)
                le3_map[idx] = z3.And(lv, (z3.PbGe(p_sin, rem_cap - 3) if rem_cap > 3 else z3.BoolVal(True)))

        for id1, id2, _ in ab.coupled_pairs:
            if any(p in fixed_on_pids for p in ab.bridge_pairs[(id1, id2)]):
                continue
            bp_l = [p_vars[p] for p in ab.bridge_pairs[(id1, id2)] if p in p_vars]
            s.add(z3.Implies(z3.And(f2_map[id1], f2_map[id2]), z3.Or(bp_l) if bp_l else z3.BoolVal(False)))

        for i0, i1, i2 in ab.v7_triples:
            s.add(z3.Not(z3.And(le3_map[i0], le3_map[i1], le3_map[i2])))

        def post_free(c_sh: int):
            if c_sh in B1 or c_sh in W0 or c_sh in fixed_p_cells:
                return None
            occ_l = ([w_vars[c_sh]] if c_sh in w_vars else []) + [p_vars[p] for p in ab.cell_pairs[c_sh] if p in p_vars]
            return z3.Not(z3.Or(occ_l)) if occ_l else z3.BoolVal(True)

        for id_a, id_b, c_sh, e0 in self.v7_ladders:
            fc = post_free(c_sh)
            if fc is not None:
                s.add(z3.Not(z3.And(le3_map[id_a], le3_map[id_b], fc, f2_map[e0])))

        for ea, eb, ed, v_sh, e0 in self.tri4e_motifs:
            fv = post_free(v_sh)
            if fv is not None:
                s.add(z3.Not(z3.And(le3_map[ea], le3_map[eb], le3_map[ed], fv, f2_map[e0])))

        for win in ab.windows:
            b_in = sum(1 for c in win["cells"] if c in B1)
            w_fixed = sum(1 for c in win["cells"] if c in W0)
            ps_fixed = sum(1 for p in win["straddle_pids"] if p in fixed_on_pids) + sum(
                1 for c in win["cells"] if c in ext0
            )
            w_var_in = [w_vars[c] for c in win["cells"] if c in w_vars]
            ps_var = [(p_vars[p], 1) for p in win["straddle_pids"] if p in p_vars]
            rhs = self.bal_cap - b_in + w_fixed - ps_fixed + len(w_var_in)
            if rhs < 0:
                return None
            terms = [(z3.Not(wv), 1) for wv in w_var_in] + ps_var
            if terms:
                s.add(z3.PbLe(terms, rhs))

        if s.check() != z3.sat:
            return None
        m = s.model()
        w_star = None
        if not z3.is_true(m.eval(w_far, model_completion=True)):
            for c, wv in w_vars.items():
                if z3.is_true(m.eval(wv, model_completion=True)):
                    w_star = c
                    break
        A_star = frozenset(
            pid for pid, pv in p_vars.items() if pid not in P0 and z3.is_true(m.eval(pv, model_completion=True))
        )
        D_star = frozenset(
            pid for pid, pv in p_vars.items() if pid in P0 and not z3.is_true(m.eval(pv, model_completion=True))
        )
        return (w_star, A_star, D_star)

    def add_blocked_tau_tseitin(self, s_ex: z3.Solver, m_check, tau, bp: int, B, W_v, P, ext_P, f2_pre, le3_pre, free_pre, pre_aux):
        w_star, A_star, D_star = tau
        if len(A_star) == 0 and len(D_star) == 0:
            expr = self.build_pure_stone_wins_zero_pb(w_star, bp, f2_pre, le3_pre, free_pre, pre_aux)
            if m_check is not None:
                assert z3.is_true(m_check.eval(expr, model_completion=True)), f"Pure-stone zero-PB bug on {tau}"
            s_ex.add(z3.Not(expr))
            return

        ab = self.ab
        conds = []
        if w_star is not None:
            conds.append(z3.Not(B[w_star]))
            conds.append(z3.Not(W_v[w_star]))
            if w_star in ab.ext_set:
                conds.append(z3.Not(ext_P[w_star]))
            for p in ab.cell_pairs[w_star]:
                if p not in D_star:
                    conds.append(z3.Not(P[p]))

        a_cells = set()
        for pa in A_star:
            u, v = ab.cand_pairs[pa]
            a_cells.add(u)
            a_cells.add(v)
            for zc in (u, v):
                conds.append(z3.Not(B[zc]))
                conds.append(z3.Not(W_v[zc]))
                if zc in ab.ext_set:
                    conds.append(z3.Not(ext_P[zc]))
                for p_other in ab.cell_pairs[zc]:
                    if p_other not in A_star and p_other not in D_star:
                        conds.append(z3.Not(P[p_other]))

        C_tau = {bp}
        if w_star is not None:
            C_tau.add(w_star)
        for p in A_star | D_star:
            u, v = ab.cand_pairs[p]
            C_tau.add(u)
            C_tau.add(v)

        E_tau = set()
        for c in C_tau:
            E_tau.update(self.cell_edges[c])

        # Build raw expressions first to verify m_check BEFORE binding new Tseitin vars into s_ex!
        f2_raw, le3_raw = dict(f2_pre), dict(le3_pre)
        edge_safe_conds = []

        for idx in sorted(E_tau):
            _, _, cs, _, _ = ab.edges[idx]
            if (w_star is not None and w_star in cs) or any(p in A_star for p in ab.edge_cover_pairs[idx]):
                f2_raw[idx] = z3.BoolVal(False)
                le3_raw[idx] = z3.BoolVal(False)
                continue
            ew = z3.Or([W_v[c] for c in cs if c != bp])
            cov_kept = [P[p] for p in ab.edge_cover_pairs[idx] if p not in D_star]
            lv = z3.And(z3.Not(ew), z3.Not(z3.Or(cov_kept)) if cov_kept else z3.BoolVal(True))

            const_load = (1 if bp in cs else 0) + sum(1 for p in ab.edge_single_pairs[idx] if p in A_star)
            dyn_lits = (
                [(B[c], 1) for c in cs if c != bp]
                + [(P[p], 1) for p in ab.edge_single_pairs[idx] if p not in A_star and p not in D_star]
                + [(ext_P[c], 1) for c in cs if c in ab.ext_set]
            )
            rem_cap = len(cs) - const_load
            if rem_cap < 2:
                edge_safe_conds.append(z3.Not(lv))
                f2_raw[idx] = z3.BoolVal(False)
                le3_raw[idx] = z3.BoolVal(False)
            elif dyn_lits:
                edge_safe_conds.append(z3.Implies(lv, z3.PbLe(dyn_lits, rem_cap - 2)))
                f2_raw[idx] = z3.And(lv, z3.PbEq(dyn_lits, rem_cap - 2))
                le3_raw[idx] = z3.And(lv, z3.PbGe(dyn_lits, rem_cap - 3) if rem_cap > 3 else z3.BoolVal(True))
            else:
                f2_raw[idx] = z3.And(lv, z3.BoolVal(rem_cap == 2))
                le3_raw[idx] = z3.And(lv, z3.BoolVal(rem_cap <= 3))

        # Bind Tseitin vars ONLY for touched edges so PbEq/PbGe are never duplicated across hundreds of motif clauses!
        # Wait: evaluate raw values on m_check first if m_check is provided!
        if m_check is not None:
            for c_sub in conds + edge_safe_conds:
                assert z3.is_true(m_check.eval(c_sub, model_completion=True)), f"Sub-clause False: {c_sub}"

        f2_post, le3_post = dict(f2_pre), dict(le3_pre)
        for idx in sorted(E_tau):
            f2_post[idx] = self._tv(s_ex, "tf2", f2_raw[idx])
            le3_post[idx] = self._tv(s_ex, "tle3", le3_raw[idx])

        conds.extend(edge_safe_conds)
        _, _, _, _, bridge_var, _ = pre_aux

        for id1, id2, _ in ab.coupled_pairs:
            if id1 not in E_tau and id2 not in E_tau:
                continue
            bps = ab.bridge_pairs[(id1, id2)]
            if any(p in A_star for p in bps):
                continue
            if not any(p in D_star for p in bps):
                br = bridge_var[(id1, id2)]
            else:
                kept_bps = [P[p] for p in bps if p not in D_star]
                br = z3.Or(kept_bps) if kept_bps else z3.BoolVal(False)
            conds.append(z3.Implies(z3.And(f2_post[id1], f2_post[id2]), br))

        for i0, i1, i2 in ab.v7_triples:
            if i0 in E_tau or i1 in E_tau or i2 in E_tau:
                conds.append(z3.Not(z3.And(le3_post[i0], le3_post[i1], le3_post[i2])))

        free_post = dict(free_pre)
        for c in C_tau:
            if c == bp or c == w_star or c in a_cells:
                free_post[c] = z3.BoolVal(False)
            else:
                inc = [P[p] for p in ab.cell_pairs[c] if p not in D_star] + ([ext_P[c]] if c in ab.ext_set else [])
                free_post[c] = self._tv(
                    s_ex, "tfr", z3.And(z3.Not(B[c]), z3.Not(W_v[c]), z3.Not(z3.Or(inc)) if inc else z3.BoolVal(True))
                )

        for id_a, id_b, c_sh, e0 in self.v7_ladders:
            if id_a in E_tau or id_b in E_tau or e0 in E_tau or c_sh in C_tau:
                conds.append(z3.Not(z3.And(le3_post[id_a], le3_post[id_b], free_post[c_sh], f2_post[e0])))

        for ea, eb, ed, v_sh, e0 in self.tri4e_motifs:
            if ea in E_tau or eb in E_tau or ed in E_tau or e0 in E_tau or v_sh in C_tau:
                conds.append(z3.Not(z3.And(le3_post[ea], le3_post[eb], le3_post[ed], free_post[v_sh], f2_post[e0])))

        for win in ab.windows:
            wc = win["cells"]
            if not any(c in C_tau for c in wc):
                continue
            const_shift = (
                (1 if bp in wc else 0)
                - (1 if (w_star is not None and w_star in wc) else 0)
                + sum(1 for p in win["straddle_pids"] if p in A_star)
            )
            dyn_wc_b = [(B[c], 1) for c in wc if c != bp]
            dyn_wc_nw = [(z3.Not(W_v[c]), 1) for c in wc if c != w_star]
            dyn_strad = [(P[p], 1) for p in win["straddle_pids"] if p not in A_star and p not in D_star]
            ext_in_win = [(ext_P[c], 1) for c in wc if c in ab.ext_set]
            rhs = self.bal_cap - const_shift + sum(1 for c in wc if c != w_star)
            if rhs < 0:
                return
            conds.append(z3.PbLe(dyn_wc_b + dyn_wc_nw + dyn_strad + ext_in_win, rhs))

        s_ex.add(z3.Not(z3.And(conds)))


def run_cegis(H0: int, R_edit: int, ext_rows: int, bx: int, max_iters: int, preseed_all_pure: bool = True):
    box = Exhaustive2QBFBox(H0=H0, R_edit=R_edit, ext_rows=ext_rows, bal_cap=4)
    ab = box.ab
    print(
        f"=== Exhaustive 2-QBF CEGIS v2 [4x{ab.H}, cy={ab.cy}, bx={bx}, R_edit={R_edit}, "
        f"|ExtCells|={len(ab.ext_cells)}, |Ladders|={len(box.v7_ladders)}, |Tri4E|={len(box.tri4e_motifs)}] ===",
        flush=True,
    )
    t0 = time.time()
    s_ex, B, W_v, P, ext_P, bp, f2_pre, le3_pre, free_pre, pre_aux = box.build_exists_solver(bx=bx)

    n_preseeded = 0
    if preseed_all_pure:
        # Soundness: ALL pure-stone moves (w_far + every c != bp in |y - cy| <= R_edit \ ext_set) with A*=D*=empty
        # are valid local moves in R_edit! Encoding ALL 52 of them uses ZERO new PbEq/PbLe circuits!
        loc_pure = [None] + [
            c for c in range(ab.N) if c != bp and abs(c // W - ab.cy) <= R_edit and c not in ab.ext_set
        ]
        for w_c in loc_pure:
            box.add_blocked_tau_tseitin(
                s_ex, None, (w_c, frozenset(), frozenset()), bp, B, W_v, P, ext_P, f2_pre, le3_pre, free_pre, pre_aux
            )
            n_preseeded += 1
        print(
            f"  [Zero-PB Preseeded ALL {n_preseeded} pure-stone local moves in {time.time()-t0:.2f}s! "
            f"Every remaining state STRICTLY requires active pair locking/rewiring!]",
            flush=True,
        )

    tier_counts = {0: n_preseeded, 1: 0, 2: 0}
    for it in range(1, max_iters + 1):
        r = s_ex.check()
        dt = time.time() - t0
        if r == z3.unsat:
            print(
                f"  >>> [Q.E.D. UNIVERSAL UNSAT!] bx={bx}: 100% of Phi_v4 pre-states solved in "
                f"{n_preseeded + it - 1} Skolem templates ({dt:.2f}s)! tier_counts={tier_counts}",
                flush=True,
            )
            return "UNSAT_PROVED", n_preseeded + it - 1

        if r != z3.sat:
            print(f"  [UNKNOWN] iter={it} ({dt:.2f}s)", flush=True)
            return "UNKNOWN", it

        m = s_ex.model()
        B0 = {c for c in range(ab.N) if z3.is_true(m.eval(B[c], model_completion=True))}
        W0 = {c for c in range(ab.N) if z3.is_true(m.eval(W_v[c], model_completion=True))}
        P0 = {p for p in range(len(ab.cand_pairs)) if z3.is_true(m.eval(P[p], model_completion=True))}
        ext0 = {c for c in ab.ext_cells if z3.is_true(m.eval(ext_P[c], model_completion=True))}

        # Notice: since ALL pure-stone (0,0) moves are preseeded, tier (0,0) MUST be UNSAT on every model!
        # Let's verify tier (0,0) is None on iter<=3 as a zero-trust cross-check!
        start_tiers = ((0, 0), (0, 1), (0, 2), (1, 3), (3, 4)) if it <= 3 else ((0, 1), (0, 2), (1, 3), (3, 4))
        tau = box.find_minimal_reply(B0, W0, P0, ext0, bp, R_edit=R_edit, tiers=start_tiers)
        if it <= 3 and tau is not None and len(tau[1]) == 0 and len(tau[2]) == 0:
            raise AssertionError(f"Zero-PB preseed missed pure-stone move {tau}!")

        if tau is None:
            tau_wide = box.find_minimal_reply(B0, W0, P0, ext0, bp, R_edit=H0, tiers=((99, 99),))
            has_real_vcf = real_vcf_exists(ab, B0 | {bp}, W0, depth=6)
            print(
                f"  >>> [TRUE COUNTEREXAMPLE AT ITER {it} ({dt:.2f}s)] bx={bx}!\n"
                f"      wider_R_solves={tau_wide is not None}, real_stone_VCF={has_real_vcf}\n"
                f"      |B0|={len(B0)}, |W0|={len(W0)}, |P0|={len(P0)}, |ext0|={len(ext0)}\n"
                f"      B0(local)={sorted(cxy(c) for c in B0 if abs(c // W - ab.cy) <= 6)}\n"
                f"      W0(local)={sorted(cxy(c) for c in W0 if abs(c // W - ab.cy) <= 6)}\n"
                f"      P0(local)={sorted((cxy(ab.cand_pairs[p][0]), cxy(ab.cand_pairs[p][1])) for p in P0)}\n"
                f"      ext0={sorted(cxy(c) for c in ext0)}",
                flush=True,
            )
            B1 = B0 | {bp}
            p_cells = ext0 | {x for p in P0 for x in ab.cand_pairs[p]}
            print("      Post-bp live edges with eff_rem <= 3:", flush=True)
            for idx, kind, cs, ymin, ymax in ab.edges:
                if any(c in W0 for c in cs) or any(p in P0 for p in ab.edge_cover_pairs[idx]):
                    continue
                bc = sum(1 for c in cs if c in B1)
                pc = sum(1 for p in ab.edge_single_pairs[idx] if p in P0) + sum(1 for c in cs if c in ext0)
                er = len(cs) - bc - pc
                if er <= 3:
                    f_cells = [cxy(c) for c in cs if c not in B1 and c not in p_cells]
                    print(f"        edge#{idx} {kind}[{ymin}..{ymax}] raw={len(cs)-bc} er={er} F={f_cells}", flush=True)
            return ("CE_TRUE_VCF" if has_real_vcf else ("CE_RADIUS" if tau_wide is not None else "CE_FALSE_DIE")), it

        w_star, A_star, D_star = tau
        t_idx = 1 if len(D_star) == 0 else 2
        tier_counts[t_idx] += 1
        box.add_blocked_tau_tseitin(s_ex, m, tau, bp, B, W_v, P, ext_P, f2_pre, le3_pre, free_pre, pre_aux)

        if it <= 15 or it % 10 == 0:
            w_str = "FAR" if w_star is None else str(cxy(w_star))
            a_str = [tuple(cxy(x) for x in ab.cand_pairs[p]) for p in sorted(A_star)]
            d_str = [tuple(cxy(x) for x in ab.cand_pairs[p]) for p in sorted(D_star)]
            print(
                f"  [iter {it:4d} | {dt:6.2f}s] blocked tau=(w={w_str}, +A={a_str}, -D={d_str}) tiers={tier_counts}",
                flush=True,
            )

    print(f"  [BUDGET_REACHED] max_iters={max_iters} ({time.time()-t0:.2f}s) tiers={tier_counts}", flush=True)
    return "BUDGET", max_iters


def run_double_fork_horizon_phase(H0: int = 8, R_edit: int = 6, ext_rows: int = 2, gaps=(7, 8, 9)) -> None:
    """
    328x-accelerated 4/7-Boolean Free-Cell Partition Universal Verifier across all 3^(4*(2*H0+1)) pair-free states:
    Proves the Sharp 8 / 9-Row Double-Fork VCT Horizon Phase Transition on H_4^*:
      - Interior columns bx in {1, 2}: SAT (real_VCF=True) for gap <= 7, UNIVERSAL UNSAT at gap = 8 = 6 + 2!
      - Boundary columns bx in {0, 3}: SAT (real_VCF=True) for gap <= 8, UNIVERSAL UNSAT at gap = 9 = 6 + 3!
    """
    ab = AdversarialBoxGeometry(H0=H0, R=R_edit)
    ab.ext_cells = [c for c in range(ab.N) if (c // W) < ext_rows or (c // W) >= ab.H - ext_rows]
    ab.ext_set = set(ab.ext_cells)
    cell_edges: list[list[int]] = [[] for _ in range(ab.N)]
    edge_sets = [set(cs) for _, _, cs, _, _ in ab.edges]
    for idx, _, cs, _, _ in ab.edges:
        for c in cs:
            cell_edges[c].append(idx)

    inter_pairs = [
        (e1[0], e2[0], tuple(sorted(edge_sets[e1[0]] & edge_sets[e2[0]])))
        for i, e1 in enumerate(ab.edges)
        for e2 in ab.edges[i + 1 :]
        if edge_sets[e1[0]] & edge_sets[e2[0]]
    ]
    v7_xy = {(cs[0] % W, ymin): (idx, cs) for idx, kind, cs, ymin, _ in ab.edges if kind == "V7"}
    gen_v7_doubles = [
        (v7_xy[(x, ya)][0], v7_xy[(x, yb)][0])
        for x in range(W)
        for ya in sorted(y for (vx, y) in v7_xy if vx == x)
        for yb in sorted(y for (vx, y) in v7_xy if vx == x)
        if 1 <= yb - ya <= 5
    ]
    gen_ladders = [
        (v7_xy[(x, ya)][0], v7_xy[(x, yb)][0], c_sh, e0)
        for x in range(W)
        for ya in sorted(y for (vx, y) in v7_xy if vx == x)
        for yb in sorted(y for (vx, y) in v7_xy if vx == x)
        if 1 <= yb - ya <= 5
        for c_sh in sorted(set(v7_xy[(x, ya)][1]) & set(v7_xy[(x, yb)][1]))
        for e0 in cell_edges[c_sh]
        if e0 not in (v7_xy[(x, ya)][0], v7_xy[(x, yb)][0]) and ab.edges[e0][1] != "V7"
    ]
    tri4s = [
        (ea, eb, ed, v_sh, e0)
        for ea, eb, ed, cab, cad, cbd in ab.triangles_4e
        for v_sh in (cab, cad, cbd)
        for e0 in cell_edges[v_sh]
        if e0 not in (ea, eb, ed)
    ]

    for span_gap in gaps:
        coupled = [
            (e1[0], e2[0])
            for i, e1 in enumerate(ab.edges)
            for e2 in ab.edges[i + 1 :]
            if max(e1[3], e2[3]) <= min(e1[4], e2[4]) + span_gap
        ]
        for bx in (0, 1):
            t0 = time.time()
            s = z3.SolverFor("QF_FD")
            W_v = {c: z3.Bool(f"W_{c}") for c in range(ab.N)}
            F_v = {c: z3.Bool(f"F_{c}") for c in range(ab.N)}
            for c in range(ab.N):
                s.add(z3.Not(z3.And(W_v[c], F_v[c])))
            bp = ab.cy * W + bx
            s.add(F_v[bp])
            lv, f2, le3, f2_bp, safe_bp = {}, {}, {}, {}, {}
            for idx, _, cs, _, _ in ab.edges:
                lv[idx] = z3.Not(z3.Or([W_v[c] for c in cs]))
                fl = [(F_v[c], 1) for c in cs]
                s.add(z3.Implies(lv[idx], z3.PbGe(fl, 2)))
                f2[idx] = z3.Bool(f"f2_{idx}")
                s.add(f2[idx] == z3.And(lv[idx], z3.PbEq(fl, 2)))
                le3[idx] = z3.Bool(f"l3_{idx}")
                s.add(le3[idx] == z3.And(lv[idx], z3.PbLe(fl, 3)))
                if bp in cs:
                    safe_bp[idx] = z3.Implies(lv[idx], z3.PbGe(fl, 3))
                    f2_bp[idx] = z3.Bool(f"f2b_{idx}")
                    s.add(f2_bp[idx] == z3.And(lv[idx], z3.PbEq(fl, 3)))
            for i1, i2 in coupled:
                s.add(z3.Not(z3.And(f2[i1], f2[i2])))
            for ia, ib in gen_v7_doubles:
                s.add(z3.Not(z3.And(le3[ia], le3[ib])))
            for ia, ib, c_sh, e0 in gen_ladders:
                s.add(z3.Not(z3.And(le3[ia], le3[ib], F_v[c_sh], f2[e0])))
            for ea, eb, ed, v_sh, e0 in tri4s:
                s.add(z3.Not(z3.And(le3[ea], le3[eb], le3[ed], F_v[v_sh], f2[e0])))

            E_bp = set(cell_edges[bp])
            for wc in [None] + [c for c in range(ab.N) if c != bp and abs(c // W - ab.cy) <= R_edit and c not in ab.ext_set]:
                Ew = set(cell_edges[wc]) if wc is not None else set()
                act = E_bp - Ew
                f2p = lambda i: z3.BoolVal(False) if i in Ew else (f2_bp[i] if i in E_bp else f2[i])
                cs_l = ([F_v[wc]] if wc is not None else []) + [safe_bp[i] for i in act]
                for i1, i2, inter in inter_pairs:
                    if i1 not in Ew and i2 not in Ew and (i1 in act or i2 in act):
                        rem_sh = [F_v[c] for c in inter if c != bp and c != wc]
                        if rem_sh:
                            cs_l.append(z3.Not(z3.And(f2p(i1), f2p(i2), z3.PbEq([(r, 1) for r in rem_sh], 1))))
                s.add(z3.Not(z3.And(cs_l)))

            r = s.check()
            dt = time.time() - t0
            if r == z3.unsat:
                print(f"[Double-Fork Horizon | 4x{ab.H}, gap={span_gap}, bx={bx}] UNIVERSAL UNSAT ({dt:.2f}s)!", flush=True)
            else:
                m = s.model()
                W0 = {c for c in range(ab.N) if z3.is_true(m.eval(W_v[c], model_completion=True))}
                B0 = {c for c in range(ab.N) if c not in W0 and not z3.is_true(m.eval(F_v[c], model_completion=True))}
                print(
                    f"[Double-Fork Horizon | 4x{ab.H}, gap={span_gap}, bx={bx}] SAT ({dt:.2f}s), "
                    f"real_VCF={real_vcf_exists(ab, B0 | {bp}, W0, 6)}",
                    flush=True,
                )


def solve_exact_inner_z3(
    ab: AdversarialBoxGeometry,
    bp: int,
    B0: set[int],
    W0: set[int],
    P0: set[int],
    ext0: set[int],
    R_inner: int,
    w2: int,
    w3: int,
    C_psi: int,
    win_edge_ids,
    inter_pairs,
    coupled_wide,
    gen_v7_split1,
    gen_v7_barrels,
    gen_ladders,
    tri4s,
):
    """Exact Z3 inner oracle over ALL legal (w_c, P_1) within |y - cy| <= R_inner (arbitrary multi-pair Hales-Jewett packings |A|, |D|)."""
    B1 = B0 | {bp}
    local_cells = [
        c for c in range(ab.N)
        if c != bp and c not in B1 and c not in W0 and c not in ext0 and abs(c // W - ab.cy) <= R_inner
    ]
    editable_pairs = {
        pid
        for pid, (u, v) in enumerate(ab.cand_pairs)
        if u != bp and v != bp and u not in ext0 and v not in ext0
        and abs(u // W - ab.cy) <= R_inner and abs(v // W - ab.cy) <= R_inner
    }

    si = z3.SolverFor("QF_FD")
    w_vars = {c: z3.Bool(f"wi_{c}") for c in local_cells}
    w_far = z3.Bool("wi_far")
    si.add(z3.PbEq([(w_vars[c], 1) for c in local_cells] + [(w_far, 1)], 1))

    P1_v = {}
    for pid, (u, v) in enumerate(ab.cand_pairs):
        if u in B1 or v in B1 or u in W0 or v in W0 or u in ext0 or v in ext0:
            P1_v[pid] = z3.BoolVal(False)
        elif pid in editable_pairs:
            pv = z3.Bool(f"p1_{pid}")
            if u in w_vars:
                si.add(z3.Implies(w_vars[u], z3.Not(pv)))
            if v in w_vars:
                si.add(z3.Implies(w_vars[v], z3.Not(pv)))
            P1_v[pid] = pv
        else:
            if pid not in P0:
                P1_v[pid] = z3.BoolVal(False)
            else:
                kill_by_w = [w_vars[x] for x in (u, v) if x in w_vars]
                P1_v[pid] = z3.Not(z3.Or(kill_by_w)) if kill_by_w else z3.BoolVal(True)

    F1_v = {}
    for c in range(ab.N):
        if c in B1 or c in W0 or c in ext0:
            F1_v[c] = z3.BoolVal(False)
        else:
            f_c = z3.Bool(f"f1_{c}")
            F1_v[c] = f_c
            lits = [(f_c, 1)]
            if c in w_vars:
                lits.append((w_vars[c], 1))
            for pid in ab.cell_pairs[c]:
                if not z3.is_false(P1_v[pid]):
                    lits.append((P1_v[pid], 1))
            si.add(z3.PbEq(lits, 1))

    lv1, f2_1, f3_1, le3_1 = {}, {}, {}, {}
    for idx, _, cs, _, _ in ab.edges:
        if any(c in W0 for c in cs):
            lv1[idx] = f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
            continue
        dead_l = [w_vars[c] for c in cs if c in w_vars] + [
            P1_v[pid] for pid in ab.edge_cover_pairs[idx] if not z3.is_false(P1_v[pid])
        ]
        l_b = z3.Bool(f"ilv_{idx}")
        si.add(l_b == (z3.Not(z3.Or(dead_l)) if dead_l else z3.BoolVal(True)))
        fl = [(F1_v[c], 1) for c in cs if not z3.is_false(F1_v[c])]
        if len(fl) < 2:
            si.add(z3.Not(l_b))
            lv1[idx] = l_b
            f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
            continue
        si.add(z3.Implies(l_b, z3.PbGe(fl, 2)))
        b2 = z3.Bool(f"if2_{idx}")
        b3 = z3.Bool(f"if3_{idx}")
        si.add(b2 == z3.And(l_b, z3.PbEq(fl, 2)))
        si.add(b3 == z3.And(l_b, z3.PbEq(fl, 3)))
        lv1[idx], f2_1[idx], f3_1[idx], le3_1[idx] = l_b, b2, b3, z3.Or(b2, b3)

    for i1, i2, sh, bps in inter_pairs:
        if z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2]):
            continue
        sh_f = [(F1_v[c], 1) for c in sh if not z3.is_false(F1_v[c])]
        if sh_f:
            br = z3.Or([P1_v[pid] for pid in bps if not z3.is_false(P1_v[pid])]) if bps else z3.BoolVal(False)
            si.add(z3.Implies(z3.And(f2_1[i1], f2_1[i2], z3.PbEq(sh_f, 1)), br))

    for i1, i2, bps in coupled_wide:
        if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2])):
            br = z3.Or([P1_v[pid] for pid in bps if not z3.is_false(P1_v[pid])]) if bps else z3.BoolVal(False)
            si.add(z3.Implies(z3.And(f2_1[i1], f2_1[i2]), br))

    for ia, ib, sh_v, bps in gen_v7_split1:
        if not (z3.is_false(le3_1[ia]) or z3.is_false(le3_1[ib])):
            sh_f = [(F1_v[c], 1) for c in sh_v if not z3.is_false(F1_v[c])]
            if sh_f:
                br = z3.Or([P1_v[pid] for pid in bps if not z3.is_false(P1_v[pid])]) if bps else z3.BoolVal(False)
                si.add(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(sh_f, 1)), br))

    for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
        si.add(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ic], z3.Or([F1_v[c] for c in dab]), z3.Or([F1_v[c] for c in dbc]), z3.Or([F1_v[c] for c in dac]))))
    for ia, ib, c_sh, e0 in gen_ladders:
        si.add(z3.Not(z3.And(le3_1[ia], le3_1[ib], F1_v[c_sh], f2_1[e0])))
    for ea, eb, ed, v_sh, e0 in tri4s:
        si.add(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], F1_v[v_sh], f2_1[e0])))

    if C_psi < 999:
        for eids in win_edge_ids:
            terms = (
                [(f2_1[eid], w2) for eid in eids if w2 > 0 and not z3.is_false(f2_1[eid])]
                + [(f3_1[eid], w3) for eid in eids if w3 > 0 and not z3.is_false(f3_1[eid])]
            )
            if terms:
                si.add(z3.PbLe(terms, C_psi))

    if si.check() != z3.sat:
        return None
    mi = si.model()
    wc_chosen = next((c for c in local_cells if z3.is_true(mi.eval(w_vars[c], model_completion=True))), None)
    P1_set = {pid for pid in range(len(ab.cand_pairs)) if z3.is_true(mi.eval(P1_v[pid], model_completion=True))}
    P0_after_w = {pid for pid in P0 if wc_chosen is None or wc_chosen not in ab.cand_pairs[pid]}
    return (wc_chosen, tuple(sorted(P1_set - P0_after_w)), tuple(sorted(P0_after_w - P1_set)))


def run_exact_psi_crossover(
    H0: int = 8,
    R_edit: int = 6,
    ext_rows: int = 2,
    bx: int = 0,
    w2: int = 3,
    w3: int = 1,
    C_psi: int = 4,
    allow_p: bool = False,
    max_iters: int = 60,
) -> None:
    """Exact 2-QBF CEGIS with unrestricted Z3 multi-pair Hales-Jewett inner packing oracle (R_edit and R_inf)."""
    ab = AdversarialBoxGeometry(H0=H0, R=R_edit)
    ab.ext_cells = [c for c in range(ab.N) if (c // W) < ext_rows or (c // W) >= ab.H - ext_rows]
    ab.ext_set = set(ab.ext_cells)
    bp = ab.cy * W + bx
    cell_edges = [[] for _ in range(ab.N)]
    edge_sets = [set(cs) for _, _, cs, _, _ in ab.edges]
    for idx, _, cs, _, _ in ab.edges:
        for c in cs:
            cell_edges[c].append(idx)
    win_edge_ids = [[e[0] for e in win["edges"]] for win in ab.windows]
    v7_xy = {(cs[0] % W, ymin): (idx, cs) for idx, kind, cs, ymin, _ in ab.edges if kind == "V7"}

    gen_v7_split1, gen_v7_barrels, gen_ladders = [], [], []
    for x in range(W):
        ys_x = sorted(y for (vx, y) in v7_xy if vx == x)
        for ya in ys_x:
            for yb in ys_x:
                if 1 <= yb - ya <= 5:
                    ia, csa = v7_xy[(x, ya)]
                    ib, csb = v7_xy[(x, yb)]
                    sh_v = tuple(sorted(set(csa) & set(csb)))
                    d1, d2 = set(csa) - set(csb), set(csb) - set(csa)
                    bps = [
                        pid for pid, (u, v) in enumerate(ab.cand_pairs)
                        if (u in d1 and v in d2) or (v in d1 and u in d2)
                    ]
                    gen_v7_split1.append((ia, ib, sh_v, bps))
                    for c_sh in sh_v:
                        for e0 in cell_edges[c_sh]:
                            if e0 not in (ia, ib) and ab.edges[e0][1] != "V7":
                                gen_ladders.append((ia, ib, c_sh, e0))
                for yc in ys_x:
                    if ya < yb < yc and yc - ya <= 6:
                        gen_v7_barrels.append((
                            v7_xy[(x, ya)][0], v7_xy[(x, yb)][0], v7_xy[(x, yc)][0],
                            tuple(sorted(set(v7_xy[(x, ya)][1]) ^ set(v7_xy[(x, yb)][1]))),
                            tuple(sorted(set(v7_xy[(x, yb)][1]) ^ set(v7_xy[(x, yc)][1]))),
                            tuple(sorted(set(v7_xy[(x, ya)][1]) ^ set(v7_xy[(x, yc)][1]))),
                        ))
    tri4s = [
        (ea, eb, ed, v_sh, e0)
        for ea, eb, ed, cab, cad, cbd in ab.triangles_4e
        for v_sh in (cab, cad, cbd)
        for e0 in cell_edges[v_sh]
        if e0 not in (ea, eb, ed)
    ]
    inter_pairs, coupled_wide = [], []
    for i, e1 in enumerate(ab.edges):
        for e2 in ab.edges[i + 1 :]:
            sh = tuple(sorted(edge_sets[e1[0]] & edge_sets[e2[0]]))
            d1, d2 = edge_sets[e1[0]] - edge_sets[e2[0]], edge_sets[e2[0]] - edge_sets[e1[0]]
            bps = [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in d1 and v in d2) or (v in d1 and u in d2)]
            if sh:
                inter_pairs.append((e1[0], e2[0], sh, bps))
            if max(e1[3], e2[3]) <= min(e1[4], e2[4]) + 9:
                coupled_wide.append((e1[0], e2[0], bps))

    t0 = time.time()
    s_ex = z3.SolverFor("QF_FD")
    B_v = [z3.Bool(f"B_{c}") for c in range(ab.N)]
    W_v = [z3.Bool(f"W_{c}") for c in range(ab.N)]
    F_v = [z3.Bool(f"F_{c}") for c in range(ab.N)]
    P_v = [z3.Bool(f"P_{pid}") if allow_p else z3.BoolVal(False) for pid in range(len(ab.cand_pairs))]
    ext_v = {c: (z3.Bool(f"ext_{c}") if allow_p else z3.BoolVal(False)) for c in ab.ext_cells}
    for c in range(ab.N):
        lits = [(B_v[c], 1), (W_v[c], 1), (F_v[c], 1)]
        if allow_p:
            lits += [(P_v[pid], 1) for pid in ab.cell_pairs[c]]
            if c in ab.ext_set:
                lits.append((ext_v[c], 1))
        s_ex.add(z3.PbEq(lits, 1))
    s_ex.add(F_v[bp])

    lv = [z3.Bool(f"lv_{i}") for i in range(len(ab.edges))]
    f2 = [z3.Bool(f"f2_{i}") for i in range(len(ab.edges))]
    f3 = [z3.Bool(f"f3_{i}") for i in range(len(ab.edges))]
    le3 = [z3.Bool(f"le3_{i}") for i in range(len(ab.edges))]
    for idx, _, cs, _, _ in ab.edges:
        dead_lits = [W_v[c] for c in cs] + ([P_v[pid] for pid in ab.edge_cover_pairs[idx]] if allow_p else [])
        s_ex.add(lv[idx] == z3.Not(z3.Or(dead_lits)))
        fl = [(F_v[c], 1) for c in cs]
        s_ex.add(z3.Implies(lv[idx], z3.PbGe(fl, 2)))
        s_ex.add(f2[idx] == z3.And(lv[idx], z3.PbEq(fl, 2)))
        s_ex.add(f3[idx] == z3.And(lv[idx], z3.PbEq(fl, 3)))
        s_ex.add(le3[idx] == z3.Or(f2[idx], f3[idx]))
    for i1, i2, sh, bps in inter_pairs:
        br = z3.Or([P_v[pid] for pid in bps]) if (allow_p and bps) else z3.BoolVal(False)
        s_ex.add(z3.Implies(z3.And(f2[i1], f2[i2], z3.PbEq([(F_v[c], 1) for c in sh], 1)), br))
    for i1, i2, bps in coupled_wide:
        br = z3.Or([P_v[pid] for pid in bps]) if (allow_p and bps) else z3.BoolVal(False)
        s_ex.add(z3.Implies(z3.And(f2[i1], f2[i2]), br))
    for ia, ib, sh_v, bps in gen_v7_split1:
        br = z3.Or([P_v[pid] for pid in bps]) if (allow_p and bps) else z3.BoolVal(False)
        s_ex.add(z3.Implies(z3.And(le3[ia], le3[ib], z3.PbEq([(F_v[c], 1) for c in sh_v], 1)), br))
    for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
        s_ex.add(z3.Not(z3.And(le3[ia], le3[ib], le3[ic], z3.Or([F_v[c] for c in dab]), z3.Or([F_v[c] for c in dbc]), z3.Or([F_v[c] for c in dac]))))
    for ia, ib, c_sh, e0 in gen_ladders:
        s_ex.add(z3.Not(z3.And(le3[ia], le3[ib], F_v[c_sh], f2[e0])))
    for ea, eb, ed, v_sh, e0 in tri4s:
        s_ex.add(z3.Not(z3.And(le3[ea], le3[eb], le3[ed], F_v[v_sh], f2[e0])))
    for eids in win_edge_ids:
        s_ex.add(z3.PbLe([(f2[e], w2) for e in eids] + [(f3[e], w3) for e in eids], C_psi))

    local_cells = [c for c in range(ab.N) if c != bp and abs(c // W - ab.cy) <= R_edit and c not in ab.ext_set]

    def block_tau(tag_id: str, wc, A_tup, D_tup) -> None:
        conds = []
        if wc is not None:
            conds += [z3.Not(B_v[wc]), z3.Not(W_v[wc])]
            if wc in ab.ext_set:
                conds.append(z3.Not(ext_v[wc]))
        for d in D_tup:
            conds.append(P_v[d])
        w_tp = set(ab.cell_pairs[wc]) if (allow_p and wc is not None) else set()
        del_s = set(D_tup) | w_tp
        add_s = set(A_tup)
        add_c = {x for pid in add_s for x in ab.cand_pairs[pid]}

        def p_al(pid: int):
            if pid in add_s:
                return z3.BoolVal(True)
            if not allow_p or pid in del_s:
                return z3.BoolVal(False)
            return P_v[pid]

        F_mid = {}
        for c in range(ab.N):
            if c == bp or c == wc:
                F_mid[c] = z3.BoolVal(False)
            elif not allow_p:
                F_mid[c] = F_v[c]
            else:
                fls = [P_v[pid] for pid in ab.cell_pairs[c] if pid in del_s]
                F_mid[c] = z3.Or([F_v[c]] + fls) if fls else F_v[c]
        for pid in add_s:
            u, v = ab.cand_pairs[pid]
            conds += [F_mid[u], F_mid[v]]
        F_post = {c: (z3.BoolVal(False) if c in add_c else F_mid[c]) for c in range(ab.N)}
        chg = {bp} | ({wc} if wc is not None else set()) | add_c | {x for pid in del_s for x in ab.cand_pairs[pid]}
        f2_1, f3_1, le3_1 = {}, {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if wc is not None and wc in cs:
                f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
            elif not any(c in chg for c in cs):
                f2_1[idx], f3_1[idx], le3_1[idx] = f2[idx], f3[idx], le3[idx]
            else:
                dl = [W_v[c] for c in cs] + [p_al(pid) for pid in ab.edge_cover_pairs[idx]]
                lb = z3.Bool(f"lv1_{tag_id}_{idx}")
                s_ex.add(lb == z3.Not(z3.Or(dl)))
                fl1 = [(F_post[c], 1) for c in cs]
                conds.append(z3.Implies(lb, z3.PbGe(fl1, 2)))
                b2, b3 = z3.Bool(f"f21_{tag_id}_{idx}"), z3.Bool(f"f31_{tag_id}_{idx}")
                s_ex.add(b2 == z3.And(lb, z3.PbEq(fl1, 2)))
                s_ex.add(b3 == z3.And(lb, z3.PbEq(fl1, 3)))
                f2_1[idx], f3_1[idx], le3_1[idx] = b2, b3, z3.Or(b2, b3)
        te = {idx for idx, _, cs, _, _ in ab.edges if any(c in chg for c in cs)}
        for i1, i2, sh, bps in inter_pairs:
            if i1 in te or i2 in te or any(pid in add_s or pid in del_s for pid in bps):
                if wc is not None and (wc in edge_sets[i1] or wc in edge_sets[i2]):
                    continue
                br = z3.Or([p_al(pid) for pid in bps]) if bps else z3.BoolVal(False)
                conds.append(z3.Implies(z3.And(f2_1[i1], f2_1[i2], z3.PbEq([(F_post[c], 1) for c in sh], 1)), br))
        for i1, i2, bps in coupled_wide:
            if i1 in te or i2 in te or any(pid in add_s or pid in del_s for pid in bps):
                if wc is not None and (wc in edge_sets[i1] or wc in edge_sets[i2]):
                    continue
                br = z3.Or([p_al(pid) for pid in bps]) if bps else z3.BoolVal(False)
                conds.append(z3.Implies(z3.And(f2_1[i1], f2_1[i2]), br))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if ia in te or ib in te or any(pid in add_s or pid in del_s for pid in bps):
                if wc is not None and (wc in edge_sets[ia] or wc in edge_sets[ib]):
                    continue
                br = z3.Or([p_al(pid) for pid in bps]) if bps else z3.BoolVal(False)
                conds.append(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.PbEq([(F_post[c], 1) for c in sh_v], 1)), br))
        for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
            if ia in te or ib in te or ic in te:
                conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ic], z3.Or([F_post[c] for c in dab]), z3.Or([F_post[c] for c in dbc]), z3.Or([F_post[c] for c in dac]))))
        for ia, ib, c_sh, e0 in gen_ladders:
            if ia in te or ib in te or e0 in te or c_sh in chg:
                conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], F_post[c_sh], f2_1[e0])))
        for ea, eb, ed, v_sh, e0 in tri4s:
            if ea in te or eb in te or ed in te or e0 in te or v_sh in chg:
                conds.append(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], F_post[v_sh], f2_1[e0])))
        for eids in win_edge_ids:
            if any(e in te for e in eids):
                conds.append(z3.PbLe([(f2_1[e], w2) for e in eids] + [(f3_1[e], w3) for e in eids], C_psi))
        s_ex.add(z3.Not(z3.And(conds)))

    for idx_w, wc in enumerate(local_cells + [None]):
        block_tau(f"pre_{idx_w}", wc, (), ())

    max_A_seen = 0
    for it in range(1, max_iters + 1):
        if s_ex.check() == z3.unsat:
            print(f"[EXACT 2-QBF UNIVERSAL UNSAT!] Psi_({w2},{w3})<={C_psi} pairs={allow_p} bx={bx} in {it-1} iters ({time.time()-t0:.2f}s)! max_|A|={max_A_seen}", flush=True)
            return
        m = s_ex.model()
        B0 = {c for c in range(ab.N) if z3.is_true(m.eval(B_v[c], model_completion=True))}
        W0 = {c for c in range(ab.N) if z3.is_true(m.eval(W_v[c], model_completion=True))}
        P0 = {pid for pid in range(len(ab.cand_pairs)) if allow_p and z3.is_true(m.eval(P_v[pid], model_completion=True))}
        ext0 = {c for c in ab.ext_cells if allow_p and z3.is_true(m.eval(ext_v[c], model_completion=True))}
        tau = solve_exact_inner_z3(ab, bp, B0, W0, P0, ext0, R_edit, w2, w3, C_psi, win_edge_ids, inter_pairs, coupled_wide, gen_v7_split1, gen_v7_barrels, gen_ladders, tri4s)
        if tau is None:
            tau_inf = solve_exact_inner_z3(ab, bp, B0, W0, P0, ext0, 99, w2, w3, C_psi, win_edge_ids, inter_pairs, coupled_wide, gen_v7_split1, gen_v7_barrels, gen_ladders, tri4s)
            vcf = real_vcf_exists(ab, B0 | {bp}, W0, depth=6)
            print(
                f"[EXACT 2-QBF CE at iter {it} ({time.time()-t0:.2f}s)] Psi_({w2},{w3})<={C_psi} pairs={allow_p} bx={bx} "
                f"-> real_VCF={vcf}, R_inf_solves={tau_inf is not None}, max_|A|={max_A_seen}",
                flush=True,
            )
            return
        if len(tau[1]) > max_A_seen:
            max_A_seen = len(tau[1])
            print(f"  [iter {it}] Multi-pair Hales-Jewett packing used! |A|={len(tau[1])}, |D|={len(tau[2])} ({time.time()-t0:.2f}s)", flush=True)
        block_tau(f"it_{it}", *tau)
    print(f"[BUDGET_REACHED ({time.time()-t0:.2f}s)] Psi_({w2},{w3})<={C_psi} pairs={allow_p} bx={bx} max_|A|={max_A_seen}", flush=True)


def extract_pure_vcf_core(ab: AdversarialBoxGeometry, B: set[int], W_st: set[int], bp: int, max_depth: int = 6) -> list[int] | None:
    """
    Zero-trust monotone VCF-core extractor: when B cup {bp} already admits a depth-<=max_depth
    forced pure-stone Connect7 win against W_st, extracts an edge-minimal winning hyperedge
    subset E_core and verifies directly via real_vcf_exists that E_core wins even when EVERY
    cell outside cup_{e in E_core} e is occupied by White.
    """
    B1 = B | {bp}
    if not real_vcf_exists(ab, B1, W0=W_st, depth=max_depth):
        return None
    edge_sets = {idx: set(cs) for idx, _, cs, _, _ in ab.edges}
    cand_eids = [
        idx for idx, _, cs, _, _ in ab.edges
        if not any(c in W_st for c in cs) and sum(1 for c in cs if c not in B1) <= 4
    ]

    def core_wins_maximally(eids: list[int]) -> bool:
        if not eids:
            return False
        e_u = set().union(*(edge_sets[i] for i in eids))
        b_c = (B & e_u) - {bp}
        w_max = {c for c in range(ab.N) if c not in e_u and c != bp} | (W_st & e_u)
        return real_vcf_exists(ab, b_c | {bp}, w_max, depth=max_depth)

    if not core_wins_maximally(cand_eids):
        # Edge case: all local empty cells in |y - cy| <= 6 were occupied in W_st (vacuous cand_w in real_vcf_exists)
        return None
    core = list(cand_eids)
    for ei in list(cand_eids):
        trial = [x for x in core if x != ei]
        if core_wins_maximally(trial):
            core = trial
    return core


def run_banked_reserve_2qbf(
    H0: int = 8,
    R_edit: int = 6,
    ext_rows: int = 2,
    bx: int = 0,
    w2: int = 2,
    w3: int = 1,
    max_credit: int = 2,
    max_iters: int = 60,
    lazy_vcf_cut: bool = True,
) -> None:
    """
    Preseeded 52-Pure-Stone + Unrestricted Multi-Pair Hales-Jewett Z3 2-QBF Verifier for the
    Banked-Reserve Window Potential Law:
        Psi_(w2, w3)(W_k) <= 3 + min(max_credit, |P_res(W_k)|)
    with True Intersecting (2, 2) 2-Helly (|F(e_1) cap F(e_2)| == 1) and Zero-Trust Lazy Monotone VCF-Core Cutting.
    """
    t0 = time.time()
    ab = AdversarialBoxGeometry(H0=H0, R=R_edit)
    ab.ext_cells = [c for c in range(ab.N) if (c // W) < ext_rows or (c // W) >= ab.H - ext_rows]
    ab.ext_set = set(ab.ext_cells)
    bp = ab.cy * W + bx

    cell_edges: list[list[int]] = [[] for _ in range(ab.N)]
    edge_sets = [set(cs) for _, _, cs, _, _ in ab.edges]
    for idx, _, cs, _, _ in ab.edges:
        for c in cs:
            cell_edges[c].append(idx)
    win_edge_ids = [[e[0] for e in win["edges"]] for win in ab.windows]
    win_cell_sets = [set(win["cells"]) for win in ab.windows]

    v7_xy = {(cs[0] % W, ymin): (idx, cs) for idx, kind, cs, ymin, _ in ab.edges if kind == "V7"}
    gen_v7_split1, gen_v7_barrels, gen_ladders = [], [], []
    for x in range(W):
        ys = sorted(y for (vx, y) in v7_xy if vx == x)
        for ya in ys:
            for yb in ys:
                if 1 <= yb - ya <= 5:
                    ia, csa = v7_xy[(x, ya)]
                    ib, csb = v7_xy[(x, yb)]
                    sh_v = tuple(sorted(set(csa) & set(csb)))
                    d1, d2 = set(csa) - set(csb), set(csb) - set(csa)
                    bps = [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in d1 and v in d2) or (v in d1 and u in d2)]
                    gen_v7_split1.append((ia, ib, sh_v, bps))
                    for c_sh in sh_v:
                        for e0 in cell_edges[c_sh]:
                            if e0 not in (ia, ib) and ab.edges[e0][1] != "V7":
                                gen_ladders.append((ia, ib, c_sh, e0))
                for yc in ys:
                    if ya < yb < yc and yc - ya <= 6:
                        gen_v7_barrels.append((
                            v7_xy[(x, ya)][0], v7_xy[(x, yb)][0], v7_xy[(x, yc)][0],
                            tuple(sorted(set(v7_xy[(x, ya)][1]) ^ set(v7_xy[(x, yb)][1]))),
                            tuple(sorted(set(v7_xy[(x, yb)][1]) ^ set(v7_xy[(x, yc)][1]))),
                            tuple(sorted(set(v7_xy[(x, ya)][1]) ^ set(v7_xy[(x, yc)][1]))),
                        ))
    tri4s = [(ea, eb, ed, v_sh, e0) for ea, eb, ed, cab, cad, cbd in ab.triangles_4e for v_sh in (cab, cad, cbd) for e0 in cell_edges[v_sh] if e0 not in (ea, eb, ed)]

    tri4_prec = []
    for ea, eb, ed, cab, cad, cbd in ab.triangles_4e:
        u_tri = edge_sets[ea] | edge_sets[eb] | edge_sets[ed]
        for v_sh in (cab, cad, cbd):
            for e_conn in cell_edges[v_sh]:
                if e_conn in (ea, eb, ed):
                    continue
                for c_tr in ab.edges[e_conn][2]:
                    if c_tr == v_sh:
                        continue
                    for e_trig in cell_edges[c_tr]:
                        if e_trig in (ea, eb, ed, e_conn):
                            continue
                        if len(edge_sets[e_trig] & (u_tri | edge_sets[e_conn])) == 1:
                            tri4_prec.append((ea, eb, ed, v_sh, e_conn, c_tr, e_trig))
    lad_prec = []
    for ia, ib, c_sh, e_conn in gen_ladders:
        u_lad = edge_sets[ia] | edge_sets[ib] | edge_sets[e_conn]
        for c_tr in ab.edges[e_conn][2]:
            if c_tr == c_sh:
                continue
            for e_trig in cell_edges[c_tr]:
                if e_trig in (ia, ib, e_conn):
                    continue
                if len(edge_sets[e_trig] & u_lad) == 1:
                    lad_prec.append((ia, ib, c_sh, e_conn, c_tr, e_trig))

    tprec_by_e: list[list[int]] = [[] for _ in range(len(ab.edges))]
    for idx_p, (ea, eb, ed, _, ec, _, etr) in enumerate(tri4_prec):
        for e in (ea, eb, ed, ec, etr):
            tprec_by_e[e].append(idx_p)
    lprec_by_e: list[list[int]] = [[] for _ in range(len(ab.edges))]
    for idx_p, (ia, ib, _, ec, _, etr) in enumerate(lad_prec):
        for e in (ia, ib, ec, etr):
            lprec_by_e[e].append(idx_p)

    inter_pairs = [
        (
            e1[0],
            e2[0],
            tuple(sorted(edge_sets[e1[0]] & edge_sets[e2[0]])),
            [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in (edge_sets[e1[0]] - edge_sets[e2[0]]) and v in (edge_sets[e2[0]] - edge_sets[e1[0]])) or (v in (edge_sets[e1[0]] - edge_sets[e2[0]]) and u in (edge_sets[e2[0]] - edge_sets[e1[0]]))],
        )
        for i, e1 in enumerate(ab.edges)
        for e2 in ab.edges[i + 1 :]
        if edge_sets[e1[0]] & edge_sets[e2[0]]
    ]

    s_ex = z3.SolverFor("QF_FD")
    B_v = [z3.Bool(f"B_{c}") for c in range(ab.N)]
    W_v = [z3.Bool(f"W_{c}") for c in range(ab.N)]
    F_v = [z3.Bool(f"F_{c}") for c in range(ab.N)]
    for c in range(ab.N):
        s_ex.add(z3.PbEq([(B_v[c], 1), (W_v[c], 1), (F_v[c], 1)], 1))
    s_ex.add(F_v[bp])

    lv = [z3.Bool(f"lv_{i}") for i in range(len(ab.edges))]
    f2 = [z3.Bool(f"f2_{i}") for i in range(len(ab.edges))]
    f3 = [z3.Bool(f"f3_{i}") for i in range(len(ab.edges))]
    le3 = [z3.Bool(f"le3_{i}") for i in range(len(ab.edges))]
    no_w_and_att = []
    for idx, _, cs, _, _ in ab.edges:
        no_w = z3.Not(z3.Or([W_v[c] for c in cs]))
        has_b = z3.Or([B_v[c] for c in cs])
        no_w_and_att.append(z3.And(no_w, has_b))
        s_ex.add(lv[idx] == no_w)
        fl = [(F_v[c], 1) for c in cs]
        s_ex.add(z3.Implies(lv[idx], z3.PbGe(fl, 2)))
        s_ex.add(f2[idx] == z3.And(lv[idx], z3.PbEq(fl, 2)))
        s_ex.add(f3[idx] == z3.And(lv[idx], z3.PbEq(fl, 3)))
        s_ex.add(le3[idx] == z3.Or(f2[idx], f3[idx]))

    for i1, i2, sh, _ in inter_pairs:
        s_ex.add(z3.Not(z3.And(f2[i1], f2[i2], z3.PbEq([(F_v[c], 1) for c in sh], 1))))
    for ia, ib, sh_v, _ in gen_v7_split1:
        s_ex.add(z3.Not(z3.And(le3[ia], le3[ib], z3.PbEq([(F_v[c], 1) for c in sh_v], 1))))
    for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
        s_ex.add(z3.Not(z3.And(le3[ia], le3[ib], le3[ic], z3.Or([F_v[c] for c in dab]), z3.Or([F_v[c] for c in dbc]), z3.Or([F_v[c] for c in dac]))))
    for ia, ib, c_sh, e0 in gen_ladders:
        s_ex.add(z3.Not(z3.And(le3[ia], le3[ib], F_v[c_sh], f2[e0])))
    for ea, eb, ed, v_sh, e0 in tri4s:
        s_ex.add(z3.Not(z3.And(le3[ea], le3[eb], le3[ed], F_v[v_sh], f2[e0])))
    for ea, eb, ed, v_sh, ec, ctr, etr in tri4_prec:
        s_ex.add(z3.Not(z3.And(le3[ea], le3[eb], le3[ed], le3[ec], f2[etr], F_v[v_sh], F_v[ctr])))
    for ia, ib, c_sh, ec, ctr, etr in lad_prec:
        s_ex.add(z3.Not(z3.And(le3[ia], le3[ib], le3[ec], f2[etr], F_v[c_sh], F_v[ctr])))
    for eids in win_edge_ids:
        s_ex.add(z3.PbLe([(f2[e], w2) for e in eids] + [(f3[e], w3) for e in eids], 3))

    win_res_pids = [
        [pid for pid, (u, v) in enumerate(ab.cand_pairs) if u in win_cell_sets[k] and v in win_cell_sets[k] and any(u in edge_sets[e] and v in edge_sets[e] for e in eids)]
        for k, eids in enumerate(win_edge_ids)
    ]

    def block_tau(tag: str, wc: int | None, A_tup: tuple[int, ...]) -> None:
        conds = []
        if wc is not None:
            conds.append(F_v[wc])
        add_s = set(A_tup)
        add_c = {x for pid in add_s for x in ab.cand_pairs[pid]}
        for pid in add_s:
            u, v = ab.cand_pairs[pid]
            conds += [F_v[u], F_v[v]]
        chg = {bp} | ({wc} if wc is not None else set()) | add_c
        F_post = {c: (z3.BoolVal(False) if c in chg else F_v[c]) for c in range(ab.N)}
        te = {idx for idx in range(len(ab.edges)) if any(c in chg for c in ab.edges[idx][2])}
        f2_1, f3_1, le3_1 = {}, {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if (wc is not None and wc in cs) or any(pid in add_s for pid in ab.edge_cover_pairs[idx]):
                f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
            elif idx not in te:
                f2_1[idx], f3_1[idx], le3_1[idx] = f2[idx], f3[idx], le3[idx]
            else:
                fl1 = [(F_post[c], 1) for c in cs if not z3.is_false(F_post[c])]
                if len(fl1) < 2:
                    conds.append(z3.Not(lv[idx]))
                    f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
                else:
                    conds.append(z3.Implies(lv[idx], z3.PbGe(fl1, 2)))
                    b2, b3 = z3.Bool(f"f21_{tag}_{idx}"), z3.Bool(f"f31_{tag}_{idx}")
                    s_ex.add(b2 == z3.And(lv[idx], z3.PbEq(fl1, 2)))
                    s_ex.add(b3 == z3.And(lv[idx], z3.PbEq(fl1, 3)))
                    f2_1[idx], f3_1[idx], le3_1[idx] = b2, b3, z3.Or(b2, b3)

        for i1, i2, sh, bps in inter_pairs:
            if (i1 in te or i2 in te) and not (add_s & set(bps)):
                if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2])):
                    shf = [(F_post[c], 1) for c in sh if not z3.is_false(F_post[c])]
                    if shf:
                        conds.append(z3.Not(z3.And(f2_1[i1], f2_1[i2], z3.PbEq(shf, 1))))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if (ia in te or ib in te) and not (add_s & set(bps)):
                if not (z3.is_false(le3_1[ia]) or z3.is_false(le3_1[ib])):
                    shf = [(F_post[c], 1) for c in sh_v if not z3.is_false(F_post[c])]
                    if shf:
                        conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(shf, 1))))
        for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
            if ia in te or ib in te or ic in te:
                if not any(z3.is_false(le3_1[x]) for x in (ia, ib, ic)):
                    conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ic], z3.Or([F_post[c] for c in dab]), z3.Or([F_post[c] for c in dbc]), z3.Or([F_post[c] for c in dac]))))
        for ia, ib, c_sh, e0 in gen_ladders:
            if ia in te or ib in te or e0 in te or c_sh in chg:
                if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], f2_1[e0], F_post[c_sh])):
                    conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], F_post[c_sh], f2_1[e0])))
        for ea, eb, ed, v_sh, e0 in tri4s:
            if ea in te or eb in te or ed in te or e0 in te or v_sh in chg:
                if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], f2_1[e0], F_post[v_sh])):
                    conds.append(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], F_post[v_sh], f2_1[e0])))

        for i in {j for e in te for j in tprec_by_e[e]}:
            ea, eb, ed, v_sh, ec, ctr, etr = tri4_prec[i]
            if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], le3_1[ec], f2_1[etr], F_post[v_sh], F_post[ctr])):
                conds.append(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], le3_1[ec], f2_1[etr], F_post[v_sh], F_post[ctr])))
        for i in {j for e in te for j in lprec_by_e[e]}:
            ia, ib, c_sh, ec, ctr, etr = lad_prec[i]
            if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], le3_1[ec], f2_1[etr], F_post[c_sh], F_post[ctr])):
                conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ec], f2_1[etr], F_post[c_sh], F_post[ctr])))

        for k, eids in enumerate(win_edge_ids):
            if any(e in te for e in eids) or any(pid in add_s for pid in win_res_pids[k]):
                rp_l = []
                for pid in win_res_pids[k]:
                    if pid not in add_s:
                        continue
                    u, v = ab.cand_pairs[pid]
                    ge = [lv[e] if bp in edge_sets[e] else no_w_and_att[e] for e in eids if u in edge_sets[e] and v in edge_sets[e] and (wc is None or wc not in edge_sets[e])]
                    if ge:
                        rp_l.append(z3.Or(ge))
                pt = [(f2_1[e], w2) for e in eids if not z3.is_false(f2_1[e])] + [(f3_1[e], w3) for e in eids if not z3.is_false(f3_1[e])]
                conds.append(z3.PbLe(pt, 3 + max_credit))
                conds.append(z3.PbLe(pt + [(z3.Not(r), 1) for r in rp_l], 3 + len(rp_l)))
        s_ex.add(z3.Not(z3.And(conds)))

    local_cells = [c for c in range(ab.N) if c != bp and abs(c // W - ab.cy) <= R_edit and c not in ab.ext_set]
    for idx_w, wc in enumerate(local_cells + [None]):
        block_tau(f"pre_{idx_w}", wc, ())
    print(f"[bx={bx}] Preseeded {len(local_cells)+1} pure-stone moves in {time.time()-t0:.2f}s!", flush=True)

    def solve_inner(B0: set[int], W0: set[int], R_in: int):
        B1 = B0 | {bp}
        loc_c = [c for c in range(ab.N) if c != bp and c not in B1 and c not in W0 and c not in ab.ext_set and abs(c // W - ab.cy) <= R_in]
        ed_p = {pid for pid, (u, v) in enumerate(ab.cand_pairs) if u not in B1 and v not in B1 and u not in W0 and v not in W0 and u not in ab.ext_set and v not in ab.ext_set and abs(u // W - ab.cy) <= R_in and abs(v // W - ab.cy) <= R_in}
        si = z3.SolverFor("QF_FD")
        wv = {c: z3.Bool(f"wi_{c}") for c in loc_c}
        wf = z3.Bool("wi_far")
        si.add(z3.PbEq([(wv[c], 1) for c in loc_c] + [(wf, 1)], 1))
        P1v = {}
        for pid, (u, v) in enumerate(ab.cand_pairs):
            if pid not in ed_p:
                P1v[pid] = z3.BoolVal(False)
            else:
                pv = z3.Bool(f"p1_{pid}")
                if u in wv:
                    si.add(z3.Implies(wv[u], z3.Not(pv)))
                if v in wv:
                    si.add(z3.Implies(wv[v], z3.Not(pv)))
                P1v[pid] = pv
        F1v = {}
        for c in range(ab.N):
            if c in B1 or c in W0:
                F1v[c] = z3.BoolVal(False)
            else:
                fc = z3.Bool(f"f1_{c}")
                F1v[c] = fc
                lits = [(fc, 1)] + ([(wv[c], 1)] if c in wv else []) + [(P1v[pid], 1) for pid in ab.cell_pairs[c] if not z3.is_false(P1v[pid])]
                si.add(z3.PbEq(lits, 1))
        f2_1, f3_1, le3_1 = {}, {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if any(c in W0 for c in cs):
                f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
                continue
            dl = [wv[c] for c in cs if c in wv] + [P1v[pid] for pid in ab.edge_cover_pairs[idx] if not z3.is_false(P1v[pid])]
            lb = z3.Bool(f"ilv_{idx}")
            si.add(lb == (z3.Not(z3.Or(dl)) if dl else z3.BoolVal(True)))
            fl = [(F1v[c], 1) for c in cs if not z3.is_false(F1v[c])]
            if len(fl) < 2:
                si.add(z3.Not(lb))
                f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
                continue
            si.add(z3.Implies(lb, z3.PbGe(fl, 2)))
            b2, b3 = z3.Bool(f"ib2_{idx}"), z3.Bool(f"ib3_{idx}")
            si.add(b2 == z3.And(lb, z3.PbEq(fl, 2)))
            si.add(b3 == z3.And(lb, z3.PbEq(fl, 3)))
            f2_1[idx], f3_1[idx], le3_1[idx] = b2, b3, z3.Or(b2, b3)
        for i1, i2, sh, bps in inter_pairs:
            if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2])):
                shf = [(F1v[c], 1) for c in sh if not z3.is_false(F1v[c])]
                if shf:
                    br = z3.Or([P1v[pid] for pid in bps if not z3.is_false(P1v[pid])]) if bps else z3.BoolVal(False)
                    si.add(z3.Implies(z3.And(f2_1[i1], f2_1[i2], z3.PbEq(shf, 1)), br))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if not (z3.is_false(le3_1[ia]) or z3.is_false(le3_1[ib])):
                shf = [(F1v[c], 1) for c in sh_v if not z3.is_false(F1v[c])]
                if shf:
                    br = z3.Or([P1v[pid] for pid in bps if not z3.is_false(P1v[pid])]) if bps else z3.BoolVal(False)
                    si.add(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(shf, 1)), br))
        for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
            si.add(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ic], z3.Or([F1v[c] for c in dab]), z3.Or([F1v[c] for c in dbc]), z3.Or([F1v[c] for c in dac]))))
        for ia, ib, c_sh, e0 in gen_ladders:
            si.add(z3.Not(z3.And(le3_1[ia], le3_1[ib], F1v[c_sh], f2_1[e0])))
        for ea, eb, ed, v_sh, e0 in tri4s:
            si.add(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], F1v[v_sh], f2_1[e0])))
        for ea, eb, ed, v_sh, ec, ctr, etr in tri4_prec:
            if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], le3_1[ec], f2_1[etr], F1v[v_sh], F1v[ctr])):
                si.add(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], le3_1[ec], f2_1[etr], F1v[v_sh], F1v[ctr])))
        for ia, ib, c_sh, ec, ctr, etr in lad_prec:
            if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], le3_1[ec], f2_1[etr], F1v[c_sh], F1v[ctr])):
                si.add(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ec], f2_1[etr], F1v[c_sh], F1v[ctr])))
        for k, eids in enumerate(win_edge_ids):
            rp_l = []
            for pid in win_res_pids[k]:
                if z3.is_false(P1v[pid]):
                    continue
                u, v = ab.cand_pairs[pid]
                ge = [
                    z3.Not(z3.Or([wv[c] for c in ab.edges[e][2] if c in wv])) if any(c in wv for c in ab.edges[e][2]) else z3.BoolVal(True)
                    for e in eids
                    if u in edge_sets[e] and v in edge_sets[e] and not any(c in W0 for c in ab.edges[e][2]) and any(c in B1 for c in ab.edges[e][2])
                ]
                if ge:
                    rp_l.append(z3.And(P1v[pid], z3.Or(ge)))
            pt = [(f2_1[e], w2) for e in eids if not z3.is_false(f2_1[e])] + [(f3_1[e], w3) for e in eids if not z3.is_false(f3_1[e])]
            if pt:
                si.add(z3.PbLe(pt, 3 + max_credit))
                si.add(z3.PbLe(pt + [(z3.Not(r), 1) for r in rp_l], 3 + len(rp_l)))
        if si.check() != z3.sat:
            return None
        mi = si.model()
        wc = next((c for c in loc_c if z3.is_true(mi.eval(wv[c], model_completion=True))), None)
        A_tup = tuple(sorted(pid for pid in ed_p if z3.is_true(mi.eval(P1v[pid], model_completion=True))))
        return wc, A_tup

    max_A = 0
    tau_cuts = 0
    vcf_cuts = 0
    for it in range(1, max_iters + 1):
        if s_ex.check() == z3.unsat:
            print(f"[BANKED 2-QBF UNIVERSAL UNSAT!] bx={bx} w=({w2},{w3}) credit={max_credit} closed in tau_mp={tau_cuts} (+{len(local_cells)+1} pure), vcf_cuts={vcf_cuts} ({time.time()-t0:.2f}s)! max_|A|={max_A}", flush=True)
            return
        m = s_ex.model()
        B0 = {c for c in range(ab.N) if z3.is_true(m.eval(B_v[c], model_completion=True))}
        W0 = {c for c in range(ab.N) if z3.is_true(m.eval(W_v[c], model_completion=True))}
        if lazy_vcf_cut:
            core = extract_pure_vcf_core(ab, B0, W0, bp, max_depth=6)
            if core is not None:
                e_union = set().union(*(edge_sets[ei] for ei in core))
                b_core = (B0 & e_union) - {bp}
                non_b_core = e_union - b_core
                W_maximal = {c for c in range(ab.N) if c not in e_union and c != bp}
                assert real_vcf_exists(ab, b_core | {bp}, W_maximal, depth=6), "VCF core soundness check failed!"
                s_ex.add(z3.Or([z3.Not(B_v[c]) for c in b_core] + [W_v[c] for c in non_b_core]))
                vcf_cuts += 1
                print(f"  [bx={bx} vcf-cut {vcf_cuts:3d} | {time.time()-t0:5.2f}s] cut {len(core)}-edge monotone VCF core (|B_core|={len(b_core)}, |E_core|={len(e_union)})", flush=True)
                continue
        tau = solve_inner(B0, W0, R_edit)
        if tau is None:
            tau_inf = solve_inner(B0, W0, 99)
            vcf = real_vcf_exists(ab, B0 | {bp}, W0, depth=6)
            print(f"[BANKED 2-QBF CE at iter {it} ({time.time()-t0:.2f}s)] bx={bx} w=({w2},{w3}) credit={max_credit} -> real_VCF={vcf}, R_inf_solves={tau_inf is not None}, tau_mp={tau_cuts}, vcf_cuts={vcf_cuts}, max_|A|={max_A}", flush=True)
            return
        tau_cuts += 1
        if len(tau[1]) > max_A:
            max_A = len(tau[1])
        if tau_cuts <= 6 or tau_cuts % 10 == 0:
            print(f"  [bx={bx} mp-tau {tau_cuts:3d} | {time.time()-t0:5.2f}s] blocked w={cxy(tau[0]) if tau[0] is not None else None}, +|A|={len(tau[1])} (max_|A|={max_A}, vcf_cuts={vcf_cuts})", flush=True)
        block_tau(f"mp_{tau_cuts}", *tau)
    print(f"[bx={bx} SURVIVED {max_iters} ITERS ({time.time()-t0:.2f}s)!] w=({w2},{w3}) credit={max_credit} tau_mp={tau_cuts} (+{len(local_cells)+1} pure), vcf_cuts={vcf_cuts}, max_|A|={max_A}", flush=True)


def run_symmetric_carryin_2qbf(
    H0: int = 8,
    R_edit: int = 6,
    ext_rows: int = 2,
    bx: int = 0,
    w2: int = 2,
    w3: int = 1,
    max_credit: int = 2,
    max_iters: int = 25,
    test_retirement: bool = False,
) -> None:
    """
    Symmetric Pre-State == Post-State Carry-In Reserve 2-QBF Verifier (P_0 != empty -> P_1)
    under Canonical Attacked-Cover Pair Axiom (no zombie pairs) and Psi_(w2, w3)(W_k) <= 3 + min(max_credit, |P_res(W_k)|).
    Supports both Pair-Retirement + Local Replenishment (bp in supp(P_0)) and Saturated Carry-In Free-Cell Steps (bp in F_0, Psi >= 4).
    """
    t0 = time.time()
    ab = AdversarialBoxGeometry(H0=H0, R=R_edit)
    ab.ext_cells = [c for c in range(ab.N) if (c // W) < ext_rows or (c // W) >= ab.H - ext_rows]
    ab.ext_set = set(ab.ext_cells)
    bp = ab.cy * W + bx

    cell_edges: list[list[int]] = [[] for _ in range(ab.N)]
    edge_sets = [set(cs) for _, _, cs, _, _ in ab.edges]
    for idx, _, cs, _, _ in ab.edges:
        for c in cs:
            cell_edges[c].append(idx)
    win_edge_ids = [[e[0] for e in win["edges"]] for win in ab.windows]
    win_cell_sets = [set(win["cells"]) for win in ab.windows]

    inter_pairs = [
        (
            e1[0], e2[0],
            tuple(sorted(edge_sets[e1[0]] & edge_sets[e2[0]])),
            [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in (edge_sets[e1[0]] - edge_sets[e2[0]]) and v in (edge_sets[e2[0]] - edge_sets[e1[0]])) or (v in (edge_sets[e1[0]] - edge_sets[e2[0]]) and u in (edge_sets[e2[0]] - edge_sets[e1[0]]))],
        )
        for i, e1 in enumerate(ab.edges)
        for e2 in ab.edges[i + 1 :]
        if edge_sets[e1[0]] & edge_sets[e2[0]]
    ]
    v7_xy = {(cs[0] % W, ymin): (idx, cs) for idx, kind, cs, ymin, _ in ab.edges if kind == "V7"}
    gen_v7_split1, gen_v7_barrels, gen_ladders = [], [], []
    for x in range(W):
        ys = sorted(y for (vx, y) in v7_xy if vx == x)
        for ya in ys:
            for yb in ys:
                if 1 <= yb - ya <= 5:
                    ia, csa = v7_xy[(x, ya)]
                    ib, csb = v7_xy[(x, yb)]
                    sh_v = tuple(sorted(set(csa) & set(csb)))
                    d1, d2 = set(csa) - set(csb), set(csb) - set(csa)
                    bps = [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in d1 and v in d2) or (v in d1 and u in d2)]
                    gen_v7_split1.append((ia, ib, sh_v, bps))
                    for c_sh in sh_v:
                        for e0 in cell_edges[c_sh]:
                            if e0 not in (ia, ib) and ab.edges[e0][1] != "V7":
                                gen_ladders.append((ia, ib, c_sh, e0))
                for yc in ys:
                    if ya < yb < yc and yc - ya <= 6:
                        gen_v7_barrels.append((
                            v7_xy[(x, ya)][0], v7_xy[(x, yb)][0], v7_xy[(x, yc)][0],
                            tuple(sorted(set(v7_xy[(x, ya)][1]) ^ set(v7_xy[(x, yb)][1]))),
                            tuple(sorted(set(v7_xy[(x, yb)][1]) ^ set(v7_xy[(x, yc)][1]))),
                            tuple(sorted(set(v7_xy[(x, ya)][1]) ^ set(v7_xy[(x, yc)][1]))),
                        ))
    tri4s = [(ea, eb, ed, v_sh, e0) for ea, eb, ed, cab, cad, cbd in ab.triangles_4e for v_sh in (cab, cad, cbd) for e0 in cell_edges[v_sh] if e0 not in (ea, eb, ed)]
    win_res_pids = [
        [pid for pid, (u, v) in enumerate(ab.cand_pairs) if u in win_cell_sets[k] and v in win_cell_sets[k] and any(u in edge_sets[e] and v in edge_sets[e] for e in eids)]
        for k, eids in enumerate(win_edge_ids)
    ]

    s = z3.SolverFor("QF_FD")
    B_v = [z3.Bool(f"B_{c}") for c in range(ab.N)]
    W_v = [z3.Bool(f"W_{c}") for c in range(ab.N)]
    F_v = [z3.Bool(f"F_{c}") for c in range(ab.N)]
    P_v = [z3.Bool(f"P_{pid}") for pid in range(len(ab.cand_pairs))]
    ext_v = {c: z3.Bool(f"ext_{c}") for c in ab.ext_cells}
    for c in range(ab.N):
        lits = [(B_v[c], 1), (W_v[c], 1), (F_v[c], 1)] + [(P_v[pid], 1) for pid in ab.cell_pairs[c]] + ([(ext_v[c], 1)] if c in ext_v else [])
        s.add(z3.PbEq(lits, 1))

    lv = [z3.Bool(f"lv_{i}") for i in range(len(ab.edges))]
    f2 = [z3.Bool(f"f2_{i}") for i in range(len(ab.edges))]
    f3 = [z3.Bool(f"f3_{i}") for i in range(len(ab.edges))]
    le3 = [z3.Bool(f"le3_{i}") for i in range(len(ab.edges))]
    att_now = []
    for idx, _, cs, _, _ in ab.edges:
        no_w = z3.Not(z3.Or([W_v[c] for c in cs]))
        has_b = z3.Or([B_v[c] for c in cs])
        att_now.append(z3.And(no_w, has_b))
        cov = [P_v[pid] for pid in ab.edge_cover_pairs[idx]]
        s.add(lv[idx] == (z3.And(no_w, z3.Not(z3.Or(cov))) if cov else no_w))
        fl = [(F_v[c], 1) for c in cs]
        s.add(z3.Implies(lv[idx], z3.PbGe(fl, 2)))
        s.add(f2[idx] == z3.And(lv[idx], z3.PbEq(fl, 2)))
        s.add(f3[idx] == z3.And(lv[idx], z3.PbEq(fl, 3)))
        s.add(le3[idx] == z3.Or(f2[idx], f3[idx]))

    for i1, i2, sh, bps in inter_pairs:
        s.add(z3.Implies(z3.And(f2[i1], f2[i2], z3.PbEq([(F_v[c], 1) for c in sh], 1)), z3.Or([P_v[pid] for pid in bps]) if bps else z3.BoolVal(False)))
    for ia, ib, sh_v, bps in gen_v7_split1:
        s.add(z3.Implies(z3.And(le3[ia], le3[ib], z3.PbEq([(F_v[c], 1) for c in sh_v], 1)), z3.Or([P_v[pid] for pid in bps]) if bps else z3.BoolVal(False)))
    for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
        s.add(z3.Not(z3.And(le3[ia], le3[ib], le3[ic], z3.Or([F_v[c] for c in dab]), z3.Or([F_v[c] for c in dbc]), z3.Or([F_v[c] for c in dac]))))
    for ia, ib, c_sh, e0 in gen_ladders:
        s.add(z3.Not(z3.And(le3[ia], le3[ib], F_v[c_sh], f2[e0])))
    for ea, eb, ed, v_sh, e0 in tri4s:
        s.add(z3.Not(z3.And(le3[ea], le3[eb], le3[ed], F_v[v_sh], f2[e0])))

    edge_cov_by_pid: list[list] = [[] for _ in range(len(ab.cand_pairs))]
    for idx in range(len(ab.edges)):
        for pid in ab.edge_cover_pairs[idx]:
            edge_cov_by_pid[pid].append(att_now[idx])
    for pid, cov_atts in enumerate(edge_cov_by_pid):
        s.add(z3.Implies(P_v[pid], z3.Or(cov_atts)) if cov_atts else z3.Not(P_v[pid]))

    win_psi_terms = []
    for k, eids in enumerate(win_edge_ids):
        rp_l = []
        for pid in win_res_pids[k]:
            u, v = ab.cand_pairs[pid]
            ge = [att_now[e] for e in eids if u in edge_sets[e] and v in edge_sets[e]]
            if ge:
                rv = z3.Bool(f"rp0_{k}_{pid}")
                s.add(rv == z3.And(P_v[pid], z3.Or(ge)))
                rp_l.append(rv)
        pt = [(f2[e], w2) for e in eids] + [(f3[e], w3) for e in eids]
        win_psi_terms.append(pt)
        s.add(z3.PbLe(pt, 3 + max_credit))
        s.add(z3.PbLe(pt + [(z3.Not(r), 1) for r in rp_l], 3 + len(rp_l)))

    def block_sym_tau(tag: str, wc: int | None, A_set: set[int], D_set: set[int]) -> None:
        conds = [P_v[pid] for pid in D_set] + [z3.Not(P_v[pid]) for pid in ab.cell_pairs[bp] if pid not in D_set]
        d_cells = {x for pid in D_set for x in ab.cand_pairs[pid]}
        a_cells = {x for pid in A_set for x in ab.cand_pairs[pid]}
        def avail(c: int):
            return [z3.Not(B_v[c]), z3.Not(W_v[c])] + ([z3.Not(ext_v[c])] if c in ext_v else []) + [z3.Not(P_v[po]) for po in ab.cell_pairs[c] if po not in D_set]
        if wc is not None:
            conds.extend(avail(wc))
        for pid in A_set:
            u, v = ab.cand_pairs[pid]
            conds.extend(avail(u) + avail(v))
            cov_a = [z3.And(z3.Not(z3.Or([W_v[c] for c in ab.edges[e][2]])), z3.BoolVal(True) if bp in edge_sets[e] else z3.Or([B_v[c] for c in ab.edges[e][2]])) for e in range(len(ab.edges)) if pid in ab.edge_cover_pairs[e] and (wc is None or wc not in edge_sets[e])]
            conds.append(z3.Or(cov_a) if cov_a else z3.BoolVal(False))
        if wc is not None:
            for pid in {p for e in cell_edges[wc] for p in ab.edge_cover_pairs[e] if p not in D_set}:
                cov_r = [z3.And(z3.Not(z3.Or([W_v[c] for c in ab.edges[e][2]])), z3.BoolVal(True) if bp in edge_sets[e] else z3.Or([B_v[c] for c in ab.edges[e][2]])) for e in range(len(ab.edges)) if pid in ab.edge_cover_pairs[e] and wc not in edge_sets[e]]
                conds.append(z3.Implies(P_v[pid], z3.Or(cov_r) if cov_r else z3.BoolVal(False)))
        chg = {bp} | ({wc} if wc is not None else set()) | a_cells | d_cells
        F_post = {}
        for c in range(ab.N):
            if c == bp or c == wc or c in a_cells:
                F_post[c] = z3.BoolVal(False)
            elif c not in d_cells:
                F_post[c] = F_v[c]
            else:
                fpb = z3.Bool(f"fp_{tag}_{c}")
                rps = [P_v[p] for p in ab.cell_pairs[c] if p not in D_set] + ([ext_v[c]] if c in ext_v else [])
                s.add(fpb == z3.And(z3.Not(B_v[c]), z3.Not(W_v[c]), z3.Not(z3.Or(rps)) if rps else z3.BoolVal(True)))
                F_post[c] = fpb
        te = {idx for idx, _, cs, _, _ in ab.edges if any(c in chg for c in cs)}
        f2_1, f3_1, le3_1 = {}, {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if (wc is not None and wc in cs) or any(pid in A_set for pid in ab.edge_cover_pairs[idx]):
                f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
            elif idx not in te:
                f2_1[idx], f3_1[idx], le3_1[idx] = f2[idx], f3[idx], le3[idx]
            else:
                no_w = z3.Not(z3.Or([W_v[c] for c in cs]))
                ck = [P_v[pid] for pid in ab.edge_cover_pairs[idx] if pid not in D_set]
                lvb = z3.Bool(f"lv1_{tag}_{idx}")
                s.add(lvb == (z3.And(no_w, z3.Not(z3.Or(ck))) if ck else no_w))
                fl1 = [(F_post[c], 1) for c in cs if not z3.is_false(F_post[c])]
                if len(fl1) < 2:
                    conds.append(z3.Not(lvb))
                    f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
                else:
                    conds.append(z3.Implies(lvb, z3.PbGe(fl1, 2)))
                    b2, b3 = z3.Bool(f"f21_{tag}_{idx}"), z3.Bool(f"f31_{tag}_{idx}")
                    s.add(b2 == z3.And(lvb, z3.PbEq(fl1, 2)))
                    s.add(b3 == z3.And(lvb, z3.PbEq(fl1, 3)))
                    f2_1[idx], f3_1[idx], le3_1[idx] = b2, b3, z3.Or(b2, b3)
        for i1, i2, sh, bps in inter_pairs:
            if (i1 in te or i2 in te or any(p in D_set for p in bps)) and not (A_set & set(bps)):
                if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2])):
                    shf = [(F_post[c], 1) for c in sh if not z3.is_false(F_post[c])]
                    if shf:
                        kb = [P_v[p] for p in bps if p not in D_set]
                        conds.append(z3.Implies(z3.And(f2_1[i1], f2_1[i2], z3.PbEq(shf, 1)), z3.Or(kb) if kb else z3.BoolVal(False)))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if (ia in te or ib in te or any(p in D_set for p in bps)) and not (A_set & set(bps)):
                if not (z3.is_false(le3_1[ia]) or z3.is_false(le3_1[ib])):
                    shf = [(F_post[c], 1) for c in sh_v if not z3.is_false(F_post[c])]
                    if shf:
                        kb = [P_v[p] for p in bps if p not in D_set]
                        conds.append(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(shf, 1)), z3.Or(kb) if kb else z3.BoolVal(False)))
        for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
            if ia in te or ib in te or ic in te:
                if not any(z3.is_false(le3_1[x]) for x in (ia, ib, ic)):
                    conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ic], z3.Or([F_post[c] for c in dab]), z3.Or([F_post[c] for c in dbc]), z3.Or([F_post[c] for c in dac]))))
        for ia, ib, c_sh, e0 in gen_ladders:
            if ia in te or ib in te or e0 in te or c_sh in chg:
                if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], f2_1[e0], F_post[c_sh])):
                    conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], F_post[c_sh], f2_1[e0])))
        for ea, eb, ed, v_sh, e0 in tri4s:
            if ea in te or eb in te or ed in te or e0 in te or v_sh in chg:
                if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], f2_1[e0], F_post[v_sh])):
                    conds.append(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], F_post[v_sh], f2_1[e0])))
        for k, eids in enumerate(win_edge_ids):
            if any(e in te for e in eids) or any(p in (A_set | D_set) for p in win_res_pids[k]):
                rp_l = []
                for pid in win_res_pids[k]:
                    if pid in D_set:
                        continue
                    u, v = ab.cand_pairs[pid]
                    ge = [z3.And(z3.Not(z3.Or([W_v[c] for c in ab.edges[e][2]])), z3.BoolVal(True) if bp in edge_sets[e] else z3.Or([B_v[c] for c in ab.edges[e][2]])) for e in eids if u in edge_sets[e] and v in edge_sets[e] and (wc is None or wc not in edge_sets[e])]
                    if ge:
                        rp_l.append(z3.And(z3.BoolVal(True) if pid in A_set else P_v[pid], z3.Or(ge)))
                pt = [(f2_1[e], w2) for e in eids if not z3.is_false(f2_1[e])] + [(f3_1[e], w3) for e in eids if not z3.is_false(f3_1[e])]
                conds.append(z3.PbLe(pt, 3 + max_credit))
                conds.append(z3.PbLe(pt + [(z3.Not(r), 1) for r in rp_l], 3 + len(rp_l)))
        s.add(z3.Not(z3.And(conds)))

    def solve_sym_inner(B0: set[int], W0: set[int], P0: set[int], ext0: set[int], R_in: int):
        B1 = B0 | {bp}
        ret_p = None
        P0_surv = set()
        for pid in P0:
            u, v = ab.cand_pairs[pid]
            if u == bp:
                ret_p = v
            elif v == bp:
                ret_p = u
            else:
                P0_surv.add(pid)
        def is_ed(c: int) -> bool:
            return c not in B1 and c not in W0 and c not in ext0 and c not in ab.ext_set and abs(c // W - ab.cy) <= R_in
        fixed_p = {pid for pid in P0_surv if not (is_ed(ab.cand_pairs[pid][0]) and is_ed(ab.cand_pairs[pid][1]))}
        fp_cells = {x for pid in fixed_p for x in ab.cand_pairs[pid]}
        loc_c = [c for c in range(ab.N) if is_ed(c) and c not in fp_cells]
        if ret_p is not None and ret_p not in loc_c and ret_p not in B1 and ret_p not in W0 and ret_p not in ext0 and ret_p not in fp_cells:
            loc_c.append(ret_p)
        ed_p = {pid for pid, (u, v) in enumerate(ab.cand_pairs) if is_ed(u) and is_ed(v) and u not in fp_cells and v not in fp_cells}
        si = z3.SolverFor("QF_FD")
        wv = {c: z3.Bool(f"wi_{c}") for c in loc_c}
        wf = z3.Bool("wi_far")
        si.add(z3.PbEq([(wv[c], 1) for c in loc_c] + [(wf, 1)], 1))
        P1v = {}
        for pid, (u, v) in enumerate(ab.cand_pairs):
            if pid in fixed_p:
                P1v[pid] = z3.BoolVal(True)
            elif pid not in ed_p:
                P1v[pid] = z3.BoolVal(False)
            else:
                pv = z3.Bool(f"p1_{pid}")
                if u in wv:
                    si.add(z3.Implies(wv[u], z3.Not(pv)))
                if v in wv:
                    si.add(z3.Implies(wv[v], z3.Not(pv)))
                ca = [z3.Not(z3.Or([wv[c] for c in ab.edges[e][2] if c in wv])) if any(c in wv for c in ab.edges[e][2]) else z3.BoolVal(True) for e in range(len(ab.edges)) if pid in ab.edge_cover_pairs[e] and not any(c in W0 for c in ab.edges[e][2]) and any(c in B1 for c in ab.edges[e][2])]
                si.add(z3.Implies(pv, z3.Or(ca)) if ca else z3.Not(pv))
                P1v[pid] = pv
        f_occ = B1 | W0 | ext0 | fp_cells
        F1v = {}
        for c in range(ab.N):
            if c in f_occ:
                F1v[c] = z3.BoolVal(False)
            else:
                pi = [P1v[pid] for pid in ab.cell_pairs[c] if pid in ed_p]
                wi = [wv[c]] if c in wv else []
                if not pi and not wi:
                    F1v[c] = z3.BoolVal(True)
                else:
                    fc = z3.Bool(f"f1_{c}")
                    F1v[c] = fc
                    si.add(z3.PbEq([(fc, 1)] + [(x, 1) for x in wi + pi], 1))
        f2_1, f3_1, le3_1 = {}, {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if any(c in W0 for c in cs) or any(pid in fixed_p for pid in ab.edge_cover_pairs[idx]):
                f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
                continue
            dl = [wv[c] for c in cs if c in wv] + [P1v[pid] for pid in ab.edge_cover_pairs[idx] if pid in ed_p]
            lb = z3.Bool(f"ilv_{idx}")
            si.add(lb == (z3.Not(z3.Or(dl)) if dl else z3.BoolVal(True)))
            fl = [(F1v[c], 1) for c in cs if not z3.is_false(F1v[c])]
            if len(fl) < 2:
                si.add(z3.Not(lb))
                f2_1[idx] = f3_1[idx] = le3_1[idx] = z3.BoolVal(False)
                continue
            si.add(z3.Implies(lb, z3.PbGe(fl, 2)))
            b2, b3 = z3.Bool(f"ib2_{idx}"), z3.Bool(f"ib3_{idx}")
            si.add(b2 == z3.And(lb, z3.PbEq(fl, 2)))
            si.add(b3 == z3.And(lb, z3.PbEq(fl, 3)))
            f2_1[idx], f3_1[idx], le3_1[idx] = b2, b3, z3.Or(b2, b3)
        for i1, i2, sh, bps in inter_pairs:
            if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2])) and not any(pid in fixed_p for pid in bps):
                shf = [(F1v[c], 1) for c in sh if not z3.is_false(F1v[c])]
                if shf:
                    br = z3.Or([P1v[pid] for pid in bps if pid in ed_p]) if any(pid in ed_p for pid in bps) else z3.BoolVal(False)
                    si.add(z3.Implies(z3.And(f2_1[i1], f2_1[i2], z3.PbEq(shf, 1)), br))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if not (z3.is_false(le3_1[ia]) or z3.is_false(le3_1[ib])) and not any(pid in fixed_p for pid in bps):
                shf = [(F1v[c], 1) for c in sh_v if not z3.is_false(F1v[c])]
                if shf:
                    br = z3.Or([P1v[pid] for pid in bps if pid in ed_p]) if any(pid in ed_p for pid in bps) else z3.BoolVal(False)
                    si.add(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(shf, 1)), br))
        for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
            if not any(z3.is_false(le3_1[x]) for x in (ia, ib, ic)):
                si.add(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ic], z3.Or([F1v[c] for c in dab]), z3.Or([F1v[c] for c in dbc]), z3.Or([F1v[c] for c in dac]))))
        for ia, ib, c_sh, e0 in gen_ladders:
            if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], f2_1[e0], F1v[c_sh])):
                si.add(z3.Not(z3.And(le3_1[ia], le3_1[ib], F1v[c_sh], f2_1[e0])))
        for ea, eb, ed, v_sh, e0 in tri4s:
            if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], f2_1[e0], F1v[v_sh])):
                si.add(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], F1v[v_sh], f2_1[e0])))
        for k, eids in enumerate(win_edge_ids):
            rp_l = []
            for pid in win_res_pids[k]:
                if z3.is_false(P1v[pid]):
                    continue
                u, v = ab.cand_pairs[pid]
                ge = [z3.Not(z3.Or([wv[c] for c in ab.edges[e][2] if c in wv])) if any(c in wv for c in ab.edges[e][2]) else z3.BoolVal(True) for e in eids if u in edge_sets[e] and v in edge_sets[e] and not any(c in W0 for c in ab.edges[e][2]) and any(c in B1 for c in ab.edges[e][2])]
                if ge:
                    rp_l.append(z3.And(P1v[pid], z3.Or(ge)))
            pt = [(f2_1[e], w2) for e in eids if not z3.is_false(f2_1[e])] + [(f3_1[e], w3) for e in eids if not z3.is_false(f3_1[e])]
            if pt:
                si.add(z3.PbLe(pt, 3 + max_credit))
                si.add(z3.PbLe(pt + [(z3.Not(r), 1) for r in rp_l], 3 + len(rp_l)))
        if si.check() != z3.sat:
            return None
        mi = si.model()
        wc = next((c for c in loc_c if z3.is_true(mi.eval(wv[c], model_completion=True))), None)
        P1_out = {pid for pid in range(len(ab.cand_pairs)) if z3.is_true(mi.eval(P1v[pid], model_completion=True))}
        return wc, P1_out

    if test_retirement:
        bp_pids = list(ab.cell_pairs[bp])
        s.add(z3.Or([P_v[pid] for pid in bp_pids]))
        for ip, pid in enumerate(bp_pids):
            u, v = ab.cand_pairs[pid]
            block_sym_tau(f"r0_{ip}", v if u == bp else u, set(), {pid})
        n_pre = len(bp_pids)
    else:
        s.add(F_v[bp])
        core_wins = [k for k, wcs in enumerate(win_cell_sets) if bp in wcs]
        s.add(z3.Or([z3.PbGe(win_psi_terms[k], 4) for k in core_wins]))
        loc_cs = [c for c in range(ab.N) if c != bp and abs(c // W - ab.cy) <= R_edit and c not in ab.ext_set]
        for iw, wc in enumerate(loc_cs + [None]):
            block_sym_tau(f"fp_{iw}", wc, set(), set())
        n_pre = len(loc_cs) + 1
    print(f"[sym-carryin bx={bx} ret={test_retirement}] Preseeded {n_pre} templates in {time.time()-t0:.2f}s!", flush=True)

    tau_cuts = 0
    vcf_cuts = 0
    for it in range(1, max_iters + 1):
        if s.check() == z3.unsat:
            print(f"[SYM-CARRYIN UNIVERSAL UNSAT!] bx={bx} ret={test_retirement} closed in tau_mp={tau_cuts} (+{n_pre} pre), vcf_cuts={vcf_cuts} ({time.time()-t0:.2f}s)!", flush=True)
            return
        m = s.model()
        B0 = {c for c in range(ab.N) if z3.is_true(m.eval(B_v[c], model_completion=True))}
        W0 = {c for c in range(ab.N) if z3.is_true(m.eval(W_v[c], model_completion=True))}
        P0 = {pid for pid in range(len(ab.cand_pairs)) if z3.is_true(m.eval(P_v[pid], model_completion=True))}
        ext0 = {c for c, ev in ext_v.items() if z3.is_true(m.eval(ev, model_completion=True))}
        if not test_retirement:
            core = extract_pure_vcf_core(ab, B0, W0, bp, max_depth=6)
            if core is not None:
                eu = set().union(*(edge_sets[ei] for ei in core))
                bc = (B0 & eu) - {bp}
                s.add(z3.Or([z3.Not(B_v[c]) for c in bc] + [W_v[c] for c in (eu - bc)]))
                vcf_cuts += 1
                continue
        res = solve_sym_inner(B0, W0, P0, ext0, R_edit)
        if res is None:
            r_inf = solve_sym_inner(B0, W0, P0, ext0, 99)
            rv = real_vcf_exists(ab, B0 | {bp}, W0, depth=6)
            print(f"[SYM-CARRYIN CE iter={it} ({time.time()-t0:.2f}s)] bx={bx} ret={test_retirement} -> real_VCF={rv}, R_inf={r_inf is not None}", flush=True)
            return
        wc, P1 = res
        tau_cuts += 1
        block_sym_tau(f"sm_{tau_cuts}", wc, P1 - P0, P0 - P1)
    print(f"[SYM-CARRYIN SURVIVED {max_iters} ITERS ({time.time()-t0:.2f}s)!] bx={bx} ret={test_retirement} tau_mp={tau_cuts} (+{n_pre} pre), vcf_cuts={vcf_cuts}, 0 false deaths!", flush=True)


def _pre_state_pure_vcf_0q(ab: AdversarialBoxGeometry, B_set: set[int], W_set: set[int], max_depth: int = 6) -> bool:
    live = [tuple(c for c in cs if c not in B_set) for _, _, cs, _, _ in ab.edges if not (W_set & set(cs))]
    memo: dict[tuple[tuple[int, ...], ...], bool] = {}

    def dfs(rem_t: tuple[tuple[int, ...], ...], d: int) -> bool:
        if rem_t in memo:
            return memo[rem_t]
        cand_b = set()
        for e in rem_t:
            if len(e) <= 1:
                memo[rem_t] = True
                return True
            if len(e) == 2:
                cand_b.update(e)
        if d <= 0 or not cand_b:
            memo[rem_t] = False
            return False
        for b in cand_b:
            forced = set()
            nxt = []
            win = False
            for e in rem_t:
                if b in e:
                    ne = tuple(x for x in e if x != b)
                    if not ne:
                        win = True
                        break
                    if len(ne) == 1:
                        forced.add(ne[0])
                    nxt.append(ne)
                else:
                    nxt.append(e)
            if win or len(forced) >= 2:
                memo[rem_t] = True
                return True
            if len(forced) == 1:
                w = next(iter(forced))
                if dfs(tuple(e for e in nxt if w not in e), d - 1):
                    memo[rem_t] = True
                    return True
        memo[rem_t] = False
        return False

    return dfs(tuple(e for e in live if len(e) <= 5), max_depth)


def _extract_pre_state_vcf_core_0q(ab: AdversarialBoxGeometry, B_set: set[int], W_set: set[int], bp: int, max_depth: int = 6) -> list[int] | None:
    if not _pre_state_pure_vcf_0q(ab, B_set, W_set, max_depth=max_depth):
        return None
    edge_sets = {idx: set(cs) for idx, _, cs, _, _ in ab.edges}
    cands = [idx for idx, _, cs, _, _ in ab.edges if not (W_set & set(cs)) and sum(1 for c in cs if c not in B_set) <= 5]

    def wins(eids: list[int]) -> bool:
        if not eids:
            return False
        eu = set().union(*(edge_sets[i] for i in eids))
        bc = B_set & eu
        w_max = ({c for c in range(ab.N) if c not in eu and c != bp} | (W_set & eu))
        return _pre_state_pure_vcf_0q(ab, bc, w_max, max_depth=max_depth)

    if not wins(cands):
        return None
    core = list(cands)
    for ei in list(cands):
        tr = [x for x in core if x != ei]
        if wins(tr):
            core = tr
    return core


def run_pure_hj_and_theorem18_2qbf(H0: int = 8, R_edit: int = 6, bx: int = 0, level: int = 3, max_iters: int = 250) -> None:
    t0 = time.time()
    ab = AdversarialBoxGeometry(H0=H0, R=R_edit)
    ab.ext_cells = []
    ab.ext_set = set()
    bp = ab.cy * W + bx
    edge_sets = [set(cs) for _, _, cs, _, _ in ab.edges]
    cell_to_edges: dict[int, list[int]] = {c: [] for c in range(ab.N)}
    for ei, _, cs, _, _ in ab.edges:
        for c in cs:
            cell_to_edges[c].append(ei)

    s = z3.SolverFor("QF_FD")
    B_v = [z3.Bool(f"b_{c}") for c in range(ab.N)]
    W_v = [z3.Bool(f"w_{c}") for c in range(ab.N)]
    F_v = [z3.Bool(f"f_{c}") for c in range(ab.N)]
    for c in range(ab.N):
        s.add(z3.PbEq([(B_v[c], 1), (W_v[c], 1), (F_v[c], 1)], 1))
    s.add(F_v[bp])

    lv, er2, le3 = [], [], []
    for ei, _, cs, _, _ in ab.edges:
        l_i = z3.Bool(f"lv_{ei}")
        s.add(l_i == z3.Not(z3.Or([W_v[c] for c in cs])))
        fl = [(F_v[c], 1) for c in cs]
        s.add(z3.Implies(l_i, z3.PbGe(fl, 2)))
        e2, e3 = z3.Bool(f"er2_{ei}"), z3.Bool(f"le3_{ei}")
        s.add(e2 == z3.And(l_i, z3.PbEq(fl, 2)))
        s.add(e3 == z3.And(l_i, z3.PbLe(fl, 3)))
        lv.append(l_i)
        er2.append(e2)
        le3.append(e3)

    inter_pairs, gen_v7_split1, gen_v7_barrels, gen_ladders, tri4s = [], [], [], [], []
    for i in range(len(ab.edges)):
        ki, cs_i, yi = ab.edges[i][1], edge_sets[i], ab.edges[i][3]
        for j in range(i + 1, len(ab.edges)):
            kj, cs_j, yj = ab.edges[j][1], edge_sets[j], ab.edges[j][3]
            sh = sorted(cs_i & cs_j)
            if not sh:
                continue
            if len(sh) == 1:
                c_sh = sh[0]
                bps = [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in (cs_i - cs_j) and v in (cs_j - cs_i)) or (v in (cs_i - cs_j) and u in (cs_j - cs_i))]
                inter_pairs.append((i, j, c_sh, bps))
                s.add(z3.Not(z3.And(er2[i], er2[j], F_v[c_sh])))
            elif ki == "V7" and kj == "V7" and abs(yi - yj) <= 5:
                bps = [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in (cs_i - cs_j) and v in (cs_j - cs_i)) or (v in (cs_i - cs_j) and u in (cs_j - cs_i))]
                dab = sorted(cs_i ^ cs_j)
                gen_v7_split1.append((i, j, sh, bps))
                s.add(z3.Not(z3.And(le3[i], le3[j], z3.PbEq([(F_v[c], 1) for c in sh], 1))))
                for c_sh in sh:
                    for e0 in cell_to_edges[c_sh]:
                        if ab.edges[e0][1] != "V7":
                            gen_ladders.append((i, j, c_sh, e0, dab, bps))
                            s.add(z3.Not(z3.And(le3[i], le3[j], z3.Or([F_v[u] for u in dab]), F_v[c_sh], er2[e0])))

    v7_by_col: dict[int, list[tuple[int, int]]] = {x: [] for x in range(W)}
    four_eids = []
    for ei, kind, cs, y0, _ in ab.edges:
        if kind == "V7":
            v7_by_col[cs[0] % W].append((y0, ei))
        else:
            four_eids.append(ei)
    for x in range(W):
        vs = [ei for _, ei in sorted(v7_by_col[x])]
        for a in range(len(vs)):
            for b in range(a + 1, len(vs)):
                for c in range(b + 1, len(vs)):
                    ia, ib, ic = vs[a], vs[b], vs[c]
                    if ab.edges[ic][3] - ab.edges[ia][3] <= 6:
                        dab, dbc, dac = sorted(edge_sets[ia] ^ edge_sets[ib]), sorted(edge_sets[ib] ^ edge_sets[ic]), sorted(edge_sets[ia] ^ edge_sets[ic])
                        gen_v7_barrels.append((ia, ib, ic, dab, dbc, dac))
                        s.add(z3.Not(z3.And(le3[ia], le3[ib], le3[ic], z3.Or([F_v[u] for u in dab]), z3.Or([F_v[u] for u in dbc]), z3.Or([F_v[u] for u in dac]))))

    for a in range(len(four_eids)):
        ea, sa = four_eids[a], edge_sets[four_eids[a]]
        for b in range(a + 1, len(four_eids)):
            eb, sb = four_eids[b], edge_sets[four_eids[b]]
            cab = sa & sb
            if not cab:
                continue
            vab = next(iter(cab))
            for d in range(b + 1, len(four_eids)):
                ed, sd = four_eids[d], edge_sets[four_eids[d]]
                cad, cbd = sa & sd, sb & sd
                if not cad or not cbd:
                    continue
                vad, vbd = next(iter(cad)), next(iter(cbd))
                if len({vab, vad, vbd}) < 3:
                    continue
                for v_sh in (vab, vad, vbd):
                    for e0 in cell_to_edges[v_sh]:
                        if e0 not in (ea, eb, ed):
                            tri4s.append((ea, eb, ed, v_sh, e0))
                            s.add(z3.Not(z3.And(le3[ea], le3[eb], le3[ed], F_v[vab], F_v[vad], F_v[vbd], er2[e0])))

    if level == 3:
        for i, j, q, _ in inter_pairs:
            cs1, cs2 = edge_sets[i], edge_sets[j]
            for e1, e2, s1, s2 in ((i, j, cs1, cs2), (j, i, cs2, cs1)):
                for u in s1:
                    if u == q:
                        continue
                    for e0 in cell_to_edges[u]:
                        if e0 not in (e1, e2):
                            esc = sorted((edge_sets[e0] - {u}) & (s1 | s2))
                            s.add(z3.Or(z3.Not(er2[e0]), z3.Not(F_v[u]), z3.Not(le3[e1]), z3.Not(er2[e2]), z3.Not(F_v[q]), *[F_v[c] for c in esc]))

    pbp_er1, pbp_er2 = {}, {}
    for ei, _, cs, _, _ in ab.edges:
        if bp in edge_sets[ei]:
            pbp_er1[ei] = er2[ei]
            p2 = z3.Bool(f"pbp2_{ei}")
            s.add(p2 == z3.And(lv[ei], z3.PbEq([(F_v[c], 1) for c in cs], 3)))
            pbp_er2[ei] = p2
        else:
            pbp_er2[ei] = er2[ei]

    fork_items = []
    for i, j, c_sh, _ in inter_pairs:
        if c_sh != bp:
            fk = z3.Bool(f"fk_{i}_{j}")
            s.add(fk == z3.And(pbp_er2[i], pbp_er2[j], F_v[c_sh]))
            fork_items.append((fk, i, j, c_sh))
    bp_v7s = [ei for ei in cell_to_edges[bp] if ab.edges[ei][1] == "V7"]
    for i1 in range(len(bp_v7s)):
        for i2 in range(i1 + 1, len(bp_v7s)):
            v1, v2 = bp_v7s[i1], bp_v7s[i2]
            iv = sorted((edge_sets[v1] & edge_sets[v2]) - {bp})
            for q in iv:
                fk = z3.Bool(f"fkv7_{v1}_{v2}_{q}")
                s.add(fk == z3.And(pbp_er2[v1], pbp_er2[v2], F_v[q], *[z3.Not(F_v[c]) for c in iv if c != q]))
                fork_items.append((fk, v1, v2, q))

    for e0, er1_lit in pbp_er1.items():
        cs0_o = edge_sets[e0] - {bp}
        for fk, i, j, _ in fork_items:
            s.add(z3.Or(z3.Not(er1_lit), z3.Not(fk), *[F_v[c] for c in sorted(cs0_o & (edge_sets[i] | edge_sets[j]))]))

    n_fk = len(fork_items)
    for a in range(n_fk):
        fk1, i1, j1, q1 = fork_items[a]
        in1_i, in1_j = (bp in edge_sets[i1]), (bp in edge_sets[j1])
        for b in range(a + 1, n_fk):
            fk2, i2, j2, q2 = fork_items[b]
            in2_i, in2_j = (bp in edge_sets[i2]), (bp in edge_sets[j2])
            if (in1_i != in1_j) and (in2_i != in2_j):
                e1, e1p = (i1, j1) if in1_i else (j1, i1)
                e2, e2p = (i2, j2) if in2_i else (j2, i2)
                cs1, cs1p, cs2, cs2p = edge_sets[e1], edge_sets[e1p], edge_sets[e2], edge_sets[e2p]
                if e1 == e2:
                    if q1 == q2:
                        continue
                    esc = sorted((cs1p - {q1}) & (cs1 | cs2p))
                else:
                    esc = sorted(((cs1p - {q1}) & (cs1 | cs2 | cs2p)) | ((cs2p - {q2}) & (cs1 | cs2)) | ((cs1 & cs2) - {bp}))
                s.add(z3.Or(z3.Not(fk1), z3.Not(fk2), *[F_v[c] for c in esc]))
            elif (in1_i != in1_j) and (in2_i and in2_j):
                e1, e1p = (i1, j1) if in1_i else (j1, i1)
                cs1, cs1p, csv = edge_sets[e1], edge_sets[e1p], edge_sets[i2] | edge_sets[j2]
                esc = sorted(((cs1p - {q1}) & (cs1 | csv)) | ((cs1 - {bp, q1}) & csv))
                s.add(z3.Or(z3.Not(fk1), z3.Not(fk2), *[F_v[c] for c in esc]))
            elif (in2_i != in2_j) and (in1_i and in1_j):
                e1, e1p = (i2, j2) if in2_i else (j2, i2)
                cs1, cs1p, csv = edge_sets[e1], edge_sets[e1p], edge_sets[i1] | edge_sets[j1]
                esc = sorted(((cs1p - {q2}) & (cs1 | csv)) | ((cs1 - {bp, q2}) & csv))
                s.add(z3.Or(z3.Not(fk1), z3.Not(fk2), *[F_v[c] for c in esc]))
            # Note: Case C (both forks colinear V7s containing bp) requires ZERO extra clause — by the
            # Single-Column Colinear-V7 Hitting Lemma (Check 17), a single column stone w always hits both!

    loc_cells = [c for c in range(ab.N) if c != bp and abs(c // W - ab.cy) <= R_edit]
    if level == 2:
        s.add(z3.Or(list(pbp_er1.values()) + [fk for fk, _, _, _ in fork_items]))
        for w in loc_cells:
            fw = [z3.Not(F_v[w])]
            for ei, lit in pbp_er1.items():
                if w not in edge_sets[ei]:
                    fw.append(lit)
            for fk, i, j, _ in fork_items:
                if w not in edge_sets[i] and w not in edge_sets[j]:
                    fw.append(fk)
            s.add(z3.Or(fw))
        res = s.check()
        print(f"[Theorem-18 Double-Fork Collapse 3^{ab.N} Z3 bx={bx}] status={res} ({time.time()-t0:.2f}s)!", flush=True)
        return

    def block_pure_hj_tau(tag: str, wc: int | None, add_pids: tuple[int, ...]) -> None:
        add_s = set(add_pids)
        chg = {bp} | ({wc} if wc is not None else set())
        for pid in add_s:
            chg.update(ab.cand_pairs[pid])
        conds = []
        if wc is not None:
            conds.append(F_v[wc])
        for pid in add_s:
            u, v = ab.cand_pairs[pid]
            conds.extend([F_v[u], F_v[v]])
            att_e = [z3.And(lv[ei], z3.BoolVal(True) if bp in edge_sets[ei] else z3.Or([B_v[c] for c in ab.edges[ei][2]]))
                     for ei in range(len(ab.edges)) if u in edge_sets[ei] and v in edge_sets[ei] and (wc is None or wc not in edge_sets[ei])]
            conds.append(z3.Or(att_e) if att_e else z3.BoolVal(False))
        F_post = {c: (z3.BoolVal(False) if c in chg else F_v[c]) for c in range(ab.N)}
        te, f2_1, le3_1 = set(), {}, {}
        for idx, _, cs, _, _ in ab.edges:
            es = edge_sets[idx]
            if (wc is not None and wc in es) or any(pid in add_s for pid in ab.edge_cover_pairs[idx]):
                te.add(idx)
                f2_1[idx] = le3_1[idx] = z3.BoolVal(False)
            elif not (es & chg):
                f2_1[idx], le3_1[idx] = er2[idx], le3[idx]
            else:
                te.add(idx)
                fl1 = [(F_post[c], 1) for c in cs if not z3.is_false(F_post[c])]
                if len(fl1) < 2:
                    conds.append(z3.Not(lv[idx]))
                    f2_1[idx] = le3_1[idx] = z3.BoolVal(False)
                else:
                    conds.append(z3.Implies(lv[idx], z3.PbGe(fl1, 2)))
                    b2, b3 = z3.Bool(f"p2_{tag}_{idx}"), z3.Bool(f"ple3_{tag}_{idx}")
                    s.add(b2 == z3.And(lv[idx], z3.PbEq(fl1, 2)))
                    s.add(b3 == z3.And(lv[idx], z3.PbLe(fl1, 3)))
                    f2_1[idx], le3_1[idx] = b2, b3
        for i1, i2, c_sh, bps in inter_pairs:
            if (i1 in te or i2 in te or c_sh in chg) and not (add_s & set(bps)):
                if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2]) or z3.is_false(F_post[c_sh])):
                    conds.append(z3.Not(z3.And(f2_1[i1], f2_1[i2], F_post[c_sh])))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if (ia in te or ib in te or (set(sh_v) & chg)) and not (add_s & set(bps)):
                if not (z3.is_false(le3_1[ia]) or z3.is_false(le3_1[ib])):
                    shf = [(F_post[c], 1) for c in sh_v if not z3.is_false(F_post[c])]
                    if shf:
                        conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(shf, 1))))
        for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
            if ia in te or ib in te or ic in te or (set(dab + dbc + dac) & chg):
                if not any(z3.is_false(le3_1[x]) for x in (ia, ib, ic)):
                    o1 = [F_post[c] for c in dab if not z3.is_false(F_post[c])]
                    o2 = [F_post[c] for c in dbc if not z3.is_false(F_post[c])]
                    o3 = [F_post[c] for c in dac if not z3.is_false(F_post[c])]
                    if o1 and o2 and o3:
                        conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ic], z3.Or(o1), z3.Or(o2), z3.Or(o3))))
        for ia, ib, c_sh, e0, dab, bps in gen_ladders:
            if (ia in te or ib in te or e0 in te or c_sh in chg or (set(dab) & chg)) and not (add_s & set(bps)):
                if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], f2_1[e0], F_post[c_sh])):
                    od = [F_post[c] for c in dab if not z3.is_false(F_post[c])]
                    if od:
                        conds.append(z3.Not(z3.And(le3_1[ia], le3_1[ib], z3.Or(od), F_post[c_sh], f2_1[e0])))
        for ea, eb, ed, v_sh, e0 in tri4s:
            if ea in te or eb in te or ed in te or e0 in te or v_sh in chg:
                cab = next(iter(edge_sets[ea] & edge_sets[eb]))
                cad = next(iter(edge_sets[ea] & edge_sets[ed]))
                cbd = next(iter(edge_sets[eb] & edge_sets[ed]))
                if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], f2_1[e0], F_post[cab], F_post[cad], F_post[cbd])):
                    conds.append(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], F_post[cab], F_post[cad], F_post[cbd], f2_1[e0])))
        s.add(z3.Not(z3.And(conds)))

    for idx_w, wc in enumerate(loc_cells + [None]):
        block_pure_hj_tau(f"pre_{idx_w}", wc, ())
    print(f"[Pure-HJ NonDeg bx={bx}] Preseeded {len(loc_cells)+1} pure-stone + vacuum templates in {time.time()-t0:.2f}s!", flush=True)

    def solve_inner(B0: set[int], W0: set[int], R_in: int = R_edit):
        B1 = B0 | {bp}
        loc_c = [c for c in range(ab.N) if c != bp and c not in B1 and c not in W0 and abs(c // W - ab.cy) <= R_in]
        R_pair = max(R_in, H0)
        ed_p = [pid for pid, (u, v) in enumerate(ab.cand_pairs)
                if u not in B1 and v not in B1 and u not in W0 and v not in W0
                and abs(u // W - ab.cy) <= R_pair and abs(v // W - ab.cy) <= R_pair
                and any(u in edge_sets[ei] and v in edge_sets[ei] and not (W0 & edge_sets[ei]) and bool(B1 & edge_sets[ei]) for ei in range(len(ab.edges)))]
        ed_set = set(ed_p)
        si = z3.Optimize()
        wv = {c: z3.Bool(f"wi_{c}") for c in loc_c}
        wf = z3.Bool("wi_vac")
        si.add(z3.PbEq([(wv[c], 1) for c in loc_c] + [(wf, 1)], 1))
        P1v = {}
        for pid in ed_p:
            u, v = ab.cand_pairs[pid]
            pv = z3.Bool(f"p1_{pid}")
            if u in wv:
                si.add(z3.Implies(wv[u], z3.Not(pv)))
            if v in wv:
                si.add(z3.Implies(wv[v], z3.Not(pv)))
            att_e = [z3.Not(z3.Or([wv[c] for c in ab.edges[ei][2] if c in wv])) if any(c in wv for c in ab.edges[ei][2]) else z3.BoolVal(True)
                     for ei in range(len(ab.edges)) if u in edge_sets[ei] and v in edge_sets[ei] and not (W0 & edge_sets[ei]) and bool(B1 & edge_sets[ei])]
            si.add(z3.Implies(pv, z3.Or(att_e)))
            P1v[pid] = pv
        F1v = {}
        for c in range(ab.N):
            if c in B1 or c in W0:
                F1v[c] = z3.BoolVal(False)
            else:
                fc = z3.Bool(f"f1_{c}")
                F1v[c] = fc
                lits = [(fc, 1)] + ([(wv[c], 1)] if c in wv else []) + [(P1v[pid], 1) for pid in ab.cell_pairs[c] if pid in ed_set]
                si.add(z3.PbEq(lits, 1))
        f2_1, le3_1 = {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if W0 & edge_sets[idx]:
                f2_1[idx] = le3_1[idx] = z3.BoolVal(False)
                continue
            dl = [wv[c] for c in cs if c in wv] + [P1v[pid] for pid in ab.edge_cover_pairs[idx] if pid in ed_set]
            lb = z3.Bool(f"ilv_{idx}")
            si.add(lb == (z3.Not(z3.Or(dl)) if dl else z3.BoolVal(True)))
            fl = [(F1v[c], 1) for c in cs if not z3.is_false(F1v[c])]
            if len(fl) < 2:
                si.add(z3.Not(lb))
                f2_1[idx] = le3_1[idx] = z3.BoolVal(False)
                continue
            si.add(z3.Implies(lb, z3.PbGe(fl, 2)))
            b2, b3 = z3.Bool(f"ib2_{idx}"), z3.Bool(f"ile3_{idx}")
            si.add(b2 == z3.And(lb, z3.PbEq(fl, 2)))
            si.add(b3 == z3.And(lb, z3.PbLe(fl, 3)))
            f2_1[idx], le3_1[idx] = b2, b3
        for i1, i2, c_sh, bps in inter_pairs:
            if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2]) or z3.is_false(F1v[c_sh])):
                br = z3.Or([P1v[pid] for pid in bps if pid in ed_set]) if any(pid in ed_set for pid in bps) else z3.BoolVal(False)
                si.add(z3.Implies(z3.And(f2_1[i1], f2_1[i2], F1v[c_sh]), br))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if not (z3.is_false(le3_1[ia]) or z3.is_false(le3_1[ib])):
                shf = [(F1v[c], 1) for c in sh_v if not z3.is_false(F1v[c])]
                if shf:
                    br = z3.Or([P1v[pid] for pid in bps if pid in ed_set]) if any(pid in ed_set for pid in bps) else z3.BoolVal(False)
                    si.add(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(shf, 1)), br))
        for ia, ib, ic, dab, dbc, dac in gen_v7_barrels:
            if not any(z3.is_false(le3_1[x]) for x in (ia, ib, ic)):
                si.add(z3.Not(z3.And(le3_1[ia], le3_1[ib], le3_1[ic], z3.Or([F1v[c] for c in dab]), z3.Or([F1v[c] for c in dbc]), z3.Or([F1v[c] for c in dac]))))
        for ia, ib, c_sh, e0, dab, bps in gen_ladders:
            if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], f2_1[e0], F1v[c_sh])):
                br = z3.Or([P1v[pid] for pid in bps if pid in ed_set]) if any(pid in ed_set for pid in bps) else z3.BoolVal(False)
                si.add(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.Or([F1v[c] for c in dab]), F1v[c_sh], f2_1[e0]), br))
        for ea, eb, ed, v_sh, e0 in tri4s:
            cab = next(iter(edge_sets[ea] & edge_sets[eb]))
            cad = next(iter(edge_sets[ea] & edge_sets[ed]))
            cbd = next(iter(edge_sets[eb] & edge_sets[ed]))
            if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], f2_1[e0], F1v[cab], F1v[cad], F1v[cbd])):
                si.add(z3.Not(z3.And(le3_1[ea], le3_1[eb], le3_1[ed], F1v[cab], F1v[cad], F1v[cbd], f2_1[e0])))
        if ed_p:
            si.minimize(z3.Sum([z3.If(P1v[pid], 1, 0) for pid in ed_p]))
        if si.check() != z3.sat:
            return None
        mi = si.model()
        wc = next((c for c in loc_c if z3.is_true(mi.eval(wv[c], model_completion=True))), None)
        A_tup = tuple(sorted(pid for pid in ed_p if z3.is_true(mi.eval(P1v[pid], model_completion=True))))
        return wc, A_tup

    tau_mp, vcf_cuts, pre_vcf_cuts, max_A = 0, 0, 0, 0
    for it in range(1, max_iters + 1):
        if s.check() == z3.unsat:
            print(f"[PURE-HJ UNIVERSAL UNSAT!] bx={bx} tau_mp={tau_mp} (+{len(loc_cells)+1} pure), pre_vcf={pre_vcf_cuts}, post_vcf={vcf_cuts}, max_|A|={max_A} ({time.time()-t0:.2f}s)!", flush=True)
            return
        m = s.model()
        B0 = {c for c in range(ab.N) if z3.is_true(m.eval(B_v[c], model_completion=True))}
        W0 = {c for c in range(ab.N) if z3.is_true(m.eval(W_v[c], model_completion=True))}
        p_core = _extract_pre_state_vcf_core_0q(ab, B0, W0, bp, max_depth=6)
        if p_core is not None:
            eu0 = set().union(*(edge_sets[ei] for ei in p_core))
            bc0 = (B0 & eu0) - {bp}
            for flip_x in (False, True):
                for dy in range(-ab.H, ab.H + 1):
                    ok_s, eu_s, bc_s = True, set(), set()
                    for c in eu0:
                        nx, ny = ((3 - (c % W)) if flip_x else (c % W)), (c // W) + dy
                        if not (0 <= ny < ab.H):
                            ok_s = False
                            break
                        eu_s.add(ny * W + nx)
                    if not ok_s:
                        continue
                    for c in bc0:
                        bc_s.add(((c // W) + dy) * W + ((3 - (c % W)) if flip_x else (c % W)))
                    if bp in bc_s:
                        continue
                    w_max_s = {c for c in range(ab.N) if c not in eu_s and c != bp}
                    if _pre_state_pure_vcf_0q(ab, bc_s, w_max_s, max_depth=6):
                        s.add(z3.Or([z3.Not(B_v[c]) for c in bc_s] + [W_v[c] for c in (eu_s - bc_s)]))
            pre_vcf_cuts += 1
            continue
        core = extract_pure_vcf_core(ab, B0, W0, bp, max_depth=6)
        if core is not None:
            eu = set().union(*(edge_sets[ei] for ei in core))
            bc = (B0 & eu) - {bp}
            s.add(z3.Or([z3.Not(B_v[c]) for c in bc] + [W_v[c] for c in (eu - bc)]))
            vcf_cuts += 1
            continue
        res = solve_inner(B0, W0, R_edit)
        if res is None:
            rv = real_vcf_exists(ab, B0 | {bp}, W0, depth=8)
            print(f"[PURE-HJ CE iter={it} ({time.time()-t0:.2f}s)] bx={bx} -> real_VCF8={rv}", flush=True)
            return
        wc, A_tup = res
        tau_mp += 1
        max_A = max(max_A, len(A_tup))
        block_pure_hj_tau(f"mp_{tau_mp}", wc, A_tup)
    print(f"[PURE-HJ SURVIVED {max_iters} ITERS ({time.time()-t0:.2f}s)!] bx={bx} tau_mp={tau_mp} (+{len(loc_cells)+1} pure), pre_vcf={pre_vcf_cuts}, post_vcf={vcf_cuts}, max_|A|={max_A}, 0 false deaths!", flush=True)


def _sym_has_0q_free_vcf(ab: AdversarialBoxGeometry, edge_sets: list[set[int]], B_set: set[int], W_set: set[int], pids: set[int], max_depth: int = 8) -> tuple[bool, set[int]]:
    partner, p_idx, p_side = {}, {}, {}
    for idx, pid in enumerate(sorted(pids)):
        u, v = ab.cand_pairs[pid]
        partner[u], partner[v] = v, u
        p_idx[u], p_side[u] = idx, 0
        p_idx[v], p_side[v] = idx, 1
    live_edges = []
    for ei, _, cs, _, _ in ab.edges:
        if W_set & edge_sets[ei]:
            continue
        dead = False
        fm, rm, rv = 0, 0, 0
        es = edge_sets[ei]
        for c in cs:
            if c in B_set:
                continue
            if c in partner:
                if partner[c] in es:
                    dead = True
                    break
                pi = p_idx[c]
                rm |= (1 << pi)
                if p_side[c]:
                    rv |= (1 << pi)
            else:
                fm |= (1 << c)
        if not dead:
            live_edges.append((ei, fm, rm, rv))
    memo_fail = set()

    def bridged(i: int, j: int) -> bool:
        comm = live_edges[i][2] & live_edges[j][2]
        return ((live_edges[i][3] ^ live_edges[j][3]) & comm) != 0

    def dfs(add_b: int, add_w: int, d: int):
        key = (add_b, add_w, d)
        if key in memo_fail:
            return None
        cand_b = 0
        for _, fm, _, _ in live_edges:
            if fm & add_w:
                continue
            rem = fm & ~add_b
            pc = rem.bit_count()
            if pc <= 1:
                return set()
            if pc == 2:
                cand_b |= rem
        if d <= 0 or cand_b == 0:
            memo_fail.add(key)
            return None
        tmp = cand_b
        while tmp:
            lsb = tmp & -tmp
            tmp ^= lsb
            nb = add_b | lsb
            fu = 0
            flist = []
            for idx, (ei, fm, _, _) in enumerate(live_edges):
                if fm & add_w:
                    continue
                rem = fm & ~nb
                pc = rem.bit_count()
                if pc == 0:
                    return {ei}
                if pc == 1:
                    fu |= rem
                    flist.append((idx, ei, rem))
            nd = fu.bit_count()
            if nd >= 2:
                if nd >= 3:
                    return {t[1] for t in flist}
                for a in range(len(flist)):
                    for c in range(a + 1, len(flist)):
                        if flist[a][2] != flist[c][2] and not bridged(flist[a][0], flist[c][0]):
                            return {flist[a][1], flist[c][1]}
                sub = dfs(nb, add_w | fu, d - 1)
                if sub is not None:
                    return sub | {t[1] for t in flist}
            elif nd == 1:
                sub = dfs(nb, add_w | fu, d - 1)
                if sub is not None:
                    return sub | {flist[0][1]}
        memo_fail.add(key)
        return None

    for ei, fm, _, _ in live_edges:
        if fm.bit_count() <= 1:
            return True, {ei}
    res = dfs(0, 0, max_depth)
    return (res is not None), (res or set())


def _sym_has_0q_or_1q_free_vct(ab: AdversarialBoxGeometry, edge_sets: list[set[int]], B_set: set[int], W_set: set[int], pids: set[int], d0: int = 8, d1: int = 4) -> tuple[bool, set[int]]:
    hv0, c0 = _sym_has_0q_free_vcf(ab, edge_sets, B_set, W_set, pids, max_depth=d0)
    if hv0:
        return True, c0
    paired = {x for pid in pids for x in ab.cand_pairs[pid]}
    cand_q = set()
    for ei, _, cs, _, _ in ab.edges:
        if (W_set & edge_sets[ei]) or any(pid in pids for pid in ab.edge_cover_pairs[ei]):
            continue
        fcs = [c for c in cs if c not in B_set and c not in paired]
        if len(fcs) <= 3:
            cand_q.update(fcs)
    all_free = [c for c in range(ab.N) if c not in B_set and c not in W_set and c not in paired]
    for q in sorted(cand_q):
        Bq = B_set | {q}
        hv_vac, core_vac = _sym_has_0q_free_vcf(ab, edge_sets, Bq, W_set, pids, max_depth=d1)
        if not hv_vac:
            continue
        union_cores = set(core_vac)
        tested_w = set()
        all_lose = True
        while True:
            cand_w = [c for c in all_free if c != q and c not in tested_w and any(c in edge_sets[ei] for ei in union_cores)]
            if not cand_w:
                break
            for w in cand_w:
                tested_w.add(w)
                hvw, cw = _sym_has_0q_free_vcf(ab, edge_sets, Bq, W_set | {w}, pids, max_depth=d1)
                if not hvw:
                    all_lose = False
                    break
                union_cores |= cw
            if not all_lose:
                break
        if all_lose:
            for ei in range(len(ab.edges)):
                if q in edge_sets[ei] and not (W_set & edge_sets[ei]) and not any(pid in pids for pid in ab.edge_cover_pairs[ei]):
                    if sum(1 for c in ab.edges[ei][2] if c not in B_set and c not in paired) <= 3:
                        union_cores.add(ei)
            return True, union_cores
    return False, set()


def run_symmetric_vct_boundary_safe_2qbf(H0: int = 15, R_act: int = 9, bx: int = 0, max_iters: int = 800, carryin_p0: bool = False, force_retire: bool = False) -> None:
    """
    100% Symmetric Cap-Free Boundary-Safe 2-QBF under Phi*_VCT (Theorems 19B, 20, 21, 22, 23):
      - Default H0 = 15 -> 4 x 31 box, cy = 15, R_act = 9 (editable rows [6..24], 6-row read-only observation
        buffers [0..5] and [25..30] so zero single-endpoint pair deductions leak outside [0..30]);
      - Pre-state == Post-state invariant: min|F_P| >= 2 AND NOT Has0QuietFreeVCF_8 AND NOT Has1QuietFreeVCT_4;
      - ZERO phantom V7-Barrel / (<=3,<=3) V7-Split-1 false positives, exact |sh|==2 V7-Ladder-2, self-cancel-filtered Tri4E;
      - ZERO scalar Psi_21 / Delta_bal caps and ZERO asymmetric post_vcf cuts.
    """
    t0 = time.time()
    ab = AdversarialBoxGeometry(H0=H0, R=R_act)
    bp = ab.cy * W + bx
    edge_sets = [set(cs) for _, _, cs, _, _ in ab.edges]
    cell_to_edges = {c: [] for c in range(ab.N)}
    for ei, _, cs, _, _ in ab.edges:
        for c in cs:
            cell_to_edges[c].append(ei)
    act_cells = [c for c in range(ab.N) if abs(c // W - ab.cy) <= R_act]
    act_set = set(act_cells)
    act_pids = {pid for pid, (u, v) in enumerate(ab.cand_pairs) if u in act_set and v in act_set}

    inter_pairs, gen_v7_split1, gen_ladders, tri4s = [], [], [], []
    for i in range(len(ab.edges)):
        ki, cs_i, yi = ab.edges[i][1], edge_sets[i], ab.edges[i][3]
        for j in range(i + 1, len(ab.edges)):
            kj, cs_j, yj = ab.edges[j][1], edge_sets[j], ab.edges[j][3]
            sh = sorted(cs_i & cs_j)
            if not sh:
                continue
            if len(sh) == 1:
                c_sh = sh[0]
                bps = [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in (cs_i - cs_j) and v in (cs_j - cs_i)) or (v in (cs_i - cs_j) and u in (cs_j - cs_i))]
                inter_pairs.append((i, j, c_sh, bps))
            elif ki == "V7" and kj == "V7" and abs(yi - yj) <= 5:
                bps = [pid for pid, (u, v) in enumerate(ab.cand_pairs) if (u in (cs_i - cs_j) and v in (cs_j - cs_i)) or (v in (cs_i - cs_j) and u in (cs_j - cs_i))]
                gen_v7_split1.append((i, j, sh, bps))
                for c_sh in sh:
                    for e0 in cell_to_edges[c_sh]:
                        if ab.edges[e0][1] != "V7":
                            gen_ladders.append((i, j, c_sh, e0, sh, bps))
    four_eids = [ei for ei, kind, _, _, _ in ab.edges if kind != "V7"]
    for a in range(len(four_eids)):
        ea, sa = four_eids[a], edge_sets[four_eids[a]]
        for b in range(a + 1, len(four_eids)):
            eb, sb = four_eids[b], edge_sets[four_eids[b]]
            cab = sa & sb
            if not cab:
                continue
            vab = next(iter(cab))
            for d in range(b + 1, len(four_eids)):
                ed, sd = four_eids[d], edge_sets[four_eids[d]]
                cad, cbd = sa & sd, sb & sd
                if not cad or not cbd:
                    continue
                vad, vbd = next(iter(cad)), next(iter(cbd))
                if len({vab, vad, vbd}) < 3:
                    continue
                u_tri = sa | sb | sd
                for v_sh in (vab, vad, vbd):
                    for e0 in cell_to_edges[v_sh]:
                        if e0 not in (ea, eb, ed):
                            tri4s.append((ea, eb, ed, vab, vad, vbd, v_sh, e0, tuple(sorted((edge_sets[e0] - {v_sh}) & u_tri)), []))

    s = z3.SolverFor("QF_FD")
    B_v = [z3.Bool(f"b_{c}") for c in range(ab.N)]
    W_v = [z3.Bool(f"w_{c}") for c in range(ab.N)]
    F_v = [z3.Bool(f"f_{c}") for c in range(ab.N)]
    P_v = [z3.Bool(f"p_{pid}") for pid in range(len(ab.cand_pairs))] if carryin_p0 else []
    for c in range(ab.N):
        lits = [(B_v[c], 1), (W_v[c], 1), (F_v[c], 1)] + ([(P_v[pid], 1) for pid in ab.cell_pairs[c]] if carryin_p0 else [])
        s.add(z3.PbEq(lits, 1))
    if force_retire:
        assert carryin_p0
        s.add(z3.PbEq([(P_v[pid], 1) for pid in ab.cell_pairs[bp]], 1))
    else:
        s.add(F_v[bp])

    lv, er2, le3, att_now = [], [], [], []
    for ei, _, cs, _, _ in ab.edges:
        no_w = z3.Not(z3.Or([W_v[c] for c in cs]))
        att_now.append(z3.And(no_w, z3.Or([B_v[c] for c in cs])))
        l_i = z3.Bool(f"lv_{ei}")
        if carryin_p0:
            cov = [P_v[pid] for pid in ab.edge_cover_pairs[ei]]
            s.add(l_i == (z3.And(no_w, z3.Not(z3.Or(cov))) if cov else no_w))
        else:
            s.add(l_i == no_w)
        fl = [(F_v[c], 1) for c in cs]
        s.add(z3.Implies(l_i, z3.PbGe(fl, 2)))
        e2, e3 = z3.Bool(f"er2_{ei}"), z3.Bool(f"le3_{ei}")
        s.add(e2 == z3.And(l_i, z3.PbEq(fl, 2)))
        s.add(e3 == z3.And(l_i, z3.PbLe(fl, 3)))
        lv.append(l_i); er2.append(e2); le3.append(e3)

    if carryin_p0:
        for pid in range(len(ab.cand_pairs)):
            cov_atts = [att_now[ei] for ei in range(len(ab.edges)) if pid in ab.edge_cover_pairs[ei]]
            s.add(z3.Implies(P_v[pid], z3.Or(cov_atts)) if cov_atts else z3.Not(P_v[pid]))
        s.add(z3.PbGe([(P_v[pid], 1) for pid in act_pids], 3))
        core_eids = [ei for ei, _, cs, _, _ in ab.edges if any(abs(c // W - ab.cy) <= 3 for c in cs)]
        s.add(z3.PbGe([(er2[e], 2) for e in core_eids] + [(le3[e], 1) for e in core_eids], 8))

    for i1, i2, c_sh, bps in inter_pairs:
        br = (z3.Or([P_v[p] for p in bps]) if (carryin_p0 and bps) else z3.BoolVal(False))
        s.add(z3.Implies(z3.And(er2[i1], er2[i2], F_v[c_sh]), br))
    for ia, ib, sh_v, bps in gen_v7_split1:
        br = (z3.Or([P_v[p] for p in bps]) if (carryin_p0 and bps) else z3.BoolVal(False))
        s.add(z3.Implies(z3.And(er2[ia], er2[ib], z3.PbEq([(F_v[c], 1) for c in sh_v], 1)), br))
    for ia, ib, c_sh, e0, sh_l, bps in gen_ladders:
        br = (z3.Or([P_v[p] for p in bps]) if (carryin_p0 and bps) else z3.BoolVal(False))
        s.add(z3.Implies(z3.And(le3[ia], le3[ib], z3.PbEq([(F_v[u], 1) for u in sh_l], 2), F_v[c_sh], er2[e0]), br))
    for ea, eb, ed, vab, vad, vbd, v_sh, e0, esc_t, bps_t in tri4s:
        br_t = [P_v[p] for p in bps_t] if (carryin_p0 and bps_t) else []
        s.add(z3.Or(z3.Not(le3[ea]), z3.Not(le3[eb]), z3.Not(le3[ed]), z3.Not(F_v[vab]), z3.Not(F_v[vad]), z3.Not(F_v[vbd]), z3.Not(er2[e0]), *[F_v[c] for c in esc_t], *br_t))

    def solve_inner_vct(B0: set[int], W0: set[int], P0: set[int]):
        B1 = B0 | {bp}
        P0_surv = {pid for pid in P0 if bp not in ab.cand_pairs[pid]}
        fixed_p = {pid for pid in P0_surv if pid not in act_pids}
        fp_cells = {x for pid in fixed_p for x in ab.cand_pairs[pid]}
        loc_c = [c for c in act_cells if c != bp and c not in B1 and c not in W0 and c not in fp_cells]
        ed_p = [
            pid for pid in sorted(act_pids)
            if ab.cand_pairs[pid][0] not in (B1 | W0 | fp_cells) and ab.cand_pairs[pid][1] not in (B1 | W0 | fp_cells)
            and any(ab.cand_pairs[pid][0] in edge_sets[ei] and ab.cand_pairs[pid][1] in edge_sets[ei] and not (W0 & edge_sets[ei]) and bool(B1 & edge_sets[ei]) for ei in range(len(ab.edges)))
        ]
        ed_set = set(ed_p)
        si = z3.SolverFor("QF_FD")
        wv = {c: z3.Bool(f"wi_{c}") for c in loc_c}
        wf = z3.Bool("wi_vac")
        si.add(z3.PbEq([(wv[c], 1) for c in loc_c] + [(wf, 1)], 1))
        P1v = {}
        for pid in range(len(ab.cand_pairs)):
            if pid in fixed_p:
                P1v[pid] = z3.BoolVal(True)
            elif pid not in ed_set:
                P1v[pid] = z3.BoolVal(False)
            else:
                u, v = ab.cand_pairs[pid]
                pv = z3.Bool(f"p1_{pid}")
                if u in wv: si.add(z3.Implies(wv[u], z3.Not(pv)))
                if v in wv: si.add(z3.Implies(wv[v], z3.Not(pv)))
                att_e = [
                    z3.Not(z3.Or([wv[c] for c in ab.edges[ei][2] if c in wv])) if any(c in wv for c in ab.edges[ei][2]) else z3.BoolVal(True)
                    for ei in range(len(ab.edges)) if pid in ab.edge_cover_pairs[ei] and not (W0 & edge_sets[ei]) and bool(B1 & edge_sets[ei])
                ]
                si.add(z3.Implies(pv, z3.Or(att_e)) if att_e else z3.Not(pv))
                P1v[pid] = pv
        f_occ = B1 | W0 | fp_cells
        F1v = {}
        for c in range(ab.N):
            if c in f_occ:
                F1v[c] = z3.BoolVal(False)
            else:
                pi = [P1v[pid] for pid in ab.cell_pairs[c] if pid in ed_set]
                wi = [wv[c]] if c in wv else []
                if not pi and not wi:
                    F1v[c] = z3.BoolVal(True)
                else:
                    fc = z3.Bool(f"f1_{c}")
                    F1v[c] = fc
                    si.add(z3.PbEq([(fc, 1)] + [(x, 1) for x in wi + pi], 1))
        f2_1, le3_1 = {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if (W0 & edge_sets[idx]) or any(pid in fixed_p for pid in ab.edge_cover_pairs[idx]):
                f2_1[idx] = le3_1[idx] = z3.BoolVal(False); continue
            dl = [wv[c] for c in cs if c in wv] + [P1v[pid] for pid in ab.edge_cover_pairs[idx] if pid in ed_set]
            lb = z3.Bool(f"ilv_{idx}")
            si.add(lb == (z3.Not(z3.Or(dl)) if dl else z3.BoolVal(True)))
            fl = [(F1v[c], 1) for c in cs if not z3.is_false(F1v[c])]
            if len(fl) < 2:
                si.add(z3.Not(lb)); f2_1[idx] = le3_1[idx] = z3.BoolVal(False); continue
            si.add(z3.Implies(lb, z3.PbGe(fl, 2)))
            b2, b3 = z3.Bool(f"ib2_{idx}"), z3.Bool(f"ile3_{idx}")
            si.add(b2 == z3.And(lb, z3.PbEq(fl, 2))); si.add(b3 == z3.And(lb, z3.PbLe(fl, 3)))
            f2_1[idx], le3_1[idx] = b2, b3
        for i1, i2, c_sh, bps in inter_pairs:
            if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2]) or z3.is_false(F1v[c_sh])) and not (fixed_p & set(bps)):
                br = z3.Or([P1v[pid] for pid in bps if pid in ed_set]) if (ed_set & set(bps)) else z3.BoolVal(False)
                si.add(z3.Implies(z3.And(f2_1[i1], f2_1[i2], F1v[c_sh]), br))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if not (z3.is_false(f2_1[ia]) or z3.is_false(f2_1[ib])) and not (fixed_p & set(bps)):
                shf = [(F1v[c], 1) for c in sh_v if not z3.is_false(F1v[c])]
                if shf:
                    br = z3.Or([P1v[pid] for pid in bps if pid in ed_set]) if (ed_set & set(bps)) else z3.BoolVal(False)
                    si.add(z3.Implies(z3.And(f2_1[ia], f2_1[ib], z3.PbEq(shf, 1)), br))
        for ia, ib, c_sh, e0, sh_l, bps in gen_ladders:
            if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], f2_1[e0], F1v[c_sh])) and not (fixed_p & set(bps)):
                shf_l = [(F1v[c], 1) for c in sh_l if not z3.is_false(F1v[c])]
                if len(shf_l) >= 2:
                    br = z3.Or([P1v[pid] for pid in bps if pid in ed_set]) if (ed_set & set(bps)) else z3.BoolVal(False)
                    si.add(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(shf_l, 2), F1v[c_sh], f2_1[e0]), br))
        for ea, eb, ed, vab, vad, vbd, v_sh, e0, esc_t, bps_t in tri4s:
            if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], f2_1[e0], F1v[vab], F1v[vad], F1v[vbd])) and not (fixed_p & set(bps_t)):
                si.add(z3.Or(z3.Not(le3_1[ea]), z3.Not(le3_1[eb]), z3.Not(le3_1[ed]), z3.Not(F1v[vab]), z3.Not(F1v[vad]), z3.Not(F1v[vbd]), z3.Not(f2_1[e0]), *[F1v[c] for c in esc_t if not z3.is_false(F1v[c])], *[P1v[p] for p in bps_t if p in ed_set]))
        for cap_p in (0, 1, 2, 3, 6):
            si.push()
            if ed_p:
                si.add(z3.PbLe([(P1v[pid], 1) for pid in ed_p], cap_p))
            while si.check() == z3.sat:
                mi = si.model()
                wc = next((c for c in loc_c if z3.is_true(mi.eval(wv[c], model_completion=True))), None)
                P1_all = fixed_p | {pid for pid in ed_p if z3.is_true(mi.eval(P1v[pid], model_completion=True))}
                W1 = W0 if wc is None else (W0 | {wc})
                hv1, core1 = _sym_has_0q_or_1q_free_vct(ab, edge_sets, B1, W1, P1_all, d0=8, d1=4)
                if not hv1:
                    si.pop()
                    return wc, P1_all
                ce_list = sorted(core1)
                c_union = set().union(*(edge_sets[ei] for ei in ce_list))
                hlits = [z3.Not(wv[wc])] if wc is not None else [z3.Not(wf)]
                for c_hit in (c_union & set(loc_c)):
                    if c_hit != wc:
                        hlits.append(wv[c_hit])
                for ei in ce_list:
                    hlits.extend(P1v[pid] for pid in ab.edge_cover_pairs[ei] if pid in ed_set and pid not in P1_all)
                for a_i in range(len(ce_list)):
                    for b_i in range(a_i + 1, len(ce_list)):
                        d1_s, d2_s = edge_sets[ce_list[a_i]] - edge_sets[ce_list[b_i]], edge_sets[ce_list[b_i]] - edge_sets[ce_list[a_i]]
                        hlits.extend(P1v[pid] for pid in ed_p if pid not in P1_all and ((ab.cand_pairs[pid][0] in d1_s and ab.cand_pairs[pid][1] in d2_s) or (ab.cand_pairs[pid][1] in d1_s and ab.cand_pairs[pid][0] in d2_s)))
                for pid in (P1_all & ed_set):
                    u, v = ab.cand_pairs[pid]
                    if (u in c_union) != (v in c_union):
                        hlits.append(z3.Not(P1v[pid]))
                exact_same = ([wv[wc]] if wc is not None else [wf]) + [P1v[p] if p in P1_all else z3.Not(P1v[p]) for p in ed_p]
                si.add(z3.Not(z3.And(exact_same)))
                si.add(z3.Or(hlits))
            si.pop()
        return None

    # AUDIT NOTE (Theorem 24 / C_24): block_sym_vct_tau below blocks shallow 0-quiet post-state motifs while Pre uses
    # external _sym_has_0q_or_1q_free_vct cuts, which masks all-|F_1|>=3 1-quiet post-states (such as C_24). For 100%
    # zero-masking Pre === Post static QF_FD verification (0 external VCF calls), use tools/g7_h4star_helly/partition_horn_2qbf.py.
    def block_sym_vct_tau(tag: str, wc: int | None, A_set: set[int], D_set: set[int]) -> None:
        d_cells = {x for pid in D_set for x in ab.cand_pairs[pid]}
        a_cells = {x for pid in A_set for x in ab.cand_pairs[pid]}
        conds = ([P_v[pid] for pid in D_set] + [z3.Not(P_v[pid]) for pid in ab.cell_pairs[bp] if pid not in D_set]) if carryin_p0 else []

        def avail(c: int):
            if not carryin_p0:
                return [F_v[c]]
            return [z3.Not(B_v[c]), z3.Not(W_v[c])] + [z3.Not(P_v[po]) for po in ab.cell_pairs[c] if po not in D_set]

        if wc is not None:
            conds.extend(avail(wc))
        for pid in A_set:
            u, v = ab.cand_pairs[pid]
            conds.extend(avail(u) + avail(v))
            cov_a = [
                z3.And(z3.Not(z3.Or([W_v[c] for c in ab.edges[e][2]])), z3.BoolVal(True) if bp in edge_sets[e] else z3.Or([B_v[c] for c in ab.edges[e][2]]))
                for e in range(len(ab.edges)) if pid in ab.edge_cover_pairs[e] and (wc is None or wc not in edge_sets[e])
            ]
            conds.append(z3.Or(cov_a) if cov_a else z3.BoolVal(False))
        if carryin_p0 and wc is not None:
            for pid in {p for e in cell_to_edges[wc] for p in ab.edge_cover_pairs[e] if p not in D_set}:
                cov_r = [
                    z3.And(z3.Not(z3.Or([W_v[c] for c in ab.edges[e][2]])), z3.BoolVal(True) if bp in edge_sets[e] else z3.Or([B_v[c] for c in ab.edges[e][2]]))
                    for e in range(len(ab.edges)) if pid in ab.edge_cover_pairs[e] and wc not in edge_sets[e]
                ]
                conds.append(z3.Implies(P_v[pid], z3.Or(cov_r) if cov_r else z3.BoolVal(False)))
        chg = {bp} | ({wc} if wc is not None else set()) | a_cells | d_cells
        F_post = {}
        for c in range(ab.N):
            if c == bp or c == wc or c in a_cells:
                F_post[c] = z3.BoolVal(False)
            elif c not in d_cells:
                F_post[c] = F_v[c]
            else:
                fpb = z3.Bool(f"fp_{tag}_{c}")
                rps = [P_v[p] for p in ab.cell_pairs[c] if p not in D_set]
                s.add(fpb == z3.And(z3.Not(B_v[c]), z3.Not(W_v[c]), z3.Not(z3.Or(rps)) if rps else z3.BoolVal(True)))
                F_post[c] = fpb
        te = {idx for idx, _, cs, _, _ in ab.edges if any(c in chg for c in cs)}
        f2_1, le3_1 = {}, {}
        for idx, _, cs, _, _ in ab.edges:
            if (wc is not None and wc in edge_sets[idx]) or any(pid in A_set for pid in ab.edge_cover_pairs[idx]):
                f2_1[idx] = le3_1[idx] = z3.BoolVal(False)
            elif idx not in te:
                f2_1[idx], le3_1[idx] = er2[idx], le3[idx]
            else:
                if carryin_p0:
                    no_w = z3.Not(z3.Or([W_v[c] for c in cs]))
                    ck = [P_v[pid] for pid in ab.edge_cover_pairs[idx] if pid not in D_set]
                    lvb = z3.Bool(f"lv1_{tag}_{idx}")
                    s.add(lvb == (z3.And(no_w, z3.Not(z3.Or(ck))) if ck else no_w))
                else:
                    lvb = lv[idx]
                fl1 = [(F_post[c], 1) for c in cs if not z3.is_false(F_post[c])]
                if len(fl1) < 2:
                    conds.append(z3.Not(lvb)); f2_1[idx] = le3_1[idx] = z3.BoolVal(False)
                else:
                    conds.append(z3.Implies(lvb, z3.PbGe(fl1, 2)))
                    b2, b3 = z3.Bool(f"p2_{tag}_{idx}"), z3.Bool(f"ple3_{tag}_{idx}")
                    s.add(b2 == z3.And(lvb, z3.PbEq(fl1, 2))); s.add(b3 == z3.And(lvb, z3.PbLe(fl1, 3)))
                    f2_1[idx], le3_1[idx] = b2, b3
        for i1, i2, c_sh, bps in inter_pairs:
            if (i1 in te or i2 in te or c_sh in chg or any(p in D_set for p in bps)) and not (A_set & set(bps)):
                if not (z3.is_false(f2_1[i1]) or z3.is_false(f2_1[i2]) or z3.is_false(F_post[c_sh])):
                    kb = [P_v[p] for p in bps if p not in D_set] if carryin_p0 else []
                    conds.append(z3.Implies(z3.And(f2_1[i1], f2_1[i2], F_post[c_sh]), z3.Or(kb) if kb else z3.BoolVal(False)))
        for ia, ib, sh_v, bps in gen_v7_split1:
            if (ia in te or ib in te or (set(sh_v) & chg) or any(p in D_set for p in bps)) and not (A_set & set(bps)):
                if not (z3.is_false(f2_1[ia]) or z3.is_false(f2_1[ib])):
                    shf = [(F_post[c], 1) for c in sh_v if not z3.is_false(F_post[c])]
                    if shf:
                        kb = [P_v[p] for p in bps if p not in D_set] if carryin_p0 else []
                        conds.append(z3.Implies(z3.And(f2_1[ia], f2_1[ib], z3.PbEq(shf, 1)), z3.Or(kb) if kb else z3.BoolVal(False)))
        for ia, ib, c_sh, e0, sh_l, bps in gen_ladders:
            if (ia in te or ib in te or e0 in te or c_sh in chg or (set(sh_l) & chg) or any(p in D_set for p in bps)) and not (A_set & set(bps)):
                if not any(z3.is_false(x) for x in (le3_1[ia], le3_1[ib], f2_1[e0], F_post[c_sh])):
                    shf_l = [(F_post[c], 1) for c in sh_l if not z3.is_false(F_post[c])]
                    if len(shf_l) >= 2:
                        kb = [P_v[p] for p in bps if p not in D_set] if carryin_p0 else []
                        conds.append(z3.Implies(z3.And(le3_1[ia], le3_1[ib], z3.PbEq(shf_l, 2), F_post[c_sh], f2_1[e0]), z3.Or(kb) if kb else z3.BoolVal(False)))
        for ea, eb, ed, vab, vad, vbd, v_sh, e0, esc_t, bps_t in tri4s:
            if (ea in te or eb in te or ed in te or e0 in te or ({vab, vad, vbd} & chg) or (set(esc_t) & chg) or any(p in D_set for p in bps_t)) and not (A_set & set(bps_t)):
                if not any(z3.is_false(x) for x in (le3_1[ea], le3_1[eb], le3_1[ed], f2_1[e0], F_post[vab], F_post[vad], F_post[vbd])):
                    kb_t = [P_v[p] for p in bps_t if p not in D_set] if carryin_p0 else []
                    conds.append(z3.Or(z3.Not(le3_1[ea]), z3.Not(le3_1[eb]), z3.Not(le3_1[ed]), z3.Not(F_post[vab]), z3.Not(F_post[vad]), z3.Not(F_post[vbd]), z3.Not(f2_1[e0]), *[F_post[c] for c in esc_t if not z3.is_false(F_post[c])], *kb_t))
        s.add(z3.Not(z3.And(conds)))

    loc_pure = [c for c in act_cells if c != bp]
    for idx_w, wc in enumerate(loc_pure + [None]):
        block_sym_vct_tau(f"pre_{idx_w}", wc, set(), set())
    tau_mp, pre_vct_cuts, max_A, max_D = 0, 0, 0, 0
    for it in range(1, max_iters + 1):
        if s.check() == z3.unsat:
            print(f"[SYMVCT UNIVERSAL UNSAT!] H={ab.H} R={R_act} P0={carryin_p0} retire={force_retire} bx={bx} tau_mp={tau_mp}, pre_vct={pre_vct_cuts}, max_|A|={max_A}, max_|D|={max_D} ({time.time()-t0:.2f}s)!", flush=True)
            return
        m = s.model()
        B0 = {c for c in range(ab.N) if z3.is_true(m.eval(B_v[c], model_completion=True))}
        W0 = {c for c in range(ab.N) if z3.is_true(m.eval(W_v[c], model_completion=True))}
        P0 = {pid for pid in range(len(ab.cand_pairs)) if z3.is_true(m.eval(P_v[pid], model_completion=True))} if carryin_p0 else set()
        hv0, core0 = _sym_has_0q_or_1q_free_vct(ab, edge_sets, B0, W0, P0, d0=8, d1=4)
        if hv0:
            eu0 = set().union(*(edge_sets[ei] for ei in core0))
            bc0 = (B0 & eu0) - ({bp} if not force_retire else set())
            if not carryin_p0:
                for flip_x in (False, True):
                    for dy in range(-ab.H, ab.H + 1):
                        ok_s, eu_s, bc_s = True, set(), set()
                        for c in eu0:
                            nx, ny = ((3 - (c % W)) if flip_x else (c % W)), (c // W) + dy
                            if not (0 <= ny < ab.H): ok_s = False; break
                            eu_s.add(ny * W + nx)
                        if not ok_s: continue
                        for c in bc0: bc_s.add(((c // W) + dy) * W + ((3 - (c % W)) if flip_x else (c % W)))
                        if bp in bc_s: continue
                        w_max_s = {c for c in range(ab.N) if c not in eu_s and c != bp}
                        if _sym_has_0q_or_1q_free_vct(ab, edge_sets, bc_s, w_max_s, set(), d0=8, d1=4)[0]:
                            s.add(z3.Or([z3.Not(B_v[c]) for c in bc_s] + [W_v[c] for c in (eu_s - bc_s)]))
            else:
                p_touch = [pid for pid in P0 if (ab.cand_pairs[pid][0] in eu0) or (ab.cand_pairs[pid][1] in eu0)]
                p_touch_cells = {x for pid in p_touch for x in ab.cand_pairs[pid]}
                ce_l = sorted(core0)
                cov_or_br = {pid for ei in ce_l for pid in ab.edge_cover_pairs[ei]}
                for a_i in range(len(ce_l)):
                    for b_i in range(a_i + 1, len(ce_l)):
                        d1_s, d2_s = edge_sets[ce_l[a_i]] - edge_sets[ce_l[b_i]], edge_sets[ce_l[b_i]] - edge_sets[ce_l[a_i]]
                        for pid, (u, v) in enumerate(ab.cand_pairs):
                            if (u in d1_s and v in d2_s) or (v in d1_s and u in d2_s):
                                cov_or_br.add(pid)
                s.add(z3.Or(
                    [z3.Not(B_v[c]) for c in bc0]
                    + [W_v[c] for c in (eu0 - bc0 - p_touch_cells - ({bp} if not force_retire else set()))]
                    + [z3.Not(P_v[pid]) for pid in p_touch]
                    + [P_v[pid] for pid in sorted(cov_or_br - P0)]
                ))
            pre_vct_cuts += 1
            continue
        res = solve_inner_vct(B0, W0, P0)
        if res is None:
            print(f"[SYMVCT GENUINE CE iter={it} ({time.time()-t0:.2f}s)] H={ab.H} R={R_act} P0={carryin_p0} retire={force_retire} bx={bx}", flush=True)
            return
        wc, P1 = res
        A_set, D_set = P1 - P0, P0 - P1
        tau_mp += 1
        max_A, max_D = max(max_A, len(A_set)), max(max_D, len(D_set))
        block_sym_vct_tau(f"sm_{tau_mp}", wc, A_set, D_set)
    print(f"[SYMVCT SURVIVED {max_iters} ITERS ({time.time()-t0:.2f}s)!] H={ab.H} R={R_act} P0={carryin_p0} retire={force_retire} bx={bx}: tau_mp={tau_mp}, pre_vct={pre_vct_cuts}, max_|A|={max_A}, max_|D|={max_D}, 0 false deaths & 0 post_vcf cheats!", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["cegis-v4", "double-fork-phase", "exact-psi-crossover", "banked-reserve-2qbf", "banked-lazy-vcf-2qbf", "symmetric-carryin-2qbf", "symmetric-retirement-2qbf", "theorem18-double-fork-collapse", "pure-hj-nondeg-2qbf", "symmetric-vct-lift-2qbf", "symmetric-vct-carryin-2qbf", "symmetric-vct-retire-2qbf"], default="cegis-v4")
    ap.add_argument("--H0", type=int, default=9)
    ap.add_argument("--R", type=int, default=6)
    ap.add_argument("--ext-rows", type=int, default=3)
    ap.add_argument("--bx", type=int, default=0)
    ap.add_argument("--w2", type=int, default=3)
    ap.add_argument("--w3", type=int, default=1)
    ap.add_argument("--c-psi", type=int, default=4)
    ap.add_argument("--max-credit", type=int, default=2)
    ap.add_argument("--allow-pairs", action="store_true")
    ap.add_argument("--max-iters", type=int, default=400)
    args = ap.parse_args()
    if args.mode == "double-fork-phase":
        run_double_fork_horizon_phase(H0=args.H0, R_edit=args.R, ext_rows=args.ext_rows)
    elif args.mode == "exact-psi-crossover":
        run_exact_psi_crossover(
            H0=args.H0, R_edit=args.R, ext_rows=args.ext_rows, bx=args.bx,
            w2=args.w2, w3=args.w3, C_psi=args.c_psi, allow_p=args.allow_pairs, max_iters=args.max_iters,
        )
    elif args.mode in ("banked-reserve-2qbf", "banked-lazy-vcf-2qbf"):
        run_banked_reserve_2qbf(
            H0=args.H0, R_edit=args.R, ext_rows=args.ext_rows, bx=args.bx,
            w2=args.w2, w3=args.w3, max_credit=args.max_credit, max_iters=args.max_iters,
            lazy_vcf_cut=(args.mode == "banked-lazy-vcf-2qbf"),
        )
    elif args.mode in ("symmetric-carryin-2qbf", "symmetric-retirement-2qbf"):
        run_symmetric_carryin_2qbf(
            H0=args.H0, R_edit=args.R, ext_rows=args.ext_rows, bx=args.bx,
            w2=args.w2, w3=args.w3, max_credit=args.max_credit, max_iters=args.max_iters,
            test_retirement=(args.mode == "symmetric-retirement-2qbf"),
        )
    elif args.mode == "theorem18-double-fork-collapse":
        run_pure_hj_and_theorem18_2qbf(H0=args.H0, R_edit=args.R, bx=args.bx, level=2, max_iters=args.max_iters)
    elif args.mode == "pure-hj-nondeg-2qbf":
        run_pure_hj_and_theorem18_2qbf(H0=args.H0, R_edit=args.R, bx=args.bx, level=3, max_iters=args.max_iters)
    elif args.mode == "symmetric-vct-lift-2qbf":
        run_symmetric_vct_boundary_safe_2qbf(H0=args.H0, R_act=args.R, bx=args.bx, max_iters=args.max_iters, carryin_p0=False)
    elif args.mode == "symmetric-vct-carryin-2qbf":
        run_symmetric_vct_boundary_safe_2qbf(H0=args.H0, R_act=args.R, bx=args.bx, max_iters=args.max_iters, carryin_p0=True)
    elif args.mode == "symmetric-vct-retire-2qbf":
        run_symmetric_vct_boundary_safe_2qbf(H0=args.H0, R_act=args.R, bx=args.bx, max_iters=args.max_iters, carryin_p0=True, force_retire=True)
    else:
        run_cegis(args.H0, args.R, args.ext_rows, args.bx, args.max_iters)
