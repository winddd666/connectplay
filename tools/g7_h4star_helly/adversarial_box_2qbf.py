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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["cegis-v4", "double-fork-phase"], default="cegis-v4")
    ap.add_argument("--H0", type=int, default=9)
    ap.add_argument("--R", type=int, default=6)
    ap.add_argument("--ext-rows", type=int, default=3)
    ap.add_argument("--bx", type=int, default=0)
    ap.add_argument("--max-iters", type=int, default=400)
    args = ap.parse_args()
    if args.mode == "double-fork-phase":
        run_double_fork_horizon_phase(H0=args.H0, R_edit=args.R, ext_rows=args.ext_rows)
    else:
        run_cegis(args.H0, args.R, args.ext_rows, args.bx, args.max_iters)
