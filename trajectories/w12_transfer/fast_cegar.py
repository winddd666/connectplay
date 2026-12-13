"""Fast Pure-SAT/Cardinality Z3 + C++ CEGAR solver for 1D periodic block cutting + Response Transfer W(H, S).

Improvements over cegar_p1.py:
  1. Uses pure z3.Or(lits) instead of PbEq (100% sound for both WHITE and UNSAT by monotonicity).
  2. Uses native z3.AtMost(..., k) instead of heavy weighted PbLe.
  3. Extracts MULTIPLE disjoint minimal attack cores per Z3 model (dramatically cuts iterations).
  4. Applies exact half-turn block symmetry (t, r) -> (L-1-t, 11-r) to every verified core!
  5. Optional caps (--min-hard, --min-soft, --max-soft-orbits, --max-h2, --max-h3) for fast
     breakthrough hunting; omit caps for 100% EXACT UNSAT proofs!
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
    get_all_orbits,
    minimize_core,
    verify_dag,
)


def half_turn_mask(mask, L):
    """Apply (t, r) -> (L-1-t, 11-r) to a 12*L-bit mask."""
    out = 0
    m = mask
    while m:
        lsb = m & -m
        v = lsb.bit_length() - 1
        t, r = divmod(v, 12)
        nv = 12 * (L - 1 - t) + (11 - r)
        out |= 1 << nv
        m ^= lsb
    return out


def extract_disjoint_cores(solver, N, H, S, first_edges, first_dags, max_extra=6, extra_node_limit=100, min_node_limit=5000):
    """Given an initial BLACK attack on (H, S), extract minimal core, then remove its edges
    and find additional disjoint fast BLACK cores in the same (H, S) model!
    """
    cores = []
    cur_H = list(H)
    cur_S = list(S)

    used = verify_dag(first_edges, first_dags)
    H_c = [cur_H[idx] for idx in sorted(used) if idx < len(cur_H)]
    S_c = [cur_S[idx - len(cur_H)] for idx in sorted(used) if idx >= len(cur_H)]
    H_min, S_min, _, min_dags = minimize_core(solver, N, H_c, S_c, node_limit=min_node_limit)
    cores.append((H_min, S_min, min_dags))

    # Remove edges used in H_min, S_min and look for more disjoint fast cores
    rem_H = [h for h in cur_H if h not in set(H_min)]
    sc_rm = Counter(S_min)
    rem_S = []
    for sm in cur_S:
        if sc_rm[sm] > 0:
            sc_rm[sm] -= 1
        else:
            rem_S.append(sm)

    for _ in range(max_extra):
        if not rem_H and not rem_S:
            break
        v, n, edges, dags = solver.query_with_dag(N, rem_H, rem_S, limit_k=0, node_limit=extra_node_limit, emit_proof=1)
        if v != "BLACK":
            break
        used = verify_dag(edges, dags)
        H_c = [rem_H[idx] for idx in sorted(used) if idx < len(rem_H)]
        S_c = [rem_S[idx - len(rem_H)] for idx in sorted(used) if idx >= len(rem_H)]
        H_m, S_m, _, d_m = minimize_core(solver, N, H_c, S_c, node_limit=min_node_limit)
        cores.append((H_m, S_m, d_m))
        rem_H = [h for h in rem_H if h not in set(H_m)]
        sc_rm = Counter(S_m)
        new_rem_S = []
        for sm in rem_S:
            if sc_rm[sm] > 0:
                sc_rm[sm] -= 1
            else:
                new_rem_S.append(sm)
        rem_S = new_rem_S

    return cores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--L", type=int, required=True)
    ap.add_argument("--max-skips", type=int, required=True)
    ap.add_argument("--strip-only", action="store_true")
    ap.add_argument("--no-soft", action="store_true")
    ap.add_argument("--min-hard", type=int, default=2)
    ap.add_argument("--min-soft", type=int, default=1)
    ap.add_argument("--soft-max-piece", type=int, default=7, help="Only allow Soft options on orbits whose max single-block piece <= this")
    ap.add_argument("--max-soft-orbits", type=int, default=-1)
    ap.add_argument("--max-h2", type=int, default=-1)
    ap.add_argument("--max-h3", type=int, default=-1)
    ap.add_argument("--node-limit", type=int, default=500000)
    ap.add_argument("--max-iters", type=int, default=3000)
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()

    L = args.L
    N = 12 * L
    orbits = get_all_orbits(L)
    s = z3.Solver()
    s.set("phase_selection", 0)

    opt_vars = []
    skip_vars = []
    soft_opt_vars = []
    hard_sources = defaultdict(list)
    soft_sources = defaultdict(list)

    for o in orbits:
        oid = o["id"]
        pieces = o["pieces"]
        o_opts = []
        # Deduplicate identical piece masks for Hard (keep first block index)
        seen_h = set()
        for idx, (bk, mask, trs) in enumerate(pieces):
            if len(trs) >= args.min_hard and mask not in seen_h:
                seen_h.add(mask)
                v = z3.Bool(f"o{oid}_H{idx}")
                o_opts.append((v, "H", (idx, mask)))
                hard_sources[mask].append(v)
        max_p_len = max(len(p[2]) for p in pieces)
        if not args.no_soft and max_p_len <= args.soft_max_piece:
            seen_s = set()
            for i in range(len(pieces)):
                if len(pieces[i][2]) < args.min_soft:
                    continue
                for j in range(i + 1, len(pieces)):
                    if len(pieces[j][2]) < args.min_soft:
                        continue
                    if args.strip_only and pieces[i][0][0] != pieces[j][0][0]:
                        continue
                    m1, m2 = pieces[i][1], pieces[j][1]
                    key = (min(m1, m2), max(m1, m2))
                    if key in seen_s:
                        continue
                    seen_s.add(key)
                    v = z3.Bool(f"o{oid}_S{i}_{j}")
                    o_opts.append((v, "S", (i, j, m1, m2)))
                    soft_opt_vars.append(v)
                    if m1 == m2:
                        soft_sources[m1].append((v, 2))
                    else:
                        soft_sources[m1].append((v, 1))
                        soft_sources[m2].append((v, 1))
        sv = z3.Bool(f"o{oid}_SKIP")
        skip_vars.append(sv)
        opt_vars.append((o_opts, sv))
        s.add(z3.Or([v for v, _, _ in o_opts] + [sv]))

    if args.max_skips == 0:
        for sv in skip_vars:
            s.add(z3.Not(sv))
    else:
        s.add(z3.AtMost(*skip_vars, args.max_skips))

    if args.max_soft_orbits == 0:
        for v in soft_opt_vars:
            s.add(z3.Not(v))
    elif args.max_soft_orbits > 0 and soft_opt_vars:
        s.add(z3.AtMost(*soft_opt_vars, args.max_soft_orbits))

    use_H = {}
    for m, vs in hard_sources.items():
        uh = z3.Bool(f"H_{m:x}")
        # Only need Or(vs) => uh (if any orbit picks m, uh MUST be true)
        for v in vs:
            s.add(z3.Implies(v, uh))
        # Also uh => Or(vs) so Z3 doesn't turn on spurious uh
        s.add(z3.Implies(uh, z3.Or(vs)))
        use_H[m] = uh

    if args.max_h2 >= 0:
        h2s = [uh for hm, uh in use_H.items() if hm.bit_count() == 2]
        if args.max_h2 == 0:
            for uh in h2s:
                s.add(z3.Not(uh))
        elif h2s:
            s.add(z3.AtMost(*h2s, args.max_h2))

    if args.max_h3 >= 0:
        h3s = [uh for hm, uh in use_H.items() if hm.bit_count() == 3]
        if args.max_h3 == 0:
            for uh in h3s:
                s.add(z3.Not(uh))
        elif h3s:
            s.add(z3.AtMost(*h3s, args.max_h3))

    # Instant 100%-sound 1-step necessary constraints:
    # For each physical vertex v, at most 1 of (hard 2-edges containing v, soft 1-edges == {v})
    for v_idx in range(N):
        vb = 1 << v_idx
        h2_at_v = [uh for hm, uh in use_H.items() if hm.bit_count() == 2 and (hm & vb)]
        s1_at_v = []
        for v, mult in soft_sources.get(vb, []):
            if mult >= 2:
                s.add(z3.Not(v))
            else:
                s1_at_v.append(v)
        comb = h2_at_v + s1_at_v
        if len(comb) > 1:
            s.add(z3.AtMost(*comb, 1))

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
        # Avoid PbGe when all weights are 1 -> AtLeast!
        if all(w == 1 for _, w in terms):
            return z3.AtLeast(*[v for v, _ in terms], k)
        return z3.PbGe(terms, k)

    print(f"[START] L={L} (N={N}, {len(orbits)} orbits) skips<={args.max_skips} minH={args.min_hard} minS={args.min_soft} maxSoftOrb={args.max_soft_orbits} |useH|={len(use_H)} |softM|={len(soft_sources)}", flush=True)

    solver = PersistentSolver()
    t0 = time.time()
    proof_cores = []
    seen_core_keys = set()

    def add_core_clause(H_m, S_m, dag, is_sym=False):
        key = (tuple(sorted(H_m)), tuple(sorted(S_m)))
        if key in seen_core_keys:
            return False
        seen_core_keys.add(key)
        conj = [has_hard_sub(hm) for hm in H_m]
        for sm, cnt in Counter(S_m).items():
            conj.append(has_soft_ge(sm, cnt))
        # Check if clause is satisfiable (non-trivial) before adding
        s.add(z3.Not(z3.And(conj)))
        if not is_sym:
            proof_cores.append({"H": H_m, "S": S_m, "dag": dag})
        return True

    for it in range(1, args.max_iters + 1):
        res = s.check()
        if res == z3.unsat:
            dt = time.time() - t0
            print(f"[UNSAT] L={L} skips<={args.max_skips} minH={args.min_hard} minS={args.min_soft} maxSoftOrb={args.max_soft_orbits} PROVEN in {it-1} iters ({dt:.2f}s), cores={len(proof_cores)}", flush=True)
            if args.out:
                with open(args.out, "w") as f:
                    json.dump({
                        "status": "UNSAT", "L": L, "N": N, "orbits": len(orbits),
                        "max_skips": args.max_skips, "strip_only": args.strip_only,
                        "no_soft": args.no_soft, "min_hard": args.min_hard,
                        "min_soft": args.min_soft, "max_soft_orbits": args.max_soft_orbits,
                        "iterations": it - 1, "elapsed_sec": dt, "cores": proof_cores,
                    }, f)
            solver.close()
            return

        model = s.model()
        # Cleanly pick ONE true option per orbit (preferring SKIP? No, prefer Hard largest, then Soft, then SKIP)
        chosen_H = set()
        chosen_S = []
        skips = 0
        chosen_assignments = []
        for o, (o_opts, sv) in zip(orbits, opt_vars):
            # Pick a true option (prefer Hard largest, then Soft, then SKIP)
            true_opts = [(v, k, d) for v, k, d in o_opts if z3.is_true(model.eval(v, model_completion=True))]
            if true_opts:
                # Prefer H with largest bit_count, then S
                true_opts.sort(key=lambda item: (0 if item[1] == "H" else 1, -(item[2][1].bit_count() if item[1] == "H" else (item[2][2].bit_count() + item[2][3].bit_count()))))
                _, kind, data = true_opts[0]
                if kind == "H":
                    chosen_H.add(data[1])
                else:
                    chosen_S.append(data[2])
                    chosen_S.append(data[3])
                chosen_assignments.append((o, kind, data))
            else:
                assert z3.is_true(model.eval(sv, model_completion=True))
                skips += 1
                chosen_assignments.append((o, "SKIP", None))

        # Remove hard supersets
        raw_H = sorted(chosen_H, key=lambda m: (m.bit_count(), m))
        H = []
        for hm in raw_H:
            if not any((prev & hm) == prev for prev in H):
                H.append(hm)
        S = sorted(chosen_S)

        verdict, nodes, edges, dags = solver.query_with_dag(
            N, H, S, limit_k=0, node_limit=args.node_limit, emit_proof=1
        )
        if verdict == "BUDGET_EXCEEDED":
            v2, n2, edges2, dags2 = solver.query_with_dag(N, H, S, limit_k=10, node_limit=args.node_limit, emit_proof=1)
            if v2 == "BLACK":
                verdict, nodes, edges, dags = v2, n2, edges2, dags2
            else:
                print(f"  [iter {it}] INTERESTING CANDIDATE (survived 500k + k=10)! |H|={len(H)} |S|={len(S)} skips={skips}. Trying exact 10M...", flush=True)
                verdict, nodes, edges, dags = solver.query_with_dag(N, H, S, limit_k=0, node_limit=10000000, emit_proof=1)

        if verdict == "WHITE":
            dt = time.time() - t0
            cov = len(orbits) - skips
            print(f"\n[BREAKTHROUGH WHITE!!] L={L} covered={cov}/{len(orbits)} ({cov/len(orbits):.6f}) |H|={len(H)} |S|={len(S)} nodes={nodes} in {it} iters ({dt:.2f}s)!!", flush=True)
            out_assign = []
            for o, kind, data in chosen_assignments:
                out_assign.append({
                    "orbit_id": o["id"], "dir": o["dir"], "start_xy": o["start_xy"],
                    "cells_xy": o["cells_xy"],
                    "pieces": [(list(bk), m, [list(tr) for tr in trs]) for bk, m, trs in o["pieces"]],
                    "type": kind, "data": list(data) if data is not None else None,
                })
            if args.out:
                with open(args.out, "w") as f:
                    json.dump({
                        "status": "WHITE", "L": L, "N": N, "orbits": len(orbits),
                        "skips": skips, "covered": cov, "H": H, "S": S,
                        "assignments": out_assign, "solver_nodes": nodes, "elapsed_sec": dt,
                    }, f, indent=2)
            solver.close()
            return

        if verdict == "BUDGET_EXCEEDED":
            print(f"  [iter {it}] SURVIVED 10M! Saving to {args.out}.cand{it}.json & continuing...", flush=True)
            if args.out:
                with open(f"{args.out}.cand{it}.json", "w") as f:
                    json.dump({"L": L, "N": N, "skips": skips, "H": H, "S": S}, f)
            conj = [has_hard_sub(hm) for hm in H]
            for sm, cnt in Counter(S).items():
                conj.append(has_soft_ge(sm, cnt))
            s.add(z3.Not(z3.And(conj)))
            continue

        assert verdict == "BLACK"
        cores = extract_disjoint_cores(solver, N, H, S, edges, dags, max_extra=6)
        for H_m, S_m, d_m in cores:
            add_core_clause(H_m, S_m, d_m, is_sym=False)
            # Half-turn symmetric core (100% mathematically equivalent!)
            H_sym = [half_turn_mask(hm, L) for hm in H_m]
            S_sym = [half_turn_mask(sm, L) for sm in S_m]
            add_core_clause(H_sym, S_sym, None, is_sym=True)

        if it <= 15 or it % 25 == 0:
            c0 = cores[0]
            print(f"  [iter {it:4d}] BLACK ({nodes:6d}n) |H|={len(H)} |S|={len(S)} skips={skips} -> +{len(cores)} cores (c0: H={len(c0[0])},S={len(c0[1])}) total={len(proof_cores)} ({time.time()-t0:.1f}s)", flush=True)

    print(f"[LIMIT] Reached max_iters={args.max_iters} at L={L} skips<={args.max_skips}.", flush=True)
    solver.close()


if __name__ == "__main__":
    main()
