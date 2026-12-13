"""Kraft-guided Z3 + C++ CEGAR solver for Period-2 alternating A/B blocks + Response Transfer W(H, S).

Lattice: Lambda_2 = Z*(12, 0) + Z*(4L, 2L) (det = 24*L, 96*L orbits).
Each fundamental domain has TWO blocks of 12*L cells each:
  - Type 0 (A): (k % 2 == 0) [or (m + k) % 2 == 0 with --checkerboard]
  - Type 1 (B): (k % 2 == 1) [or (m + k) % 2 == 1 with --checkerboard]
Both W(H_A, S_A) and W(H_B, S_B) must be simultaneously WHITE-safe.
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
from kraft_cegar import kraft_weight_hard, kraft_weight_soft


def get_p2_orbits(L, checkerboard=False):
    orbits = []
    for dname, (dx, dy) in DIRECTIONS:
        for k0 in range(2):
            for t in range(L):
                for r in range(12):
                    x0, y0 = block_to_cell(0, k0, t, r, L)
                    cells = [(x0 + i * dx, y0 + i * dy) for i in range(7)]
                    by_block = defaultdict(list)
                    for cx, cy in cells:
                        bk, tr = cell_to_block(cx, cy, L)
                        by_block[bk].append(tr)
                    pieces = []
                    for bk, trs in sorted(by_block.items()):
                        btype = ((bk[0] + bk[1]) & 1) if checkerboard else (bk[1] & 1)
                        mask = sum(1 << (12 * lt + lr) for lt, lr in trs)
                        pieces.append((bk, btype, mask, tuple(sorted(trs))))
                    orbits.append({
                        "id": len(orbits),
                        "dir": dname,
                        "start_k_tr": (k0, t, r),
                        "start_xy": (x0, y0),
                        "cells_xy": cells,
                        "pieces": pieces,
                    })
    return orbits


def build_p2_model(L, max_skips, checkerboard=False, strip_only=False, no_size1_soft=False, max_kraft_each=None, use_opt=False):
    N = 12 * L
    orbits = get_p2_orbits(L, checkerboard=checkerboard)
    s = z3.Optimize() if use_opt else z3.Solver()

    opt_vars = []
    skip_vars = []
    hard_sources = [defaultdict(list), defaultdict(list)]
    soft_sources = [defaultdict(list), defaultdict(list)]

    for o in orbits:
        oid = o["id"]
        pieces = o["pieces"]
        o_opts = []
        for idx, (bk, btype, mask, trs) in enumerate(pieces):
            if len(trs) >= 2:
                v = z3.Bool(f"o{oid}_H{idx}")
                o_opts.append((v, "H", (idx, btype, mask)))
                hard_sources[btype][mask].append(v)
        for i in range(len(pieces)):
            if no_size1_soft and len(pieces[i][3]) < 2:
                continue
            for j in range(i + 1, len(pieces)):
                if no_size1_soft and len(pieces[j][3]) < 2:
                    continue
                if strip_only and pieces[i][0][0] != pieces[j][0][0]:
                    continue
                v = z3.Bool(f"o{oid}_S{i}_{j}")
                bt1, m1 = pieces[i][1], pieces[i][2]
                bt2, m2 = pieces[j][1], pieces[j][2]
                o_opts.append((v, "S", (i, j, bt1, m1, bt2, m2)))
                if bt1 == bt2 and m1 == m2:
                    soft_sources[bt1][m1].append((v, 2))
                else:
                    soft_sources[bt1][m1].append((v, 1))
                    soft_sources[bt2][m2].append((v, 1))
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

    use_H = [{}, {}]
    kraft_exprs = []
    for bt in (0, 1):
        for m, vs in hard_sources[bt].items():
            uh = z3.Bool(f"H{bt}_{m:x}")
            s.add(uh == z3.Or(vs))
            use_H[bt][m] = uh
        for v_idx in range(N):
            vb = 1 << v_idx
            h2_at_v = [(uh, 1) for hm, uh in use_H[bt].items() if hm.bit_count() == 2 and (hm & vb)]
            s1_at_v = soft_sources[bt].get(vb, [])
            comb = h2_at_v + s1_at_v
            if len(comb) > 1 or any(w > 1 for _, w in comb):
                s.add(z3.PbLe(comb, 1))
        kterms = []
        for hm, uh in use_H[bt].items():
            kterms.append((uh, kraft_weight_hard(hm.bit_count())))
        for sm, terms in soft_sources[bt].items():
            w_s = kraft_weight_soft(sm.bit_count())
            for v, mult in terms:
                kterms.append((v, w_s * mult))
        if max_kraft_each is not None:
            s.add(z3.PbLe(kterms, max_kraft_each))
        kraft_exprs.append(z3.Sum([z3.If(v, w, 0) for v, w in kterms]))

    if use_opt:
        # Minimize max(kraft_A, kraft_B) * 2 + (kraft_A + kraft_B)
        s.minimize(kraft_exprs[0] + kraft_exprs[1])

    return orbits, s, opt_vars, skip_vars, use_H, soft_sources, kraft_exprs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--L", type=int, required=True)
    ap.add_argument("--max-skips", type=int, required=True)
    ap.add_argument("--checkerboard", action="store_true")
    ap.add_argument("--strip-only", action="store_true")
    ap.add_argument("--no-size1-soft", action="store_true")
    ap.add_argument("--kraft-slack", type=int, default=64)
    ap.add_argument("--node-limit", type=int, default=500000)
    ap.add_argument("--max-iters", type=int, default=500)
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()

    L = args.L
    N = 12 * L
    t0 = time.time()

    orbits, opt_s, _, _, _, _, kexprs = build_p2_model(
        L, args.max_skips, args.checkerboard, args.strip_only, args.no_size1_soft, use_opt=True
    )
    if opt_s.check() == z3.unsat:
        print(f"[UNSAT before CEGAR] P2 L={L} max_skips={args.max_skips}")
        return
    m = opt_s.model()
    kA = m.eval(kexprs[0], model_completion=True).as_long()
    kB = m.eval(kexprs[1], model_completion=True).as_long()
    max_k_each = max(kA, kB) + args.kraft_slack
    print(f"[OPT P2] L={L} (2x{N} cells, {len(orbits)} orbits) max_skips={args.max_skips}: kA={kA}, kB={kB} -> cap_each={max_k_each} ({time.time()-t0:.2f}s)", flush=True)

    orbits, s, opt_vars, skip_vars, use_H, soft_sources, _ = build_p2_model(
        L, args.max_skips, args.checkerboard, args.strip_only, args.no_size1_soft,
        max_kraft_each=max_k_each if args.kraft_slack >= 0 else None, use_opt=False
    )

    hard_sub_cache = [{}, {}]
    def has_hard_sub(bt, mask):
        if mask not in hard_sub_cache[bt]:
            subs = [uh for hm, uh in use_H[bt].items() if (hm & mask) == hm]
            hard_sub_cache[bt][mask] = z3.Or(subs) if subs else z3.BoolVal(False)
        return hard_sub_cache[bt][mask]

    def has_soft_ge(bt, mask, k):
        terms = soft_sources[bt].get(mask, [])
        if not terms:
            return z3.BoolVal(False)
        if k == 1:
            return z3.Or([v for v, _ in terms])
        return z3.PbGe(terms, k)

    solver = PersistentSolver()
    proof_cores = []
    t_c = time.time()

    for it in range(1, args.max_iters + 1):
        if s.check() == z3.unsat:
            dt = time.time() - t_c
            print(f"\n[UNSAT P2] L={L} max_skips={args.max_skips} cap_each={max_k_each} in {it-1} iters ({dt:.2f}s), cores={len(proof_cores)}")
            if args.out:
                with open(args.out, "w") as f:
                    json.dump({"status": "UNSAT", "L": L, "period": 2, "max_skips": args.max_skips, "cores": proof_cores}, f)
            solver.close()
            return

        model = s.model()
        skips = sum(1 for sv in skip_vars if z3.is_true(model.eval(sv, model_completion=True)))
        Hs, Ss = [], []
        for bt in (0, 1):
            raw_H = [hm for hm, uh in use_H[bt].items() if z3.is_true(model.eval(uh, model_completion=True))]
            raw_H.sort(key=lambda m: (m.bit_count(), m))
            H = []
            for hm in raw_H:
                if not any((prev & hm) == prev for prev in H):
                    H.append(hm)
            S = []
            for sm, terms in soft_sources[bt].items():
                cnt = sum(w for v, w in terms if z3.is_true(model.eval(v, model_completion=True)))
                for _ in range(cnt):
                    S.append(sm)
            Hs.append(H)
            Ss.append(S)

        verdicts = []
        nodes_pair = []
        blocked_any = False
        for bt in (0, 1):
            v, n, edges, dags = solver.query_with_dag(N, Hs[bt], Ss[bt], limit_k=0, node_limit=args.node_limit, emit_proof=1)
            if v == "BUDGET_EXCEEDED":
                v2, n2, edges2, dags2 = solver.query_with_dag(N, Hs[bt], Ss[bt], limit_k=10, node_limit=args.node_limit, emit_proof=1)
                if v2 == "BLACK":
                    v, n, edges, dags = v2, n2, edges2, dags2
                else:
                    v, n, edges, dags = solver.query_with_dag(N, Hs[bt], Ss[bt], limit_k=0, node_limit=5000000, emit_proof=1)
            verdicts.append(v)
            nodes_pair.append(n)
            if v == "BLACK":
                used = verify_dag(edges, dags)
                H_core = [Hs[bt][idx] for idx in sorted(used) if idx < len(Hs[bt])]
                S_core = [Ss[bt][idx - len(Hs[bt])] for idx in sorted(used) if idx >= len(Hs[bt])]
                H_min, S_min, _, min_dags = minimize_core(solver, N, H_core, S_core)
                conj = [has_hard_sub(bt, hm) for hm in H_min]
                for sm, cnt in Counter(S_min).items():
                    conj.append(has_soft_ge(bt, sm, cnt))
                s.add(z3.Not(z3.And(conj)))
                proof_cores.append({"iter": it, "block": bt, "H": H_min, "S": S_min, "dag": min_dags})
                blocked_any = True

        if verdicts == ["WHITE", "WHITE"]:
            dt = time.time() - t_c
            print(f"\n[BREAKTHROUGH P2 WHITE!!] L={L}, covered={len(orbits)-skips}/{len(orbits)} ({(len(orbits)-skips)/len(orbits):.6f}) in {it} iters ({dt:.2f}s)!")
            assignments = []
            for o, (o_opts, sv) in zip(orbits, opt_vars):
                if z3.is_true(model.eval(sv, model_completion=True)):
                    assignments.append({"orbit_id": o["id"], "dir": o["dir"], "start_xy": o["start_xy"], "type": "SKIP"})
                else:
                    for v, kind, data in o_opts:
                        if z3.is_true(model.eval(v, model_completion=True)):
                            assignments.append({
                                "orbit_id": o["id"], "dir": o["dir"], "start_xy": o["start_xy"],
                                "cells_xy": o["cells_xy"],
                                "pieces": [(list(bk), bt, m, [list(tr) for tr in trs]) for bk, bt, m, trs in o["pieces"]],
                                "type": kind, "data": list(data),
                            })
                            break
            if args.out:
                with open(args.out, "w") as f:
                    json.dump({
                        "status": "WHITE", "L": L, "period": 2, "checkerboard": args.checkerboard,
                        "N": N, "orbits": len(orbits), "skips": skips, "covered": len(orbits) - skips,
                        "H_A": Hs[0], "S_A": Ss[0], "H_B": Hs[1], "S_B": Ss[1],
                        "assignments": assignments, "solver_nodes": nodes_pair, "elapsed_sec": dt,
                    }, f, indent=2)
            solver.close()
            return

        if not blocked_any:
            print(f"  [iter {it}] BUDGET_EXCEEDED {verdicts}! Blocking exact...")
            for bt in (0, 1):
                if verdicts[bt] == "BUDGET_EXCEEDED":
                    conj = [has_hard_sub(bt, hm) for hm in Hs[bt]]
                    for sm, cnt in Counter(Ss[bt]).items():
                        conj.append(has_soft_ge(bt, sm, cnt))
                    s.add(z3.Not(z3.And(conj)))

        if it <= 15 or it % 20 == 0:
            print(f"  [iter {it:4d}] {verdicts} nodes={nodes_pair} |H|={[len(h) for h in Hs]} |S|={[len(x) for x in Ss]} skips={skips} ({time.time()-t_c:.1f}s)", flush=True)

    solver.close()


if __name__ == "__main__":
    main()
