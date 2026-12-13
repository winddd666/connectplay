"""Targeted Z3 + C++ CEGAR for W12_TRUE and >=46/48 relaxations under 1D periodic cuts B_k = {kL <= t < (k+1)L}.

Tests BOTH Period-1 (identical blocks) and Period-2 (alternating A/B blocks) for L in {2,3,4,5,6,8,10}.
For a given strip base model (W12_TRUE or 46/48 relaxations):
  - Every physical 7-in-a-row orbit whose base-model target lies COMPLETELY INSIDE a single block B_k
    uses that internal hard target (or may be skipped if --allow-internal-skip).
  - Every physical 7-in-a-row orbit whose base-model target STRADDLES a cut t = k*L (or is uncovered by
    a relaxed base model) is given ALL exact Z^2 block-piece options:
      * Hard(i) for any block intersection of size >= min_hard
      * Soft(i, j) for any two distinct block intersections of size >= min_soft (within-strip or cross-strip)
      * Skip (cost = 1 orbit)
Saves exact JSON results (WHITE with full assignments + H/S, or UNSAT with verified attack DAGs) immediately!
"""
import argparse
import json
import time
from collections import Counter, defaultdict
import z3

from cegar_p1 import (
    DIRECTIONS,
    PersistentSolver,
    block_to_cell,
    cell_to_block,
    minimize_core,
    verify_dag,
)

# Base strip models on width-12 S_0 = {0 <= x - 2y <= 11}
BASE_MODELS = {
    "W12_TRUE": {
        "H":  [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
        "D+": [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
        "V":  [(0,2,4,6), (1,3,5,7), (4,6,8,10), (5,7,9,11)],
        "D-": [(0,3,6,9), (1,4,7,10), (2,5,8,11)],
    },
    # 46/48: widen H 89ab -> 789ab and D+ 89ab -> 789ab (eliminates 2 of the 4 (2+2) H/D+ splits!)
    "W12_46_WIDE_HD": {
        "H":  [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (7,8,9,10,11)],
        "D+": [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (7,8,9,10,11)],
        "V":  [(0,2,4,6), (1,3,5,7), (4,6,8,10), (5,7,9,11)],
        "D-": [(0,3,6,9), (1,4,7,10), (2,5,8,11)],
    },
    # 46/48: widen H 0123 -> 01234 and H 89ab -> 789ab (eliminates BOTH H (2+2) splits!)
    "W12_46_WIDE_H2": {
        "H":  [(0,1,2,3,4), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (7,8,9,10,11)],
        "D+": [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
        "V":  [(0,2,4,6), (1,3,5,7), (4,6,8,10), (5,7,9,11)],
        "D-": [(0,3,6,9), (1,4,7,10), (2,5,8,11)],
    },
    # 46/48: drop two 7-cell targets H(1..7) and D+(1..7) -> no, better: drop V(5,7,9,11)?? Wait V drop loses 3 orbits (45/48).
    # What about widening D+ 0123 -> 01234 and D+ 89ab -> 789ab?
    "W12_46_WIDE_DP2": {
        "H":  [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
        "D+": [(0,1,2,3,4), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (7,8,9,10,11)],
        "V":  [(0,2,4,6), (1,3,5,7), (4,6,8,10), (5,7,9,11)],
        "D-": [(0,3,6,9), (1,4,7,10), (2,5,8,11)],
    },
    # 44/48 (for control): widen all 4 edge 4-cells H/D+ to 5-cells (loses 4/48 -> 44/48, only if we recover some!)
    # Actually 46/48: widen V? V 4-cells are 0246,1357,468a,579b. What about 5-cell V: 02468 covers 2 orbits instead of 3 (loses 1 orbit)!
    "W12_46_WIDE_V2": {
        "H":  [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
        "D+": [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
        "V":  [(0,2,4,6,8), (1,3,5,7,9), (4,6,8,10), (5,7,9,11)],
        "D-": [(0,3,6,9), (1,4,7,10), (2,5,8,11)],
    },
}


def build_orbits_and_base(L, period, base_name):
    """Enumerate all 48*L*period orbits mod Z(12,0) + Z(2*period*L, period*L).
    Identify which orbits are covered by an INTERNAL base-model target (completely inside one block).
    """
    base = BASE_MODELS[base_name]
    orbits = []
    # Precompute all internal target masks for each block type (identical for all blocks in period-1/2)
    # Wait: an internal target of base in strip m, block k is a subset of cells of an orbit!
    # Let's check for each orbit whether any of its strip intersections contains a base pattern
    # that lies completely within ONE block!
    dir_map = dict(DIRECTIONS)
    for dname, (dx, dy) in DIRECTIONS:
        pats = [frozenset(p) for p in base[dname]]
        for k0 in range(period):
            for t in range(L):
                for r in range(12):
                    x0, y0 = block_to_cell(0, k0, t, r, L)
                    cells = [(x0 + i * dx, y0 + i * dy) for i in range(7)]
                    # Group by strip m, and by block (m, k)
                    by_strip = defaultdict(list)
                    by_block = defaultdict(list)
                    for cx, cy in cells:
                        bk, tr = cell_to_block(cx, cy, L)
                        by_strip[bk[0]].append((bk, tr))
                        by_block[bk].append(tr)

                    # Check if ANY base pattern matches a subset of cells in ONE single block!
                    internal_cover = None  # (btype, mask)
                    for m_strip, items in by_strip.items():
                        r_to_item = {tr[1]: (bk, tr) for bk, tr in items}
                        rs = frozenset(r_to_item.keys())
                        for pat in pats:
                            if pat <= rs:
                                bks = {r_to_item[pr][0] for pr in pat}
                                if len(bks) == 1:
                                    bk = next(iter(bks))
                                    btype = bk[1] % period
                                    mask = sum(1 << (12 * r_to_item[pr][1][0] + pr) for pr in pat)
                                    # Prefer largest internal pattern if multiple
                                    if internal_cover is None or mask.bit_count() > internal_cover[1].bit_count():
                                        internal_cover = (btype, mask)

                    pieces = []
                    for bk, trs in sorted(by_block.items()):
                        btype = bk[1] % period
                        mask = sum(1 << (12 * lt + lr) for lt, lr in trs)
                        pieces.append((bk, btype, mask, tuple(sorted(trs))))

                    orbits.append({
                        "id": len(orbits),
                        "dir": dname,
                        "start_k_tr": (k0, t, r),
                        "start_xy": (x0, y0),
                        "cells_xy": cells,
                        "pieces": pieces,
                        "internal_cover": internal_cover,
                    })
    return orbits


def run_cut_cegar(L, period, base_name, max_skips, min_hard=2, min_soft=1, strip_only=False,
                  allow_internal_skip=False, node_limit=500000, max_iters=1500, out_path=""):
    N = 12 * L
    orbits = build_orbits_and_base(L, period, base_name)
    internal_orbits = [o for o in orbits if o["internal_cover"] is not None]
    free_orbits = [o for o in orbits if o["internal_cover"] is None]

    # Collect fixed internal hard masks per block type
    fixed_H = [set() for _ in range(period)]
    if not allow_internal_skip:
        for o in internal_orbits:
            bt, m = o["internal_cover"]
            fixed_H[bt].add(m)

    # First check if fixed_H ALONE is already BLACK!
    solver = PersistentSolver()
    for bt in range(period):
        raw = sorted(fixed_H[bt], key=lambda m: (m.bit_count(), m))
        H_min = []
        for hm in raw:
            if not any((p & hm) == p for p in H_min):
                H_min.append(hm)
        v, n, edges, dags = solver.query_with_dag(N, H_min, [], limit_k=0, node_limit=node_limit, emit_proof=1)
        if v == "BLACK":
            verify_dag(edges, dags)
            print(f"[INTERNAL BLACK!] {base_name} P{period} L={L} block {bt}: fixed_H ({len(H_min)} edges) ALREADY BLACK in {n}n!", flush=True)
            if out_path:
                with open(out_path, "w") as f:
                    json.dump({
                        "status": "UNSAT_INTERNAL", "base": base_name, "L": L, "period": period,
                        "max_skips": max_skips, "H_internal": H_min, "dag": dags, "nodes": n,
                    }, f)
            solver.close()
            return "UNSAT_INTERNAL"
        print(f"  [{base_name} P{period} L={L}] block {bt} internal |H|={len(H_min)} -> {v} ({n}n), free_orbits={len(free_orbits)}/{len(orbits)}", flush=True)

    s = z3.Solver()
    s.set("phase_selection", 0)

    hard_sources = [defaultdict(list) for _ in range(period)]
    soft_sources = [defaultdict(list) for _ in range(period)]
    opt_vars = []
    skip_vars = []

    active_orbits = orbits if allow_internal_skip else free_orbits
    for o in active_orbits:
        oid = o["id"]
        o_opts = []
        if o["internal_cover"] is not None:
            bt, mask = o["internal_cover"]
            v = z3.Bool(f"o{oid}_INT")
            o_opts.append((v, "H", (-1, bt, mask)))
            hard_sources[bt][mask].append(v)
        else:
            pieces = o["pieces"]
            seen_h = set()
            for idx, (bk, bt, mask, trs) in enumerate(pieces):
                if len(trs) >= min_hard and (bt, mask) not in seen_h:
                    seen_h.add((bt, mask))
                    v = z3.Bool(f"o{oid}_H{idx}")
                    o_opts.append((v, "H", (idx, bt, mask)))
                    hard_sources[bt][mask].append(v)
            seen_s = set()
            for i in range(len(pieces)):
                if len(pieces[i][3]) < min_soft:
                    continue
                for j in range(i + 1, len(pieces)):
                    if len(pieces[j][3]) < min_soft:
                        continue
                    if strip_only and pieces[i][0][0] != pieces[j][0][0]:
                        continue
                    bt1, m1 = pieces[i][1], pieces[i][2]
                    bt2, m2 = pieces[j][1], pieces[j][2]
                    key = tuple(sorted([(bt1, m1), (bt2, m2)]))
                    if key in seen_s:
                        continue
                    seen_s.add(key)
                    v = z3.Bool(f"o{oid}_S{i}_{j}")
                    o_opts.append((v, "S", (i, j, bt1, m1, bt2, m2)))
                    if bt1 == bt2 and m1 == m2:
                        soft_sources[bt1][m1].append((v, 2))
                    else:
                        soft_sources[bt1][m1].append((v, 1))
                        soft_sources[bt2][m2].append((v, 1))
        sv = z3.Bool(f"o{oid}_SKIP")
        skip_vars.append(sv)
        opt_vars.append((o, o_opts, sv))
        s.add(z3.Or([v for v, _, _ in o_opts] + [sv]))

    if max_skips == 0:
        for sv in skip_vars:
            s.add(z3.Not(sv))
    else:
        s.add(z3.AtMost(*skip_vars, max_skips))

    use_H = [{} for _ in range(period)]
    for bt in range(period):
        # Include fixed internal masks as always-true constants
        for fm in fixed_H[bt]:
            use_H[bt][fm] = z3.BoolVal(True)
        for m, vs in hard_sources[bt].items():
            if m in use_H[bt]:
                continue
            uh = z3.Bool(f"H{bt}_{m:x}")
            for v in vs:
                s.add(z3.Implies(v, uh))
            s.add(z3.Implies(uh, z3.Or(vs)))
            use_H[bt][m] = uh
        # 1-step necessary vertex constraint
        for v_idx in range(N):
            vb = 1 << v_idx
            h2s = [uh for hm, uh in use_H[bt].items() if hm.bit_count() == 2 and (hm & vb)]
            s1s = []
            for v, mult in soft_sources[bt].get(vb, []):
                if mult >= 2:
                    s.add(z3.Not(v))
                else:
                    s1s.append(v)
            comb = h2s + s1s
            if len(comb) > 1:
                s.add(z3.AtMost(*comb, 1))

    hard_sub_cache = [{} for _ in range(period)]
    def has_hard_sub(bt, mask):
        if mask not in hard_sub_cache[bt]:
            subs = [uh for hm, uh in use_H[bt].items() if (hm & mask) == hm]
            if any(z3.is_true(x) for x in subs):
                hard_sub_cache[bt][mask] = z3.BoolVal(True)
            else:
                hard_sub_cache[bt][mask] = z3.Or(subs) if subs else z3.BoolVal(False)
        return hard_sub_cache[bt][mask]

    def has_soft_ge(bt, mask, k):
        terms = soft_sources[bt].get(mask, [])
        if not terms:
            return z3.BoolVal(False)
        if k == 1:
            return z3.Or([v for v, _ in terms])
        if all(w == 1 for _, w in terms):
            return z3.AtLeast(*[v for v, _ in terms], k)
        return z3.PbGe(terms, k)

    t0 = time.time()
    proof_cores = []
    budget_candidates = 0

    for it in range(1, max_iters + 1):
        if s.check() == z3.unsat:
            dt = time.time() - t0
            print(f"[UNSAT] {base_name} P{period} L={L} skips<={max_skips} (minH={min_hard},minS={min_soft}) in {it-1} iters ({dt:.2f}s), cores={len(proof_cores)}, budget_cands={budget_candidates}", flush=True)
            if out_path:
                with open(out_path, "w") as f:
                    json.dump({
                        "status": "UNSAT" if budget_candidates == 0 else "UNSAT_WITH_BUDGET_SKIPS",
                        "base": base_name, "L": L, "period": period, "N": N, "orbits": len(orbits),
                        "max_skips": max_skips, "min_hard": min_hard, "min_soft": min_soft,
                        "strip_only": strip_only, "allow_internal_skip": allow_internal_skip,
                        "iterations": it - 1, "elapsed_sec": dt,
                        "budget_candidates": budget_candidates,
                        "cores": proof_cores,
                    }, f)
            solver.close()
            return "UNSAT"

        model = s.model()
        Hs = [set(fixed_H[bt]) for bt in range(period)]
        Ss = [[] for _ in range(period)]
        skips = 0
        chosen_assign = []
        for o, o_opts, sv in opt_vars:
            true_opts = [(v, k, d) for v, k, d in o_opts if z3.is_true(model.eval(v, model_completion=True))]
            if true_opts:
                true_opts.sort(key=lambda item: (0 if item[1] == "H" else 1, -(item[2][2].bit_count() if item[1] == "H" else (item[2][3].bit_count() + item[2][5].bit_count()))))
                _, kind, data = true_opts[0]
                if kind == "H":
                    Hs[data[1]].add(data[2])
                else:
                    Ss[data[2]].append(data[3])
                    Ss[data[4]].append(data[5])
                chosen_assign.append((o, kind, data))
            else:
                skips += 1
                chosen_assign.append((o, "SKIP", None))

        H_clean = []
        for bt in range(period):
            raw = sorted(Hs[bt], key=lambda m: (m.bit_count(), m))
            hc = []
            for hm in raw:
                if not any((p & hm) == p for p in hc):
                    hc.append(hm)
            H_clean.append(hc)
            Ss[bt].sort()

        verdicts = []
        nodes_list = []
        blocked = False
        for bt in range(period):
            v, n, edges, dags = solver.query_with_dag(N, H_clean[bt], Ss[bt], limit_k=0, node_limit=node_limit, emit_proof=1)
            if v == "BUDGET_EXCEEDED":
                v2, n2, edges2, dags2 = solver.query_with_dag(N, H_clean[bt], Ss[bt], limit_k=10, node_limit=node_limit, emit_proof=1)
                if v2 == "BLACK":
                    v, n, edges, dags = v2, n2, edges2, dags2
                else:
                    print(f"  [iter {it}] PROMISING CANDIDATE! {base_name} P{period} L={L} bt={bt} survived 500k + k10! |H|={len(H_clean[bt])} |S|={len(Ss[bt])} skips={skips}. Testing 5M exact...", flush=True)
                    v, n, edges, dags = solver.query_with_dag(N, H_clean[bt], Ss[bt], limit_k=0, node_limit=5000000, emit_proof=1)
            verdicts.append(v)
            nodes_list.append(n)
            if v == "BLACK":
                used = verify_dag(edges, dags)
                H_c = [H_clean[bt][idx] for idx in sorted(used) if idx < len(H_clean[bt])]
                S_c = [Ss[bt][idx - len(H_clean[bt])] for idx in sorted(used) if idx >= len(H_clean[bt])]
                H_m, S_m, _, d_m = minimize_core(solver, N, H_c, S_c)
                conj = [has_hard_sub(bt, hm) for hm in H_m]
                for sm, cnt in Counter(S_m).items():
                    conj.append(has_soft_ge(bt, sm, cnt))
                s.add(z3.Not(z3.And(conj)))
                proof_cores.append({"iter": it, "block": bt, "H": H_m, "S": S_m, "dag": d_m})
                blocked = True

        if all(v == "WHITE" for v in verdicts):
            dt = time.time() - t0
            cov = len(orbits) - skips
            print(f"\n[!!! BREAKTHROUGH WHITE !!!] {base_name} P{period} L={L} covered={cov}/{len(orbits)} ({cov/len(orbits):.6f}) |H|={[len(h) for h in H_clean]} |S|={[len(x) for x in Ss]} nodes={nodes_list} in {it} iters ({dt:.2f}s)!", flush=True)
            full_assign = []
            if not allow_internal_skip:
                for o in internal_orbits:
                    bt, mask = o["internal_cover"]
                    full_assign.append({
                        "orbit_id": o["id"], "dir": o["dir"], "start_xy": o["start_xy"],
                        "cells_xy": o["cells_xy"], "type": "H_INTERNAL", "block": bt, "mask": mask,
                    })
            for o, kind, data in chosen_assign:
                full_assign.append({
                    "orbit_id": o["id"], "dir": o["dir"], "start_xy": o["start_xy"],
                    "cells_xy": o["cells_xy"],
                    "pieces": [(list(bk), bt, m, [list(tr) for tr in trs]) for bk, bt, m, trs in o["pieces"]],
                    "type": kind, "data": list(data) if data is not None else None,
                })
            if out_path:
                with open(out_path, "w") as f:
                    json.dump({
                        "status": "WHITE", "base": base_name, "L": L, "period": period,
                        "N": N, "orbits": len(orbits), "skips": skips, "covered": cov,
                        "H": H_clean, "S": Ss, "assignments": full_assign,
                        "solver_nodes": nodes_list, "elapsed_sec": dt,
                    }, f, indent=2)
            solver.close()
            return "WHITE"

        if not blocked:
            budget_candidates += 1
            print(f"  [iter {it}] SURVIVED 5M EXACT! {base_name} P{period} L={L} {verdicts} skips={skips} |H|={[len(h) for h in H_clean]} |S|={[len(x) for x in Ss]}", flush=True)
            if out_path:
                with open(f"{out_path}.cand{budget_candidates}.json", "w") as f:
                    json.dump({"base": base_name, "L": L, "period": period, "N": N, "skips": skips, "covered": len(orbits)-skips, "orbits": len(orbits), "H": H_clean, "S": Ss}, f)
            for bt in range(period):
                if verdicts[bt] == "BUDGET_EXCEEDED":
                    conj = [has_hard_sub(bt, hm) for hm in H_clean[bt]]
                    for sm, cnt in Counter(Ss[bt]).items():
                        conj.append(has_soft_ge(bt, sm, cnt))
                    s.add(z3.Not(z3.And(conj)))

        if it <= 10 or it % 25 == 0:
            print(f"  [iter {it:4d}] {base_name} P{period} L={L} {verdicts} nodes={nodes_list} |H|={[len(h) for h in H_clean]} |S|={[len(x) for x in Ss]} skips={skips} ({time.time()-t0:.1f}s)", flush=True)

    solver.close()
    return "LIMIT"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--L", type=int, required=True)
    ap.add_argument("--period", type=int, default=1)
    ap.add_argument("--base", type=str, default="W12_TRUE")
    ap.add_argument("--max-skips", type=int, required=True)
    ap.add_argument("--min-hard", type=int, default=2)
    ap.add_argument("--min-soft", type=int, default=1)
    ap.add_argument("--strip-only", action="store_true")
    ap.add_argument("--allow-internal-skip", action="store_true")
    ap.add_argument("--node-limit", type=int, default=500000)
    ap.add_argument("--max-iters", type=int, default=1500)
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()
    run_cut_cegar(
        args.L, args.period, args.base, args.max_skips,
        min_hard=args.min_hard, min_soft=args.min_soft,
        strip_only=args.strip_only, allow_internal_skip=args.allow_internal_skip,
        node_limit=args.node_limit, max_iters=args.max_iters, out_path=args.out,
    )


if __name__ == "__main__":
    main()
