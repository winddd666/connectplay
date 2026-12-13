"""Upgraded Z3 + C++ CEGAR for W12_TRUE and >=46/48 relaxations under 1D periodic cuts B_k = {kL <= t < (k+1)L}.

Features:
  - Period-1 identical blocks and Period-2 alternating A/B blocks
  - Multi-core disjoint extraction (extract_disjoint_cores) for 5x faster UNSAT convergence
  - Exact half-turn block symmetry (t, r) -> (L-1-t, 11-r) on symmetric P1 models
  - Optional --max-soft-orbits cap for clean breakthrough hunting (omit for exact UNSAT!)
  - Optional --no-soft (pure hard targets only)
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
from fast_cegar import extract_disjoint_cores, half_turn_mask
from w12_cut_cegar import BASE_MODELS, build_orbits_and_base

SYMMETRIC_BASES = {"W12_TRUE", "W12_46_WIDE_H2", "W12_46_WIDE_DP2"}


def run_cut_cegar_v2(
    L, period, base_name, max_skips, min_hard=2, min_soft=1, strip_only=False,
    no_soft=False, max_soft_orbits=-1, allow_internal_skip=False,
    node_limit=500000, max_iters=3000, out_path="",
):
    N = 12 * L
    orbits = build_orbits_and_base(L, period, base_name)
    internal_orbits = [o for o in orbits if o["internal_cover"] is not None]
    free_orbits = [o for o in orbits if o["internal_cover"] is None]
    use_sym = (period == 1 and base_name in SYMMETRIC_BASES)

    fixed_H = [set() for _ in range(period)]
    if not allow_internal_skip:
        for o in internal_orbits:
            bt, m = o["internal_cover"]
            fixed_H[bt].add(m)

    solver = PersistentSolver()
    for bt in range(period):
        raw = sorted(fixed_H[bt], key=lambda m: (m.bit_count(), m))
        H_min = []
        for hm in raw:
            if not any((p & hm) == p for p in H_min):
                H_min.append(hm)
        v, n, edges, dags = solver.query_with_dag(N, H_min, [], limit_k=0, node_limit=min(node_limit, 100000), emit_proof=1)
        if v == "BLACK":
            verify_dag(edges, dags)
            print(f"[INTERNAL BLACK!] {base_name} P{period} L={L} bt={bt} ({len(H_min)} edges) in {n}n!", flush=True)
            if out_path:
                with open(out_path, "w") as f:
                    json.dump({
                        "status": "UNSAT_INTERNAL", "base": base_name, "L": L, "period": period,
                        "max_skips": max_skips, "H_internal": H_min, "dag": dags, "nodes": n,
                    }, f)
            solver.close()
            return "UNSAT_INTERNAL"

    s = z3.Solver()
    s.set("phase_selection", 0)

    hard_sources = [defaultdict(list) for _ in range(period)]
    soft_sources = [defaultdict(list) for _ in range(period)]
    opt_vars = []
    skip_vars = []
    soft_opt_vars = []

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
            if not no_soft:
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
                        soft_opt_vars.append(v)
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

    if max_soft_orbits == 0:
        for v in soft_opt_vars:
            s.add(z3.Not(v))
    elif max_soft_orbits > 0 and soft_opt_vars:
        s.add(z3.AtMost(*soft_opt_vars, max_soft_orbits))

    use_H = [{} for _ in range(period)]
    for bt in range(period):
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
    seen_cores = set()
    budget_candidates = 0

    def add_core(bt, H_m, S_m, dag, is_sym=False):
        key = (bt, tuple(sorted(H_m)), tuple(sorted(S_m)))
        if key in seen_cores:
            return
        seen_cores.add(key)
        conj = [has_hard_sub(bt, hm) for hm in H_m]
        for sm, cnt in Counter(S_m).items():
            conj.append(has_soft_ge(bt, sm, cnt))
        s.add(z3.Not(z3.And(conj)))
        if not is_sym:
            proof_cores.append({"block": bt, "H": H_m, "S": S_m, "dag": dag})

    for it in range(1, max_iters + 1):
        if s.check() == z3.unsat:
            dt = time.time() - t0
            st = "UNSAT" if budget_candidates == 0 else "UNSAT_WITH_BUDGET_SKIPS"
            print(f"[{st}] {base_name} P{period} L={L} skips<={max_skips} minH={min_hard} minS={min_soft} maxSoft={max_soft_orbits} in {it-1} iters ({dt:.2f}s), cores={len(proof_cores)}, bcands={budget_candidates}", flush=True)
            if out_path:
                with open(out_path, "w") as f:
                    json.dump({
                        "status": st, "base": base_name, "L": L, "period": period, "N": N,
                        "orbits": len(orbits), "free_orbits": len(free_orbits),
                        "max_skips": max_skips, "min_hard": min_hard, "min_soft": min_soft,
                        "strip_only": strip_only, "no_soft": no_soft, "max_soft_orbits": max_soft_orbits,
                        "allow_internal_skip": allow_internal_skip,
                        "iterations": it - 1, "elapsed_sec": dt,
                        "budget_candidates": budget_candidates, "cores": proof_cores,
                    }, f)
            solver.close()
            return st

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
            # Fast boundary sub-zone pre-check for L >= 5 (catches local cut attacks in ~20 nodes
            # instead of letting center-biased move ordering burn 500k nodes in the middle rows).
            v = None
            if L >= 5:
                for rmin, rmax in ((0, 2), (L - 3, L - 1)):
                    keep = sum(1 << (12 * t + r) for t in range(rmin, rmax + 1) for r in range(12))
                    h_sub = [h for h in H_clean[bt] if (h & ~keep) == 0]
                    s_sub = [sm for sm in Ss[bt] if (sm & ~keep) == 0]
                    vs, ns, es, ds = solver.query_with_dag(N, h_sub, s_sub, limit_k=0, node_limit=50000, emit_proof=1)
                    if vs == "BLACK":
                        # Map back to core directly!
                        used_s = verify_dag(es, ds)
                        H_c = [h_sub[idx] for idx in sorted(used_s) if idx < len(h_sub)]
                        S_c = [s_sub[idx - len(h_sub)] for idx in sorted(used_s) if idx >= len(h_sub)]
                        H_m, S_m, _, d_m = minimize_core(solver, N, H_c, S_c, node_limit=5000)
                        add_core(bt, H_m, S_m, d_m, is_sym=False)
                        if use_sym:
                            add_core(bt, [half_turn_mask(hm, L) for hm in H_m], [half_turn_mask(sm, L) for sm in S_m], None, is_sym=True)
                        v, n = "BLACK", ns
                        blocked = True
                        break
            if v == "BLACK":
                verdicts.append(v)
                nodes_list.append(n)
                continue
            v, n, edges, dags = solver.query_with_dag(N, H_clean[bt], Ss[bt], limit_k=0, node_limit=node_limit, emit_proof=1)
            if v == "BUDGET_EXCEEDED":
                v2, n2, edges2, dags2 = solver.query_with_dag(N, H_clean[bt], Ss[bt], limit_k=10, node_limit=node_limit, emit_proof=1)
                if v2 == "BLACK":
                    v, n, edges, dags = v2, n2, edges2, dags2
                else:
                    v, n, edges, dags = solver.query_with_dag(N, H_clean[bt], Ss[bt], limit_k=0, node_limit=3000000, emit_proof=1)
            verdicts.append(v)
            nodes_list.append(n)
            if v == "BLACK":
                cores = extract_disjoint_cores(solver, N, H_clean[bt], Ss[bt], edges, dags, max_extra=5)
                for H_m, S_m, d_m in cores:
                    add_core(bt, H_m, S_m, d_m, is_sym=False)
                    if use_sym:
                        add_core(bt, [half_turn_mask(hm, L) for hm in H_m], [half_turn_mask(sm, L) for sm in S_m], None, is_sym=True)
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
            print(f"  [iter {it}] SURVIVED 3M! {base_name} P{period} L={L} {verdicts} skips={skips} |H|={[len(h) for h in H_clean]} |S|={[len(x) for x in Ss]}", flush=True)
            if out_path:
                with open(f"{out_path}.cand{budget_candidates}.json", "w") as f:
                    json.dump({"base": base_name, "L": L, "period": period, "N": N, "skips": skips, "covered": len(orbits)-skips, "orbits": len(orbits), "H": H_clean, "S": Ss}, f)
            for bt in range(period):
                if verdicts[bt] == "BUDGET_EXCEEDED":
                    conj = [has_hard_sub(bt, hm) for hm in H_clean[bt]]
                    for sm, cnt in Counter(Ss[bt]).items():
                        conj.append(has_soft_ge(bt, sm, cnt))
                    s.add(z3.Not(z3.And(conj)))

        if it % 50 == 0:
            print(f"  [iter {it:4d}] {base_name} P{period} L={L} {verdicts} nodes={nodes_list} |H|={[len(h) for h in H_clean]} |S|={[len(x) for x in Ss]} skips={skips} cores={len(proof_cores)} ({time.time()-t0:.1f}s)", flush=True)

    solver.close()
    return "LIMIT"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--L", type=int, required=True)
    ap.add_argument("--period", type=int, default=1)
    ap.add_argument("--base", type=str, default="W12_TRUE")
    ap.add_argument("--max-skips", type=int, required=True)
    ap.add_argument("--min-hard", type=int, default=2)
    ap.add_argument("--min-soft", type=int, default=1)
    ap.add_argument("--strip-only", action="store_true")
    ap.add_argument("--no-soft", action="store_true")
    ap.add_argument("--max-soft-orbits", type=int, default=-1)
    ap.add_argument("--allow-internal-skip", action="store_true")
    ap.add_argument("--node-limit", type=int, default=500000)
    ap.add_argument("--max-iters", type=int, default=3000)
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()
    run_cut_cegar_v2(
        args.L, args.period, args.base, args.max_skips,
        min_hard=args.min_hard, min_soft=args.min_soft,
        strip_only=args.strip_only, no_soft=args.no_soft,
        max_soft_orbits=args.max_soft_orbits,
        allow_internal_skip=args.allow_internal_skip,
        node_limit=args.node_limit, max_iters=args.max_iters, out_path=args.out,
    )
