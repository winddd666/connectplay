"""Kraft-guided Z3 + C++ CEGAR search for W(H, S)-safe periodic block coverings.

Uses Z3 Optimize (or iterative Kraft-sum upper bound) to always test the EASIEST-for-White
(lowest Kraft potential) assignments first, avoiding high-potential garbage models.
Supports:
  - Period-1 identical blocks B_{m,k} (area 12*L, 48*L orbits)
  - Optional --no-size1-soft (forbid size-1 soft targets, which give Black a free stone)
  - Optional --strip-only (only within-strip m=0 soft transfers)
  - Optional --max-kraft (cap scaled Kraft potential sum(2^(7-|h|)) + sum(2^(6-|s|)))
"""
import argparse
import json
import sys
import time
from collections import Counter, defaultdict
import z3

from cegar_p1 import (
    PersistentSolver,
    get_all_orbits,
    minimize_core,
    verify_dag,
)


def kraft_weight_hard(sz):
    return 1 << max(0, 7 - sz)


def kraft_weight_soft(sz):
    # soft edge of size sz becomes (sz+1)-edge with private leaf
    return 1 << max(0, 7 - (sz + 1))


def build_model(L, max_skips, strip_only=False, no_soft=False, no_size1_soft=False, max_kraft=None, use_opt=False):
    N = 12 * L
    orbits = get_all_orbits(L)
    s = z3.Optimize() if use_opt else z3.Solver()

    opt_vars = []
    skip_vars = []
    hard_sources = defaultdict(list)
    soft_sources = defaultdict(list)

    for o in orbits:
        oid = o["id"]
        pieces = o["pieces"]
        o_opts = []
        # Deduplicate identical piece masks? Keep block info for export, just note mask.
        for idx, (bk, mask, trs) in enumerate(pieces):
            if len(trs) >= 2:
                v = z3.Bool(f"o{oid}_H{idx}")
                o_opts.append((v, "H", (idx, mask)))
                hard_sources[mask].append(v)
        if not no_soft:
            for i in range(len(pieces)):
                if no_size1_soft and len(pieces[i][2]) < 2:
                    continue
                for j in range(i + 1, len(pieces)):
                    if no_size1_soft and len(pieces[j][2]) < 2:
                        continue
                    if strip_only and pieces[i][0][0] != pieces[j][0][0]:
                        continue
                    v = z3.Bool(f"o{oid}_S{i}_{j}")
                    m1, m2 = pieces[i][1], pieces[j][1]
                    o_opts.append((v, "S", (i, j, m1, m2)))
                    if m1 == m2:
                        soft_sources[m1].append((v, 2))
                    else:
                        soft_sources[m1].append((v, 1))
                        soft_sources[m2].append((v, 1))
        sv = z3.Bool(f"o{oid}_SKIP")
        skip_vars.append(sv)
        opt_vars.append((o_opts, sv))

        lits = [v for v, _, _ in o_opts] + [sv]
        s.add(z3.PbEq([(lit, 1) for lit in lits], 1))

    if max_skips == 0:
        for sv in skip_vars:
            s.add(z3.Not(sv))
    else:
        s.add(z3.PbLe([(sv, 1) for sv in skip_vars], max_skips))

    use_H = {}
    for m, vs in hard_sources.items():
        uh = z3.Bool(f"H_{m:x}")
        s.add(uh == z3.Or(vs))
        use_H[m] = uh

    # Instant 100%-sound 1-step necessary constraints:
    # For every physical vertex v, at most one (hard 2-edge containing v) or (soft 1-edge == {v})
    for v_idx in range(N):
        vb = 1 << v_idx
        h2_at_v = [(uh, 1) for hm, uh in use_H.items() if hm.bit_count() == 2 and (hm & vb)]
        s1_at_v = soft_sources.get(vb, [])
        comb = h2_at_v + s1_at_v
        if len(comb) > 1 or any(w > 1 for _, w in comb):
            s.add(z3.PbLe(comb, 1))

    # Kraft potential expression (scaled by 2^7 = 128):
    # Each distinct active hard mask h contributes 2^(7-|h|).
    # Each soft option contributes 2^(6-|m1|) + 2^(6-|m2|).
    kraft_terms = []
    for hm, uh in use_H.items():
        kraft_terms.append((uh, kraft_weight_hard(hm.bit_count())))
    for sm, terms in soft_sources.items():
        w_s = kraft_weight_soft(sm.bit_count())
        for v, mult in terms:
            kraft_terms.append((v, w_s * mult))

    kraft_expr = z3.Sum([z3.If(v, w, 0) for v, w in kraft_terms])
    if max_kraft is not None:
        s.add(z3.PbLe(kraft_terms, max_kraft))
    if use_opt:
        s.minimize(kraft_expr)

    return orbits, s, opt_vars, skip_vars, use_H, soft_sources, kraft_terms, kraft_expr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--L", type=int, required=True)
    ap.add_argument("--max-skips", type=int, required=True)
    ap.add_argument("--strip-only", action="store_true")
    ap.add_argument("--no-soft", action="store_true")
    ap.add_argument("--no-size1-soft", action="store_true")
    ap.add_argument("--max-kraft", type=int, default=None)
    ap.add_argument("--opt-first", action="store_true", help="First compute minimum Kraft potential via z3.Optimize")
    ap.add_argument("--kraft-slack", type=int, default=64, help="After opt-first, cap Kraft at min_kraft + slack")
    ap.add_argument("--node-limit", type=int, default=500000)
    ap.add_argument("--max-iters", type=int, default=500)
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()

    L = args.L
    N = 12 * L
    t0 = time.time()

    max_kraft = args.max_kraft
    if args.opt_first:
        orbits, opt_s, opt_vars, skip_vars, use_H, soft_sources, kraft_terms, kraft_expr = build_model(
            L, args.max_skips, args.strip_only, args.no_soft, args.no_size1_soft, max_kraft=None, use_opt=True
        )
        res = opt_s.check()
        if res == z3.unsat:
            print(f"[UNSAT before CEGAR] L={L} max_skips={args.max_skips}")
            return
        m = opt_s.model()
        min_k = m.eval(kraft_expr, model_completion=True).as_long()
        print(f"[OPT] L={L} (N={N}, {len(orbits)} orbits) max_skips={args.max_skips}: min_kraft = {min_k} (= {min_k/128:.3f}, per-cell={min_k/(128*N):.4f}) in {time.time()-t0:.2f}s", flush=True)
        if args.kraft_slack >= 0:
            max_kraft = min_k + args.kraft_slack
            print(f"      Setting Kraft cap = {max_kraft} (= {max_kraft/128:.3f})", flush=True)

    orbits, s, opt_vars, skip_vars, use_H, soft_sources, kraft_terms, kraft_expr = build_model(
        L, args.max_skips, args.strip_only, args.no_soft, args.no_size1_soft, max_kraft=max_kraft, use_opt=False
    )

    hard_sub_cache = {}
    def has_hard_sub(m):
        if m not in hard_sub_cache:
            subs = [uh for hm, uh in use_H.items() if (hm & m) == hm]
            hard_sub_cache[m] = z3.Or(subs) if subs else z3.BoolVal(False)
        return hard_sub_cache[m]

    def has_soft_ge(m, k):
        terms = soft_sources.get(m, [])
        if not terms:
            return z3.BoolVal(False)
        if k == 1:
            return z3.Or([v for v, _ in terms])
        return z3.PbGe(terms, k)

    solver = PersistentSolver()
    proof_cores = []
    t_cegar = time.time()

    for it in range(1, args.max_iters + 1):
        res = s.check()
        if res == z3.unsat:
            dt = time.time() - t_cegar
            print(f"\n[UNSAT] L={L}, max_skips={args.max_skips}, max_kraft={max_kraft}, no_size1_soft={args.no_size1_soft} in {it-1} iters ({dt:.2f}s), cores={len(proof_cores)}")
            if args.out:
                with open(args.out, "w") as f:
                    json.dump({
                        "status": "UNSAT",
                        "L": L, "N": N, "orbits": len(orbits),
                        "max_skips": args.max_skips, "max_kraft": max_kraft,
                        "strip_only": args.strip_only, "no_soft": args.no_soft,
                        "no_size1_soft": args.no_size1_soft,
                        "iterations": it - 1, "elapsed_sec": dt,
                        "cores": proof_cores,
                    }, f)
            solver.close()
            return

        model = s.model()
        raw_H = [hm for hm, uh in use_H.items() if z3.is_true(model.eval(uh, model_completion=True))]
        raw_H.sort(key=lambda m: (m.bit_count(), m))
        H = []
        for hm in raw_H:
            if not any((prev & hm) == prev for prev in H):
                H.append(hm)
        S = []
        for sm, terms in soft_sources.items():
            cnt = sum(w for v, w in terms if z3.is_true(model.eval(v, model_completion=True)))
            for _ in range(cnt):
                S.append(sm)
        skips = sum(1 for sv in skip_vars if z3.is_true(model.eval(sv, model_completion=True)))
        k_val = sum(kraft_weight_hard(h.bit_count()) for h in H) + sum(kraft_weight_soft(sm.bit_count()) for sm in S)

        verdict, nodes, edges, dags = solver.query_with_dag(
            N, H, S, limit_k=0, node_limit=args.node_limit, emit_proof=1
        )
        if verdict == "BUDGET_EXCEEDED":
            # Try focused attack first
            v2, n2, edges2, dags2 = solver.query_with_dag(N, H, S, limit_k=10, node_limit=args.node_limit, emit_proof=1)
            if v2 == "BLACK":
                verdict, nodes, edges, dags = v2, n2, edges2, dags2
            else:
                print(f"  [iter {it}] INTERESTING! BUDGET_EXCEEDED even at limit_k=10! |H|={len(H)} |S|={len(S)} skips={skips} kraft={k_val/128:.2f}. Running exact 5M...", flush=True)
                verdict, nodes, edges, dags = solver.query_with_dag(N, H, S, limit_k=0, node_limit=5000000, emit_proof=1)

        if verdict == "WHITE":
            dt = time.time() - t_cegar
            print(f"\n[BREAKTHROUGH WHITE!!] L={L}, covered={len(orbits)-skips}/{len(orbits)} ({(len(orbits)-skips)/len(orbits):.6f}), |H|={len(H)}, |S|={len(S)}, kraft={k_val/128:.2f}, nodes={nodes} in {it} iters ({dt:.2f}s)!")
            assignments = []
            for o, (o_opts, sv) in zip(orbits, opt_vars):
                if z3.is_true(model.eval(sv, model_completion=True)):
                    assignments.append({"orbit_id": o["id"], "dir": o["dir"], "start_xy": o["start_xy"], "type": "SKIP"})
                else:
                    for v, kind, data in o_opts:
                        if z3.is_true(model.eval(v, model_completion=True)):
                            assignments.append({
                                "orbit_id": o["id"], "dir": o["dir"],
                                "start_xy": o["start_xy"], "cells_xy": o["cells_xy"],
                                "pieces": [(list(bk), m, [list(tr) for tr in trs]) for bk, m, trs in o["pieces"]],
                                "type": kind, "data": list(data),
                            })
                            break
            if args.out:
                with open(args.out, "w") as f:
                    json.dump({
                        "status": "WHITE", "L": L, "N": N, "orbits": len(orbits),
                        "skips": skips, "covered": len(orbits) - skips,
                        "H": H, "S": S, "assignments": assignments,
                        "solver_nodes": nodes, "elapsed_sec": dt,
                    }, f, indent=2)
            solver.close()
            return

        if verdict == "BUDGET_EXCEEDED":
            print(f"  [iter {it}] STILL BUDGET_EXCEEDED at 5M! Saving candidate to {args.out}.cand{it}.json and blocking exact assignment...", flush=True)
            if args.out:
                with open(f"{args.out}.cand{it}.json", "w") as f:
                    json.dump({"L": L, "N": N, "skips": skips, "H": H, "S": S}, f)
            # Block just this exact assignment so search continues
            conj = [has_hard_sub(hm) for hm in H]
            sc = Counter(S)
            for sm, cnt in sc.items():
                conj.append(has_soft_ge(sm, cnt))
            s.add(z3.Not(z3.And(conj)))
            continue

        assert verdict == "BLACK"
        used = verify_dag(edges, dags)
        H_core = [H[idx] for idx in sorted(used) if idx < len(H)]
        S_core = [S[idx - len(H)] for idx in sorted(used) if idx >= len(H)]
        H_min, S_min, _, min_dags = minimize_core(solver, N, H_core, S_core)

        conj = [has_hard_sub(hm) for hm in H_min]
        sc = Counter(S_min)
        for sm, cnt in sc.items():
            conj.append(has_soft_ge(sm, cnt))
        s.add(z3.Not(z3.And(conj)))

        proof_cores.append({"iter": it, "H": H_min, "S": S_min, "dag": min_dags})
        if it <= 15 or it % 20 == 0:
            print(f"  [iter {it:4d}] BLACK ({nodes:6d}n) |H|={len(H)} |S|={len(S)} skips={skips} kraft={k_val/128:.2f} -> core |H|={len(H_min)} |S|={len(S_min)} ({time.time()-t_cegar:.1f}s)", flush=True)

    print(f"Reached max_iters={args.max_iters}.")
    solver.close()


if __name__ == "__main__":
    main()
