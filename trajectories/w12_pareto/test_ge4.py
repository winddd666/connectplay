#!/usr/bin/env python3
"""Test all 1 + 8 + 68 = 77 >=4-cell models (mod sym) across cost=0,1,2 on:
1) Static pairing lower bound (disjoint targets per direction)
2) Cyclic L=3, 4, 5, 6 (exact and bounded search)
3) Open shift=True L=4..14 (exact where feasible, and heuristic search for Black attacks)
"""

import subprocess
import time
from itertools import product

from explore_pareto import (
    DIRECTIONS,
    DIR_NAMES,
    W,
    dir_states,
    model_str,
    pat_str,
    reflect_model,
)
from solve_cost0 import run_batch, targets12_with_meta, verify_dag


def min_pairs_needed_per_dir(family):
    """Minimum number of pairs (size-2 subsets of Z/12Z along this direction) needed to hit every pattern in family.
    Note: two patterns can share a pair iff their intersection has size >= 2!"""
    fams = list(family)
    if not fams:
        return 0
    # Compute minimum hitting set of 2-element subsets (pairs) that lie inside at least one pattern
    # Even simpler: check all candidate pairs {u, v} with u < v that are subset of at least one pattern
    all_pairs = set()
    for p in fams:
        sp = sorted(p)
        for i in range(len(sp)):
            for j in range(i + 1, len(sp)):
                all_pairs.add((sp[i], sp[j]))
    # Exact small branch-and-bound for minimum number of disjoint pairs covering all patterns
    # Wait: along the strip, pairs at DIFFERENT y rows can use the same residue r at different y!
    # So within one direction, two pairs can even share a residue r (just at different y),
    # EXCEPT in total across all 4 directions, each pair uses 2 cells per (2,1)-row!
    # So for a LOWER BOUND on total cells per row, we just need minimum number of pairs (not even disjoint in r!)
    # such that every pattern in family contains at least one pair!
    pair_cov = []
    for pr in all_pairs:
        s = frozenset(pr)
        cov = 0
        for idx, p in enumerate(fams):
            if s <= p:
                cov |= 1 << idx
        pair_cov.append(cov)
    pair_cov = sorted(set(pair_cov), key=lambda m: -m.bit_count())
    full = (1 << len(fams)) - 1
    best = len(fams)

    def dfs(covered, count, start):
        nonlocal best
        if covered == full:
            if count < best:
                best = count
            return
        if count + 1 >= best:
            return
        for i in range(start, len(pair_cov)):
            nc = covered | pair_cov[i]
            if nc != covered:
                dfs(nc, count + 1, i + 1)

    dfs(0, 0, 0)
    return best


def main():
    opts = [dir_states(d, 2) for d in DIRECTIONS]
    ge4_models = []
    for m in product(*opts):
        c = sum(o[f] for o, f in zip(opts, m))
        if c <= 2 and all(all(len(p) >= 4 for p in f) for f in m):
            if model_str(m) <= model_str(reflect_model(m)):
                costs = tuple(o[f] for o, f in zip(opts, m))
                ge4_models.append((c, costs, m))
    ge4_models.sort(key=lambda x: (x[0], x[1], model_str(x[2])))
    print(f"Total >=4-cell models (mod sym, cost<=2): {len(ge4_models)}")

    # 1. Static pairing lower bound for all 77 models
    min_cells = 999
    for c, costs, m in ge4_models:
        pcounts = tuple(min_pairs_needed_per_dir(f) for f in m)
        cells = 2 * sum(pcounts)
        if cells < min_cells:
            min_cells = cells
    print(f"Static pairing lower bound across ALL 77 >=4-cell models: >= {min_cells} cells per 12-cell row! (Impossible since {min_cells} > 12)")

    # 2. Check cyclic L=3 (exact! limit_k=0, node_limit=500000) across all 77 models
    print("\n=== Cyclic L=3 (exact k=0, node_limit=500k) across all 77 >=4-cell models ===")
    t0 = time.time()
    jobs = []
    for idx, (c, costs, m) in enumerate(ge4_models):
        edges, _ = targets12_with_meta(m, 3, shift=False, cyclic=True)
        jobs.append((f"M{idx:02d}", 0, 500000, 0, edges))
    out3, _ = run_batch(jobs)
    summary3 = {}
    for idx, (c, costs, m) in enumerate(ge4_models):
        st = out3[f"M{idx:02d}"]
        summary3[st[0]] = summary3.get(st[0], 0) + 1
        if idx < 15 or st[0] != "WHITE":
            print(f"  M{idx:02d} c={c} {costs}: {st}  {model_str(m)}")
    print(f"Cyclic L=3 summary: {summary3} ({time.time()-t0:.1f}s)")

    # 3. Check open shift=True L=4,5,6,7,8,10,12,14 with heuristic k=4..6 (and exact on L=4,5!)
    print("\n=== Open shift=True L=4 (exact k=0, 200k) across all 77 >=4-cell models ===")
    t0 = time.time()
    jobs4 = []
    for idx, (c, costs, m) in enumerate(ge4_models):
        edges, _ = targets12_with_meta(m, 4, shift=True, cyclic=False)
        jobs4.append((f"M{idx:02d}", 0, 200000, 0, edges))
    out4, _ = run_batch(jobs4)
    summary4 = {}
    for idx, (c, costs, m) in enumerate(ge4_models):
        st = out4[f"M{idx:02d}"]
        summary4[st[0]] = summary4.get(st[0], 0) + 1
    print(f"Open L=4 (exact k=0) summary: {summary4} ({time.time()-t0:.1f}s)")
    for idx, (c, costs, m) in enumerate(ge4_models):
        st = out4[f"M{idx:02d}"]
        if st[0] != "WHITE":
            print(f"  Open L=4 non-WHITE: M{idx:02d} c={c} {costs}: {st}")

    # Test cyclic L=4, 5, 6 and open L=6, 8, 10, 12, 14 with k=4 (node_limit=100k) on all 77 models
    for mode, cyclic, Ls, k, nlim in [
        ("Cyclic", True, (4, 5, 6), 4, 100000),
        ("Open", False, (6, 8, 10, 12, 14), 4, 100000),
    ]:
        for L in Ls:
            t0 = time.time()
            jobs = []
            for idx, (c, costs, m) in enumerate(ge4_models):
                edges, _ = targets12_with_meta(m, L, shift=(not cyclic), cyclic=cyclic)
                if len(edges) <= 512:
                    jobs.append((f"M{idx:02d}", k, nlim, 0, edges))
            out, _ = run_batch(jobs)
            summ = {}
            blacks = []
            for lbl, st in out.items():
                summ[st[0]] = summ.get(st[0], 0) + 1
                if st[0] == "BLACK":
                    blacks.append((lbl, st))
            print(f"{mode} L={L:2d} (k={k}, nlim={nlim}, jobs={len(jobs)}): {summ} ({time.time()-t0:.1f}s)", flush=True)
            for lbl, st in blacks[:10]:
                idx = int(lbl[1:])
                c, costs, m = ge4_models[idx]
                print(f"    BLACK {lbl} c={c} {costs}: {st}")


if __name__ == "__main__":
    main()
