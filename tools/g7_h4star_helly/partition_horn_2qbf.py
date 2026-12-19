#!/usr/bin/env python3
"""
100% Zero-Masking Pure Static QF_FD 2-QBF Verifier for Seam-Free 4 x inf Connect-7 (H_4*):
  - Pre === Post === I_star(B, W, P) (zero external VCF calls, 0.000% post-state over-blocking).
  - Implements Theorems 26-29:
      * 3-regular linear 4-uniform 4-edge sub-hypergraph E_4 = H4 cup D4+ cup D4- decoupling via V7-Live-ER4.
      * Depth-D monotone Horn fixed-point forcing circuit fblk[0..D] (covering af2 base, af3 1-input promotion,
        and ef4 2-input merge) coupled with |F_eff^(D)(v)| >= 3 on all live V7 edges.
      * Banked-Reserve 4 x 7 window potential Psi_{2,1}^att(W_k) <= C0 + min(max_cred, |P_res(W_k)|).
      * Z3-certified tautological light-cone partition around b_p (11 symmetry-reduced branches for P_0 = empty,
        12 symmetry-reduced branches including Retire_P0 when --carryin-p0 quantifies over all P_0).
      * Board-stone projection in block_exact_tau: because I_star(B_1, W_1, P_1) depends only on (B_1, W_1, P_1),
        blocking a valid post-state witness (w, P_1) eliminates all pre-state pairings P_0 simultaneously in (B_0, W_0) space.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import z3

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from adversarial_box_2qbf import (
    AdversarialBoxGeometry,
    W,
    cxy,
    _sym_has_0q_free_vcf,
    _sym_has_0q_or_1q_free_vct,
)


def run_partition_horn_2qbf(
    D_force: int = 7,
    eff_d: int = 7,
    C0: int = 3,
    max_cred: int = 2,
    H0: int = 8,
    R_act: int = 8,
    bx: int = 0,
    carryin_p0: bool = False,
    af_mode: str = "real-b",
    win_pair_cap: int = 0,
    branch_filter: list[int] | None = None,
    max_iters_per_branch: int = 500,
    progress_every: int = 10,
) -> bool:
    assert af_mode in ("real-b", "fp")
    if H0 < 6:
        raise ValueError(f"H0={H0} must be >= 6 so b_p=(bx, H0) is covered by all 7 V7 windows")
    t_start = time.time()
    ab = AdversarialBoxGeometry(H0=H0, R=R_act)
    bp = ab.cy * W + bx
    edge_sets = [set(cs) for _, _, cs, _, _ in ab.edges]
    e4_ids = [ei for ei, kind, _, _, _ in ab.edges if kind != "V7"]
    v7_ids = [ei for ei, kind, _, _, _ in ab.edges if kind == "V7"]
    e4_set = set(e4_ids)

    cell_to_edges = {c: [] for c in range(ab.N)}
    cross_edges = {c: [] for c in range(ab.N)}
    for ei, kind, cs, _, _ in ab.edges:
        for c in cs:
            cell_to_edges[c].append(ei)
            if kind != "V7":
                cross_edges[c].append(ei)

    def mir_c(c: int) -> int:
        return (ab.H - 1 - (c // W)) * W + (c % W)

    pair_to_id = {p: i for i, p in enumerate(ab.cand_pairs)}

    def mir_p(pid: int) -> int:
        u, v = mir_c(ab.cand_pairs[pid][0]), mir_c(ab.cand_pairs[pid][1])
        return pair_to_id[(u, v) if u < v else (v, u)]

    def bridge_pids(s1: set[int], s2: set[int]) -> tuple[int, ...]:
        out = []
        for u in s1:
            for v in s2:
                pid = pair_to_id.get((u, v) if u < v else (v, u))
                if pid is not None:
                    out.append(pid)
        return tuple(sorted(set(out)))

    act_cells = [c for c in range(ab.N) if abs(c // W - ab.cy) <= R_act]
    act_set = set(act_cells)
    act_pids = sorted(pid for pid, (u, v) in enumerate(ab.cand_pairs) if u in act_set and v in act_set)
    act_pid_set = set(act_pids)

    win_e4_ids = [[e[0] for e in win["edges"] if e[1] != "V7"] for win in ab.windows]
    win_cell_sets = [set(win["cells"]) for win in ab.windows]
    win_res_pids = [
        [pid for pid, (u, v) in enumerate(ab.cand_pairs) if u in win_cell_sets[k] and v in win_cell_sets[k]]
        for k in range(len(win_e4_ids))
    ]

    inter_pairs = []
    bps_lookup: dict[tuple[int, int], tuple[int, ...]] = {}
    for idx_a in range(len(e4_ids)):
        i, cs_i = e4_ids[idx_a], edge_sets[e4_ids[idx_a]]
        for idx_b in range(idx_a + 1, len(e4_ids)):
            j, cs_j = e4_ids[idx_b], edge_sets[e4_ids[idx_b]]
            sh = cs_i & cs_j
            if len(sh) == 1:
                bps = bridge_pids(cs_i - cs_j, cs_j - cs_i)
                inter_pairs.append((i, j, next(iter(sh)), bps))
                bps_lookup[(i, j)] = bps
                bps_lookup[(j, i)] = bps

    tri4_bodies = []
    for a in range(len(e4_ids)):
        ea, sa = e4_ids[a], edge_sets[e4_ids[a]]
        for b in range(a + 1, len(e4_ids)):
            eb, sb = e4_ids[b], edge_sets[e4_ids[b]]
            cab = sa & sb
            if len(cab) != 1:
                continue
            vab = next(iter(cab))
            bps_ab = bps_lookup[(ea, eb)]
            for d in range(b + 1, len(e4_ids)):
                ed, sd = e4_ids[d], edge_sets[e4_ids[d]]
                cad, cbd = sa & sd, sb & sd
                if len(cad) == 1 and len(cbd) == 1:
                    vad, vbd = next(iter(cad)), next(iter(cbd))
                    if len({vab, vad, vbd}) == 3:
                        tri4_bodies.append(
                            (ea, eb, ed, vab, vad, vbd, tuple(sorted(set(bps_ab) | set(bps_lookup[(ea, ed)]) | set(bps_lookup[(eb, ed)]))))
                        )

    D_max = max(D_force, eff_d)

    def build_horn_layers(
        solver,
        F_map,
        af2_map,
        af3_map,
        ef4_map,
        P_var_map,
        p_set,
        prefix: str,
        base_fblk: list[dict] | None = None,
    ) -> list[dict]:
        layers = []
        f0 = {}
        for ei in e4_ids:
            a2 = af2_map[ei]
            for c in ab.edges[ei][2]:
                fc = F_map[c]
                if z3.is_false(a2) or z3.is_false(fc):
                    f0[(ei, c)] = z3.BoolVal(False)
                elif base_fblk is not None and (a2 is base_fblk[0].get(("a2", ei))) and (fc is base_fblk[0].get(("fc", c))):
                    f0[(ei, c)] = base_fblk[0][(ei, c)]
                else:
                    b = z3.Bool(f"{prefix}_fb0_{ei}_{c}")
                    solver.add(b == z3.And(a2, fc))
                    f0[(ei, c)] = b
            f0[("a2", ei)] = a2
            f0[("a3", ei)] = af3_map[ei]
            f0[("e4", ei)] = ef4_map[ei]
        for c in range(ab.N):
            f0[("fc", c)] = F_map[c]
        layers.append(f0)

        for t in range(D_max):
            prev = layers[t]
            base_prev = base_fblk[t] if base_fblk is not None else None
            base_next = base_fblk[t + 1] if base_fblk is not None else None
            in_t = {}
            for ei in e4_ids:
                if z3.is_false(af3_map[ei]) and z3.is_false(ef4_map[ei]):
                    continue
                for u in ab.edges[ei][2]:
                    fu = F_map[u]
                    if z3.is_false(fu):
                        in_t[(ei, u)] = z3.BoolVal(False)
                        continue
                    ors = []
                    same_as_base = (base_next is not None) and (fu is base_fblk[0].get(("fc", u)))
                    for e0 in cross_edges[u]:
                        if e0 == ei:
                            continue
                        bps_e = bps_lookup[(ei, e0)]
                        fb_prev = prev[(e0, u)]
                        if base_prev is None or (fb_prev is not base_prev[(e0, u)]):
                            same_as_base = False
                        if P_var_map is None:
                            if p_set is not None and any(p in p_set for p in bps_e):
                                same_as_base = False
                                continue
                            if not z3.is_false(fb_prev):
                                ors.append(fb_prev)
                        else:
                            same_as_base = False
                            if not z3.is_false(fb_prev):
                                br = [P_var_map[p] for p in bps_e if p in p_set]
                                ors.append(z3.And(fb_prev, z3.Not(z3.Or(br))) if br else fb_prev)
                    if same_as_base and ("in", ei, u) in base_next:
                        in_t[(ei, u)] = base_next[("in", ei, u)]
                    elif not ors:
                        in_t[(ei, u)] = z3.BoolVal(False)
                    elif len(ors) == 1:
                        in_t[(ei, u)] = ors[0]
                    else:
                        bi = z3.Bool(f"{prefix}_in{t}_{ei}_{u}")
                        solver.add(bi == z3.Or(ors))
                        in_t[(ei, u)] = bi

            nxt = {}
            for k_in, v_in in in_t.items():
                nxt[("in", k_in[0], k_in[1])] = v_in
            for ei in e4_ids:
                cs = ab.edges[ei][2]
                a3, e4 = af3_map[ei], ef4_map[ei]
                for c in cs:
                    fc = F_map[c]
                    p_lit = prev[(ei, c)]
                    if z3.is_false(fc):
                        nxt[(ei, c)] = z3.BoolVal(False)
                        continue
                    others = [u for u in cs if u != c]
                    in_others = [in_t.get((ei, u), z3.BoolVal(False)) for u in others]
                    nz_in = [x for x in in_others if not z3.is_false(x)]
                    can_a3 = (not z3.is_false(a3)) and len(nz_in) >= 1
                    can_e4 = (not z3.is_false(e4)) and len(nz_in) >= 2
                    if not can_a3 and not can_e4:
                        nxt[(ei, c)] = p_lit
                        continue
                    if (
                        base_next is not None
                        and (p_lit is base_prev[(ei, c)])
                        and (fc is base_fblk[0].get(("fc", c)))
                        and (a3 is base_fblk[0].get(("a3", ei)))
                        and (e4 is base_fblk[0].get(("e4", ei)))
                        and all(in_t.get((ei, u), z3.BoolVal(False)) is base_next.get(("in", ei, u), z3.BoolVal(False)) for u in others)
                    ):
                        nxt[(ei, c)] = base_next[(ei, c)]
                        continue
                    ways = []
                    if not z3.is_false(p_lit):
                        ways.append(p_lit)
                    if can_a3:
                        ways.append(z3.And(a3, fc, z3.Or(nz_in) if len(nz_in) > 1 else nz_in[0]))
                    if can_e4:
                        ways.append(z3.And(e4, fc, z3.PbGe([(x, 1) for x in nz_in], 2)))
                    b = z3.Bool(f"{prefix}_fb{t+1}_{ei}_{c}")
                    solver.add(b == (z3.Or(ways) if len(ways) > 1 else ways[0]))
                    nxt[(ei, c)] = b
            layers.append(nxt)
        return layers

    def build_uf_from_layer(solver, F_map, layer_eff: dict, prefix: str, base_uf: dict | None = None, base_layer: dict | None = None, base_F: list | dict | None = None):
        uf = {}
        for c in range(ab.N):
            fc = F_map[c]
            if z3.is_false(fc):
                uf[c] = z3.BoolVal(False)
                continue
            if base_uf is not None and (fc is base_F[c]) and all(layer_eff[(e4, c)] is base_layer[(e4, c)] for e4 in cross_edges[c]):
                uf[c] = base_uf[c]
                continue
            ch = [layer_eff[(e4, c)] for e4 in cross_edges[c] if not z3.is_false(layer_eff[(e4, c)])]
            if not ch:
                uf[c] = fc
            else:
                b = z3.Bool(f"{prefix}_uf_{c}")
                solver.add(b == z3.And(fc, z3.Not(z3.Or(ch) if len(ch) > 1 else ch[0])))
                uf[c] = b
        return uf

    def build_fresh_pre_solver():
        s = z3.SolverFor("QF_FD")
        B_v = [z3.Bool(f"b_{c}") for c in range(ab.N)]
        W_v = [z3.Bool(f"w_{c}") for c in range(ab.N)]
        F_v = [z3.Bool(f"f_{c}") for c in range(ab.N)]
        P0_v = {pid: z3.Bool(f"p0_{pid}") for pid in act_pids} if carryin_p0 else {}

        if not carryin_p0:
            for c in range(ab.N):
                s.add(z3.PbEq([(B_v[c], 1), (W_v[c], 1), (F_v[c], 1)], 1))
            s.add(F_v[bp])
        else:
            for c in range(ab.N):
                inc_p = [(P0_v[pid], 1) for pid in ab.cell_pairs[c] if pid in act_pid_set]
                s.add(z3.PbEq([(B_v[c], 1), (W_v[c], 1), (F_v[c], 1)] + inc_p, 1))
            s.add(z3.Not(B_v[bp]), z3.Not(W_v[bp]))

        no_w_pre, has_b_pre = {}, {}
        for ei, _, cs, _, _ in ab.edges:
            no_w_pre[ei] = z3.Not(z3.Or([W_v[c] for c in cs]))
            has_b_pre[ei] = z3.Or([B_v[c] for c in cs])

        if carryin_p0:
            for pid in act_pids:
                att_cov = [z3.And(no_w_pre[ei], has_b_pre[ei]) for ei in range(len(ab.edges)) if pid in ab.edge_cover_pairs[ei]]
                s.add(z3.Implies(P0_v[pid], z3.Or(att_cov)) if att_cov else z3.Not(P0_v[pid]))
            if win_pair_cap > 0:
                for k in range(len(win_e4_ids)):
                    rp = [(P0_v[pid], 1) for pid in win_res_pids[k] if pid in act_pid_set]
                    if len(rp) > win_pair_cap:
                        s.add(z3.PbLe(rp, win_pair_cap))

        lv, af2, af3, ale3, ef4 = {}, {}, {}, {}, {}
        # Pure board-stone variables (independent of P_0) for zero-P_0 post-state blocking!
        board_b2, board_b1, board_b0, board_bge1 = {}, {}, {}, {}
        for ei, kind, cs, _, _ in ab.edges:
            l_i = z3.Bool(f"lv_{ei}")
            if not carryin_p0:
                s.add(l_i == no_w_pre[ei])
            else:
                cov_lits = [P0_v[pid] for pid in ab.edge_cover_pairs[ei] if pid in act_pid_set]
                s.add(l_i == (z3.And(no_w_pre[ei], z3.Not(z3.Or(cov_lits))) if cov_lits else no_w_pre[ei]))
            lv[ei] = l_i
            fl = [(F_v[c], 1) for c in cs]
            bl = [(B_v[c], 1) for c in cs]
            if kind == "V7":
                s.add(z3.Implies(l_i, z3.PbGe(fl, 4)))
                af2[ei] = af3[ei] = ale3[ei] = ef4[ei] = z3.BoolVal(False)
            else:
                s.add(z3.Implies(l_i, z3.PbGe(fl, 2)))
                bb2, bb1, bb0, bbg = z3.Bool(f"bb2_{ei}"), z3.Bool(f"bb1_{ei}"), z3.Bool(f"bb0_{ei}"), z3.Bool(f"bbg_{ei}")
                s.add(bb2 == z3.And(no_w_pre[ei], z3.PbEq(bl, 2)))
                s.add(bb1 == z3.And(no_w_pre[ei], z3.PbEq(bl, 1)))
                s.add(bb0 == z3.And(no_w_pre[ei], z3.PbEq(bl, 0)))
                s.add(bbg == z3.And(no_w_pre[ei], z3.PbGe(bl, 1)))
                board_b2[ei], board_b1[ei], board_b0[ei], board_bge1[ei] = bb2, bb1, bb0, bbg

                e2, e3, f3, f4 = z3.Bool(f"af2_{ei}"), z3.Bool(f"ale3_{ei}"), z3.Bool(f"af3_{ei}"), z3.Bool(f"ef4_{ei}")
                if af_mode == "real-b" or not carryin_p0:
                    s.add(e2 == z3.And(l_i, z3.PbEq(bl, 2)))
                    s.add(f3 == z3.And(l_i, z3.PbEq(bl, 1)))
                    s.add(e3 == z3.And(l_i, z3.PbGe(bl, 1)))
                    s.add(f4 == z3.And(l_i, z3.PbEq(bl, 0)))
                else:
                    s.add(e2 == z3.And(l_i, has_b_pre[ei], z3.PbEq(fl, 2)))
                    s.add(f3 == z3.And(l_i, has_b_pre[ei], z3.PbEq(fl, 3)))
                    s.add(e3 == z3.And(l_i, has_b_pre[ei], z3.PbLe(fl, 3)))
                    s.add(f4 == z3.And(l_i, z3.PbEq(fl, 4)))
                af2[ei], ale3[ei], af3[ei], ef4[ei] = e2, e3, f3, f4

        pre_layers = build_horn_layers(
            s, F_v, af2, af3, ef4, P0_v if carryin_p0 else None, act_pid_set if carryin_p0 else None, "pre"
        )
        unarmed_pre = build_uf_from_layer(s, F_v, pre_layers[eff_d], "pre")
        for ei in v7_ids:
            s.add(z3.Implies(lv[ei], z3.PbGe([(unarmed_pre[c], 1) for c in ab.edges[ei][2]], 3)))

        for k, eids in enumerate(win_e4_ids):
            pt = [(af2[e], 2) for e in eids] + [(af3[e], 1) for e in eids]
            if not carryin_p0:
                s.add(z3.PbLe(pt, C0))
            else:
                rp = [P0_v[pid] for pid in win_res_pids[k] if pid in act_pid_set]
                s.add(z3.PbLe(pt, C0 + max_cred))
                s.add(z3.PbLe(pt + [(z3.Not(r), 1) for r in rp], C0 + len(rp)))

        pre_top = pre_layers[D_force]
        for i1, i2, c_sh, bps in inter_pairs:
            if not carryin_p0:
                s.add(z3.Not(z3.And(pre_top[(i1, c_sh)], pre_top[(i2, c_sh)])))
            else:
                br = z3.Or([P0_v[p] for p in bps if p in act_pid_set]) if (act_pid_set & set(bps)) else z3.BoolVal(False)
                s.add(z3.Implies(z3.And(pre_top[(i1, c_sh)], pre_top[(i2, c_sh)]), br))
        for ea, eb, ed, vab, vad, vbd, bps_tri in tri4_bodies:
            if not carryin_p0:
                s.add(z3.Not(z3.And(ale3[ea], ale3[eb], ale3[ed], F_v[vab], F_v[vad], F_v[vbd])))
            else:
                br = z3.Or([P0_v[p] for p in bps_tri if p in act_pid_set]) if (act_pid_set & set(bps_tri)) else z3.BoolVal(False)
                s.add(z3.Implies(z3.And(ale3[ea], ale3[eb], ale3[ed], F_v[vab], F_v[vad], F_v[vbd]), br))
        return (
            s, B_v, W_v, F_v, P0_v, lv, af2, af3, ale3, ef4,
            no_w_pre, has_b_pre, board_b2, board_b1, board_b0, board_bge1,
            pre_layers, unarmed_pre, pre_top,
        )

    def make_branches(F_v, lv, af2):
        e_H = next(ei for ei in cross_edges[bp] if ab.edges[ei][1] == "H4")
        e_Dp = next(ei for ei in cross_edges[bp] if ab.edges[ei][1] == "D4+")
        e_Dm = next(ei for ei in cross_edges[bp] if ab.edges[ei][1] == "D4-")
        v7_bp = sorted([ei for ei in cell_to_edges[bp] if ab.edges[ei][1] == "V7"], key=lambda e: ab.edges[e][3])
        assert len(v7_bp) == 7
        crit_v = [z3.And(lv[v], z3.PbEq([(F_v[c], 1) for c in ab.edges[v][2]], 4)) for v in v7_bp]
        fbp = F_v[bp]

        branches = []
        for w_star in sorted(edge_sets[e_H] - {bp}):
            # Note: when P_0 != empty, af2[e_H] in real-b mode means lv[e_H] & |B0 cap e_H|==2; since lv[e_H] => |F_v(e_H)|>=2,
            # the 2 non-Black cells of e_H are BOTH in F_v (bp and w_star), so w_star is still the unique forced reply!
            f_b = z3.And(fbp, af2[e_H], F_v[w_star])
            branches.append((f"Forced_H4_w{cxy(w_star)}", f_b, None, w_star if not carryin_p0 else None, True))
        for w_star in sorted(edge_sets[e_Dp] - {bp}):
            f_b = z3.And(fbp, z3.Not(af2[e_H]), af2[e_Dp], F_v[w_star])
            f_m = z3.And(fbp, z3.Not(af2[e_H]), af2[e_Dm], F_v[mir_c(w_star)])
            branches.append((f"Forced_D4p_w{cxy(w_star)}", f_b, f_m, w_star if not carryin_p0 else None, False))

        no_af2 = z3.And(fbp, z3.Not(af2[e_H]), z3.Not(af2[e_Dp]), z3.Not(af2[e_Dm]))
        branches.append(("Quiet_NoCritV7", z3.And(no_af2, *[z3.Not(c) for c in crit_v]), None, None, True))

        excl = []
        for k in range(3):
            f_b = z3.And(no_af2, *excl, crit_v[k])
            f_m = z3.And(no_af2, *excl, crit_v[6 - k])
            branches.append((f"Quiet_CritV7_y{ab.edges[v7_bp[k]][3]}", f_b, f_m, None, False))
            excl.extend([z3.Not(crit_v[k]), z3.Not(crit_v[6 - k])])
        branches.append((f"Quiet_CritV7_y{ab.edges[v7_bp[3]][3]}_mid", z3.And(no_af2, *excl, crit_v[3]), None, None, True))

        if carryin_p0:
            branches.append(("Retire_P0_bp", z3.Not(fbp), None, None, True))
        return branches

    # Step 1: Z3 Tautology Certification
    s_cert, _, _, F_c, _, lv_c, af2_c, *_ = build_fresh_pre_solver()
    br_cert = make_branches(F_c, lv_c, af2_c)
    all_disj = []
    for _, fb, fm, _, _ in br_cert:
        all_disj.append(fb)
        if fm is not None:
            all_disj.append(fm)
    s_cert.add(z3.Not(z3.Or(all_disj)))
    chk_part = s_cert.check()
    assert chk_part == z3.unsat, f"PARTITION NOT EXHAUSTIVE: {chk_part}!"
    print(
        f"[PartitionCert P0={carryin_p0} af={af_mode} D={D_force} eff={eff_d} C0={C0}+{max_cred} H={ab.H} R={R_act} bx={bx}] "
        f"Z3 CERTIFIED 100.000% EXHAUSTIVE TAUTOLOGY across {len(br_cert)} symmetry-reduced branches in {time.time()-t_start:.2f}s!",
        flush=True,
    )

    def solve_inner_exact(B0: set[int], W0: set[int], fixed_wc: int | None):
        B1 = B0 | {bp}
        if fixed_wc is not None:
            if fixed_wc in B1 or fixed_wc in W0:
                return None
            loc_c = [fixed_wc]
            allow_vac = False
        else:
            loc_c = [c for c in act_cells if c != bp and c not in B1 and c not in W0]
            allow_vac = True

        ed_p = [
            pid for pid in act_pids
            if ab.cand_pairs[pid][0] not in (B1 | W0) and ab.cand_pairs[pid][1] not in (B1 | W0)
            and any(
                ab.cand_pairs[pid][0] in edge_sets[ei] and ab.cand_pairs[pid][1] in edge_sets[ei]
                and not (W0 & edge_sets[ei]) and bool(B1 & edge_sets[ei])
                for ei in range(len(ab.edges))
            )
        ]
        ed_set = set(ed_p)
        paired_cand_cells = {x for pid in ed_p for x in ab.cand_pairs[pid]}
        si = z3.SolverFor("QF_FD")
        wv = {c: z3.Bool(f"wi_{c}") for c in loc_c}
        wf = z3.Bool("wi_vac") if allow_vac else z3.BoolVal(False)
        si.add(z3.PbEq([(wv[c], 1) for c in loc_c] + ([(wf, 1)] if allow_vac else []), 1))
        P1v = {}
        for pid in ed_p:
            u, v = ab.cand_pairs[pid]
            pv = z3.Bool(f"p1_{pid}")
            if u in wv:
                si.add(z3.Implies(wv[u], z3.Not(pv)))
            if v in wv:
                si.add(z3.Implies(wv[v], z3.Not(pv)))
            att_e = [
                z3.Not(z3.Or([wv[c] for c in ab.edges[ei][2] if c in wv])) if any(c in wv for c in ab.edges[ei][2]) else z3.BoolVal(True)
                for ei in range(len(ab.edges))
                if pid in ab.edge_cover_pairs[ei] and not (W0 & edge_sets[ei]) and bool(B1 & edge_sets[ei])
            ]
            si.add(z3.Implies(pv, z3.Or(att_e)) if att_e else z3.Not(pv))
            P1v[pid] = pv
        for c in loc_c:
            inc = [P1v[pid] for pid in ab.cell_pairs[c] if pid in ed_set]
            if inc:
                si.add(z3.PbLe([(wv[c], 1)] + [(x, 1) for x in inc], 1))
        if win_pair_cap > 0:
            for k in range(len(win_e4_ids)):
                rp = [(P1v[pid], 1) for pid in win_res_pids[k] if pid in ed_set]
                if len(rp) > win_pair_cap:
                    si.add(z3.PbLe(rp, win_pair_cap))

        F1v = {}
        for c in range(ab.N):
            if c in B1 or c in W0:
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

        lv1_map, af2_1, af3_1, ale3_1, ef4_1 = {}, {}, {}, {}, {}
        for idx, kind, cs, _, _ in ab.edges:
            if W0 & edge_sets[idx]:
                lv1_map[idx] = af2_1[idx] = af3_1[idx] = ale3_1[idx] = ef4_1[idx] = z3.BoolVal(False)
                continue
            bc1 = len(B1 & edge_sets[idx])
            w_in_e = [wv[c] for c in cs if c in wv]
            dl = w_in_e + [P1v[pid] for pid in ab.edge_cover_pairs[idx] if pid in ed_set]
            lb = z3.Bool(f"ilv_{idx}")
            si.add(lb == (z3.Not(z3.Or(dl)) if dl else z3.BoolVal(True)))
            lv1_map[idx] = lb
            emp_cs = [c for c in cs if c not in B1 and c not in W0]
            req_f = 4 if kind == "V7" else 2
            if len(emp_cs) < req_f:
                si.add(z3.Not(lb))
                af2_1[idx] = af3_1[idx] = ale3_1[idx] = ef4_1[idx] = z3.BoolVal(False)
                continue
            min_f_live = sum(1 for c in emp_cs if c not in paired_cand_cells)
            fl = [(F1v[c], 1) for c in emp_cs]
            if min_f_live < req_f:
                si.add(z3.Implies(lb, z3.PbGe(fl, req_f)))
            if kind == "V7":
                af2_1[idx] = af3_1[idx] = ale3_1[idx] = ef4_1[idx] = z3.BoolVal(False)
                continue
            if af_mode == "real-b":
                if bc1 == 0:
                    af2_1[idx] = af3_1[idx] = ale3_1[idx] = z3.BoolVal(False)
                    ef4_1[idx] = lb
                elif bc1 == 1:
                    af2_1[idx] = ef4_1[idx] = z3.BoolVal(False)
                    af3_1[idx] = ale3_1[idx] = lb
                elif bc1 == 2:
                    af3_1[idx] = ef4_1[idx] = z3.BoolVal(False)
                    af2_1[idx] = ale3_1[idx] = lb
                else:
                    si.add(z3.Not(lb))
                    af2_1[idx] = af3_1[idx] = ale3_1[idx] = ef4_1[idx] = z3.BoolVal(False)
            else:
                if bc1 == 0:
                    af2_1[idx] = af3_1[idx] = ale3_1[idx] = z3.BoolVal(False)
                    b4 = z3.Bool(f"ief4_{idx}")
                    si.add(b4 == z3.And(lb, z3.PbEq(fl, 4)))
                    ef4_1[idx] = b4
                else:
                    ef4_1[idx] = z3.BoolVal(False)
                    b3 = z3.Bool(f"ile3_{idx}")
                    si.add(b3 == z3.And(lb, z3.PbLe(fl, 3)))
                    b2 = z3.Bool(f"ib2_{idx}")
                    si.add(b2 == z3.And(lb, z3.PbEq(fl, 2)))
                    f3 = z3.Bool(f"ief3_{idx}")
                    si.add(f3 == z3.And(lb, z3.PbEq(fl, 3)))
                    af2_1[idx], af3_1[idx], ale3_1[idx] = b2, f3, b3

        si_layers = build_horn_layers(si, F1v, af2_1, af3_1, ef4_1, P1v, ed_set, "si")
        uf1 = build_uf_from_layer(si, F1v, si_layers[eff_d], "si")
        for idx in v7_ids:
            if not z3.is_false(lv1_map[idx]):
                cs = ab.edges[idx][2]
                ufl = [(uf1[c], 1) for c in cs if not z3.is_false(uf1[c])]
                si.add(z3.Not(lv1_map[idx]) if len(ufl) < 3 else z3.Implies(lv1_map[idx], z3.PbGe(ufl, 3)))

        for k, eids in enumerate(win_e4_ids):
            pt = [(af2_1[e], 2) for e in eids if not z3.is_false(af2_1[e])] + [(af3_1[e], 1) for e in eids if not z3.is_false(af3_1[e])]
            if sum(w for _, w in pt) <= C0:
                continue
            rp_l = [P1v[pid] for pid in win_res_pids[k] if pid in ed_set]
            si.add(z3.PbLe(pt, C0 + max_cred))
            si.add(z3.PbLe(pt + [(z3.Not(r), 1) for r in rp_l], C0 + len(rp_l)))

        si_top = si_layers[D_force]
        for i1, i2, c_sh, bps in inter_pairs:
            l1, l2 = si_top[(i1, c_sh)], si_top[(i2, c_sh)]
            if not (z3.is_false(l1) or z3.is_false(l2)):
                br = z3.Or([P1v[p] for p in bps if p in ed_set]) if (ed_set & set(bps)) else z3.BoolVal(False)
                si.add(z3.Implies(z3.And(l1, l2), br))
        for ea, eb, ed, vab, vad, vbd, bps_tri in tri4_bodies:
            if not any(z3.is_false(x) for x in (ale3_1[ea], ale3_1[eb], ale3_1[ed], F1v[vab], F1v[vad], F1v[vbd])):
                br = z3.Or([P1v[p] for p in bps_tri if p in ed_set]) if (ed_set & set(bps_tri)) else z3.BoolVal(False)
                si.add(z3.Implies(z3.And(ale3_1[ea], ale3_1[eb], ale3_1[ed], F1v[vab], F1v[vad], F1v[vbd]), br))

        si.push()
        for p in ed_p:
            si.add(z3.Not(P1v[p]))
        if fixed_wc is None:
            si.push()
            for c in loc_c:
                if abs(c // W - ab.cy) > 3:
                    si.add(z3.Not(wv[c]))
            if si.check() == z3.sat:
                mi = si.model()
                wc = next((c for c in loc_c if z3.is_true(mi.eval(wv[c], model_completion=True))), None)
                si.pop()
                si.pop()
                return wc, set()
            si.pop()
        if si.check() == z3.sat:
            mi = si.model()
            wc = next((c for c in loc_c if z3.is_true(mi.eval(wv[c], model_completion=True))), None)
            si.pop()
            return wc, set()
        si.pop()

        if ed_p:
            si.push()
            si.add(z3.PbLe([(P1v[p], 1) for p in ed_p], 1))
            for p in ed_p:
                u, v = ab.cand_pairs[p]
                if abs(u // W - v // W) > 2:
                    si.add(z3.Not(P1v[p]))
            if si.check() == z3.sat:
                mi = si.model()
                wc = next((c for c in loc_c if z3.is_true(mi.eval(wv[c], model_completion=True))), None)
                A_set = {p for p in ed_p if z3.is_true(mi.eval(P1v[p], model_completion=True))}
                si.pop()
                return wc, A_set
            si.pop()

        for cap_p in (1, 2, 4, 8):
            si.push()
            if ed_p:
                si.add(z3.PbLe([(P1v[p], 1) for p in ed_p], cap_p))
            if si.check() == z3.sat:
                mi = si.model()
                wc = next((c for c in loc_c if z3.is_true(mi.eval(wv[c], model_completion=True))), None)
                A_set = {p for p in ed_p if z3.is_true(mi.eval(P1v[p], model_completion=True))}
                si.pop()
                return wc, A_set
            si.pop()
        return None

    total_templates = 0
    max_A_global = 0
    bp_edges_set = set(cell_to_edges[bp])
    bp_e4_set = bp_edges_set & e4_set
    indices = branch_filter if branch_filter is not None else list(range(len(br_cert)))

    for b_idx in indices:
        tb = time.time()
        (
            s, B_v, W_v, F_v, P0_v, lv, af2, af3, ale3, ef4,
            no_w_pre, has_b_pre, board_b2, board_b1, board_b0, board_bge1,
            pre_layers, unarmed_pre, pre_top,
        ) = build_fresh_pre_solver()
        b_name, f_branch, _, fixed_wc, self_mir = make_branches(F_v, lv, af2)[b_idx]
        s.add(f_branch)

        # Pure board-stone empty cell indicators ~B_v[c] & ~W_v[c]
        emp0 = [F_v[c] if not carryin_p0 else z3.And(z3.Not(B_v[c]), z3.Not(W_v[c])) for c in range(ab.N)]
        bp_b2, bp_b1, bp_bge1 = {}, {}, {}
        for idx in bp_e4_set:
            cs = ab.edges[idx][2]
            bl_other = [(B_v[c], 1) for c in cs if c != bp]
            b2, b1, bg = z3.Bool(f"bpb2_{idx}"), z3.Bool(f"bpb1_{idx}"), z3.Bool(f"bpbg_{idx}")
            s.add(b2 == z3.And(no_w_pre[idx], z3.PbEq(bl_other, 1)))
            s.add(b1 == z3.And(no_w_pre[idx], z3.PbEq(bl_other, 0)))
            s.add(bg == no_w_pre[idx])
            bp_b2[idx], bp_b1[idx], bp_bge1[idx] = b2, b1, bg

        blocked_keys = set()

        def block_exact_tau(tag: str, wc: int | None, P1_set: set[int]) -> None:
            if win_pair_cap > 0:
                for k in range(len(win_e4_ids)):
                    if sum(1 for pid in P1_set if pid in win_res_pids[k]) > win_pair_cap:
                        return
            key = (wc, frozenset(P1_set))
            if key in blocked_keys:
                return
            blocked_keys.add(key)
            p1_cells = {x for pid in P1_set for x in ab.cand_pairs[pid]}
            conds = []
            if wc is not None:
                conds.append(emp0[wc])
            for pid in P1_set:
                u, v = ab.cand_pairs[pid]
                conds.extend([emp0[u], emp0[v]])
                cov_a = [
                    z3.And(no_w_pre[e], z3.BoolVal(True) if bp in edge_sets[e] else has_b_pre[e])
                    for e in range(len(ab.edges))
                    if pid in ab.edge_cover_pairs[e] and (wc is None or wc not in edge_sets[e])
                ]
                conds.append(z3.Or(cov_a) if cov_a else z3.BoolVal(False))

            chg = {bp} | p1_cells | ({wc} if wc is not None else set())
            F_post = {c: (z3.BoolVal(False) if c in chg else emp0[c]) for c in range(ab.N)}
            dead_post = {
                idx for idx in range(len(ab.edges))
                if (wc is not None and wc in edge_sets[idx]) or any(pid in P1_set for pid in ab.edge_cover_pairs[idx])
            }
            te_all = {idx for idx in range(len(ab.edges)) if idx not in dead_post and bool(edge_sets[idx] & ({bp} | p1_cells))}
            te_e4 = te_all & e4_set

            af2_1, af3_1, ale3_1, ef4_1 = {}, {}, {}, {}
            for idx, kind, cs, _, _ in ab.edges:
                if kind == "V7":
                    if idx not in dead_post and (carryin_p0 or idx in te_all):
                        fl1 = [(F_post[c], 1) for c in cs if not z3.is_false(F_post[c])]
                        conds.append(z3.Not(no_w_pre[idx]) if len(fl1) < 4 else z3.Implies(no_w_pre[idx], z3.PbGe(fl1, 4)))
                    continue
                if idx in dead_post:
                    af2_1[idx] = af3_1[idx] = ale3_1[idx] = ef4_1[idx] = z3.BoolVal(False)
                else:
                    if carryin_p0 or idx in te_e4:
                        fl1 = [(F_post[c], 1) for c in cs if not z3.is_false(F_post[c])]
                        conds.append(z3.Not(no_w_pre[idx]) if len(fl1) < 2 else z3.Implies(no_w_pre[idx], z3.PbGe(fl1, 2)))
                    if af_mode == "real-b":
                        if bp in edge_sets[idx]:
                            af2_1[idx], af3_1[idx], ale3_1[idx], ef4_1[idx] = bp_b2[idx], bp_b1[idx], bp_bge1[idx], z3.BoolVal(False)
                        else:
                            af2_1[idx], af3_1[idx], ale3_1[idx], ef4_1[idx] = board_b2[idx], board_b1[idx], board_bge1[idx], board_b0[idx]
                    else:
                        has_b1 = z3.BoolVal(True) if bp in edge_sets[idx] else has_b_pre[idx]
                        fl1 = [(F_post[c], 1) for c in cs if not z3.is_false(F_post[c])]
                        b2 = z3.Bool(f"p2_{tag}_{idx}")
                        f3 = z3.Bool(f"pf3_{tag}_{idx}")
                        b3 = z3.Bool(f"ple3_{tag}_{idx}")
                        b4 = z3.Bool(f"pf4_{tag}_{idx}")
                        s.add(b2 == z3.And(no_w_pre[idx], has_b1, z3.PbEq(fl1, 2)))
                        s.add(f3 == z3.And(no_w_pre[idx], has_b1, z3.PbEq(fl1, 3)))
                        s.add(b3 == z3.And(no_w_pre[idx], has_b1, z3.PbLe(fl1, 3)))
                        s.add(b4 == (z3.And(no_w_pre[idx], z3.PbEq(fl1, 4)) if len(fl1) == 4 else z3.BoolVal(False)))
                        af2_1[idx], af3_1[idx], ale3_1[idx], ef4_1[idx] = b2, f3, b3, b4

            base_l = pre_layers if (not carryin_p0 and af_mode == "real-b") else None
            bk_layers = build_horn_layers(s, F_post, af2_1, af3_1, ef4_1, None, P1_set, f"bk_{tag}", base_l)
            uf_post = build_uf_from_layer(
                s, F_post, bk_layers[eff_d], f"bk_{tag}",
                unarmed_pre if base_l is not None else None,
                pre_layers[eff_d] if base_l is not None else None,
                F_v if base_l is not None else None,
            )

            for idx in v7_ids:
                if idx in dead_post:
                    continue
                cs = ab.edges[idx][2]
                if (not carryin_p0) and (idx not in te_all) and all(uf_post[c] is unarmed_pre[c] for c in cs):
                    continue
                ufl = [(uf_post[c], 1) for c in cs if not z3.is_false(uf_post[c])]
                conds.append(z3.Not(no_w_pre[idx]) if len(ufl) < 3 else z3.Implies(no_w_pre[idx], z3.PbGe(ufl, 3)))

            for k, eids in enumerate(win_e4_ids):
                if (not carryin_p0) and not any(e in te_e4 for e in eids):
                    continue
                a_in_win = [pid for pid in P1_set if pid in win_res_pids[k]]
                pt = [(af2_1[e], 2) for e in eids if not z3.is_false(af2_1[e])] + [(af3_1[e], 1) for e in eids if not z3.is_false(af3_1[e])]
                cap_k = C0 + min(max_cred, len(a_in_win))
                if sum(w for _, w in pt) > cap_k:
                    conds.append(z3.PbLe(pt, cap_k))

            bk_top = bk_layers[D_force]
            for i1, i2, c_sh, bps in inter_pairs:
                if P1_set & set(bps):
                    continue
                l1, l2 = bk_top[(i1, c_sh)], bk_top[(i2, c_sh)]
                if (not carryin_p0) and (l1 is pre_top[(i1, c_sh)]) and (l2 is pre_top[(i2, c_sh)]):
                    continue
                if not (z3.is_false(l1) or z3.is_false(l2)):
                    conds.append(z3.Not(z3.And(l1, l2)))
            for ea, eb, ed, vab, vad, vbd, bps_tri in tri4_bodies:
                if (carryin_p0 or ea in te_e4 or eb in te_e4 or ed in te_e4) and not (P1_set & set(bps_tri)):
                    if not any(z3.is_false(x) for x in (ale3_1[ea], ale3_1[eb], ale3_1[ed], F_post[vab], F_post[vad], F_post[vbd])):
                        conds.append(z3.Not(z3.And(ale3_1[ea], ale3_1[eb], ale3_1[ed], F_post[vab], F_post[vad], F_post[vbd])))
            s.add(z3.Not(z3.And(conds)))

        if fixed_wc is not None:
            block_exact_tau("init_fw", fixed_wc, set())

        it_b, max_Ab = 0, 0
        closed = False
        for it in range(1, max_iters_per_branch + 1):
            if s.check() == z3.unsat:
                closed = True
                break
            m = s.model()
            B0 = {c for c in range(ab.N) if z3.is_true(m.eval(B_v[c], model_completion=True))}
            W0 = {c for c in range(ab.N) if z3.is_true(m.eval(W_v[c], model_completion=True))}
            P0 = {pid for pid in act_pids if z3.is_true(m.eval(P0_v[pid], model_completion=True))} if carryin_p0 else set()
            res = solve_inner_exact(B0, W0, fixed_wc)
            if res is None and fixed_wc is not None:
                res = solve_inner_exact(B0, W0, None)
            if res is None:
                hv0_pre, _ = _sym_has_0q_free_vcf(ab, edge_sets, B0, W0, P0, max_depth=14)
                hv1_pre, _ = _sym_has_0q_or_1q_free_vct(ab, edge_sets, B0, W0, P0, d0=14, d1=8)
                print(
                    f"[CE on branch {b_idx}:{b_name} at iter={it} ({time.time()-tb:.2f}s)] "
                    f"P0={carryin_p0} (|P0|={len(P0)}) af={af_mode} D={D_force} eff={eff_d} C0={C0}+{max_cred} bx={bx}",
                    flush=True,
                )
                print(f"  Pre 0q_VCF14={hv0_pre}, Pre 0q/1q_VCT(14,8)={hv1_pre}", flush=True)
                print("  B0 =", sorted(cxy(c) for c in B0), flush=True)
                print("  W0 =", sorted(cxy(c) for c in W0), flush=True)
                if P0:
                    print("  P0 =", [(cxy(ab.cand_pairs[p][0]), cxy(ab.cand_pairs[p][1])) for p in sorted(P0)], flush=True)
                return False
            wc, P1_set = res
            it_b += 1
            max_Ab = max(max_Ab, len(P1_set))
            max_A_global = max(max_A_global, len(P1_set))
            block_exact_tau(f"b{b_idx}_{it_b}a", wc, P1_set)
            if self_mir:
                wc_m = mir_c(wc) if wc is not None else None
                A_m = {mir_p(p) for p in P1_set}
                block_exact_tau(f"b{b_idx}_{it_b}b", wc_m, A_m)
            if progress_every > 0 and (it_b == 1 or it_b % progress_every == 0):
                print(
                    f"    [Progress {b_idx+1:2d}/{len(br_cert)} {b_name:24s}] "
                    f"iter={it_b:3d} templates={len(blocked_keys):3d} max|P1|={max_Ab} dt={time.time()-tb:6.2f}s",
                    flush=True,
                )
        if not closed:
            print(f"[Branch {b_idx}:{b_name} hit max_iters={max_iters_per_branch} without closing!]", flush=True)
            return False
        total_templates += len(blocked_keys)
        print(
            f"  [Branch {b_idx+1:2d}/{len(br_cert)} {b_name:24s}] UNSAT in {time.time()-tb:6.2f}s "
            f"(iters={it_b:3d}, templates={len(blocked_keys):3d}, max|P1|={max_Ab})",
            flush=True,
        )

    print(
        f"\n*** [100% ZERO-MASKING TAUTOLOGICAL-PARTITION UNIVERSAL UNSAT!!] ***\n"
        f"    P0={carryin_p0} af={af_mode} D={D_force} eff={eff_d} C0={C0}+{max_cred} H={ab.H} R={R_act} bx={bx} "
        f"branches_checked={len(indices)}/{len(br_cert)} total_templates={total_templates} max_|P1|={max_A_global} "
        f"elapsed={time.time()-t_start:.2f}s!",
        flush=True,
    )
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description="100% Zero-Masking Tautological-Partition Horn QF_FD 2-QBF Verifier")
    ap.add_argument("--D-force", type=int, default=7)
    ap.add_argument("--eff-d", type=int, default=7)
    ap.add_argument("--c0", type=int, default=3)
    ap.add_argument("--max-cred", type=int, default=2)
    ap.add_argument("--H0", type=int, default=8)
    ap.add_argument("--R", type=int, default=8)
    ap.add_argument("--bx", type=int, default=0)
    ap.add_argument("--carryin-p0", action="store_true")
    ap.add_argument("--af-mode", choices=["real-b", "fp"], default="real-b")
    ap.add_argument("--win-pair-cap", type=int, default=0)
    ap.add_argument("--branches", type=str, default="", help="Optional comma-separated 0-based branch indices")
    ap.add_argument("--max-iters", type=int, default=500)
    ap.add_argument("--progress-every", type=int, default=10)
    args = ap.parse_args()
    b_filt = [int(x) for x in args.branches.split(",") if x.strip()] if args.branches.strip() else None
    ok = run_partition_horn_2qbf(
        D_force=args.D_force,
        eff_d=args.eff_d,
        C0=args.c0,
        max_cred=args.max_cred,
        H0=args.H0,
        R_act=args.R,
        bx=args.bx,
        carryin_p0=args.carryin_p0,
        af_mode=args.af_mode,
        win_pair_cap=args.win_pair_cap,
        branch_filter=b_filt,
        max_iters_per_branch=args.max_iters,
        progress_every=args.progress_every,
    )
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
