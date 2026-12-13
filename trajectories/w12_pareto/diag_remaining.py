#!/usr/bin/env python3
"""Diagnostic test on the remaining 51 cost=0 models with varied limit_k and move ordering."""

from concurrent.futures import ProcessPoolExecutor
from itertools import product
import time

from explore_pareto import DIRECTIONS, dir_states, model_str, pat_str, reflect_model
from solve_cost0 import run_batch, targets12_with_meta, verify_dag


def main():
    opts = [dir_states(d, 0) for d in DIRECTIONS]
    cost0 = [m for m in product(*opts)]
    reps = sorted([m for m in cost0 if model_str(m) <= model_str(reflect_model(m))], key=model_str)

    # Test representative unsolved models:
    # 62: H:01, D+:0123, V:4-cell
    # 262: H:0123, D+:01, V:4-cell
    # 237: H:012, D+:ab, V:4-cell
    # 162: H:012, D+:012, V:4-cell
    # 187: H:012, D+:0123, V:4-cell
    # 287: H:0123, D+:012, V:4-cell
    # 307: H:0123, D+:0123, V:024
    # 306: H:0123, D+:0123, V:024,135
    # 310: H:0123, D+:0123, V:135
    # 311: W12_TRUE (4-cell)
    test_ids = [62, 262, 237, 162, 187, 287, 307, 306, 310, 311]
    for tid in test_ids:
        m = reps[tid]
        short = "/".join(",".join(sorted(pat_str(p) for p in f if len(p) < 7)) for f in m)
        print(f"\n=== Model [{tid}] {short} ===")
        for L in (4, 5, 6, 7, 8):
            edges, _ = targets12_with_meta(m, L, shift=True)
            if len(edges) > 512:
                continue
            jobs = []
            for k in (8, 16, 0):
                nlim = 100000 if k else 200000
                jobs.append((f"L{L}_k{k}", k, nlim, 0, edges))
            out, _ = run_batch(jobs)
            row = "  ".join(f"k={k}:{out[f'L{L}_k{k}'][0]}({out[f'L{L}_k{k}'][1]})" for k in (8, 16, 0))
            print(f"  L={L} (e={len(edges):3d}): {row}", flush=True)
            if any(out[f"L{L}_k{k}"][0] == "BLACK" for k in (8, 16, 0)):
                break


if __name__ == "__main__":
    main()
