#!/usr/bin/env python3
"""Fast 8-core parallel analysis of all 315 cost=0 models and their sub-model structure."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import time

from explore_pareto import (
    DIRECTIONS,
    DIR_NAMES,
    W,
    dir_states,
    fam_str,
    model_str,
    pat_str,
    reflect_model,
    weaker_model,
)
from solve_cost0 import run_batch, targets12_with_meta, verify_dag


def solve_chunk(args):
    chunk, L, limit_k, node_lim, emit = args
    jobs = []
    metas = {}
    edgemap = {}
    for idx, m in chunk:
        edges, meta = targets12_with_meta(m, L, shift=True)
        if len(edges) <= 512:
            lbl = f"M{idx}"
            jobs.append((lbl, limit_k, node_lim, emit, edges))
            metas[lbl] = meta
            edgemap[lbl] = edges
    if not jobs:
        return []
    out, dags = run_batch(jobs)
    results = []
    for idx, m in chunk:
        lbl = f"M{idx}"
        if lbl not in out:
            continue
        st = out[lbl]
        if st[0] == "BLACK":
            rows = dags[lbl] if emit else []
            sub = None
            stats = None
            if emit:
                _, free, depth, used_mask = verify_dag(edgemap[lbl], rows)
                sub_sets = [set(), set(), set(), set()]
                for ei in range(len(edgemap[lbl])):
                    if used_mask & (1 << ei):
                        di, part, _ = metas[lbl][ei]
                        sub_sets[di].add(part)
                sub = tuple(frozenset(s) for s in sub_sets)
                stats = (used_mask.bit_count(), free.bit_count(), depth)
            results.append((idx, "BLACK", st, sub, stats, rows))
        else:
            results.append((idx, st[0], st, None, None, None))
    return results


def main():
    t0 = time.time()
    opts = [dir_states(d, 0) for d in DIRECTIONS]
    cost0 = [m for m in product(*opts)]
    reps = sorted([m for m in cost0 if model_str(m) <= model_str(reflect_model(m))], key=model_str)

    unsolved = list(enumerate(reps))
    solved = {}
    witnesses = []

    for L, k, nlim in [(4, 4, 20000), (5, 4, 30000), (6, 4, 50000)]:
        # First filter by existing witnesses
        still = []
        for idx, m in unsolved:
            mr = reflect_model(m)
            hit = next((wi for wi, (sub, *_) in enumerate(witnesses) if weaker_model(sub, m) or weaker_model(sub, mr)), None)
            if hit is not None:
                solved[idx] = ("WITNESS", hit)
            else:
                still.append((idx, m))
        unsolved = still
        if not unsolved:
            break
        # Parallelize across 8 workers
        chunks = [unsolved[i::8] for i in range(8)]
        next_unsolved = []
        with ProcessPoolExecutor(max_workers=8) as ex:
            for res_list in ex.map(solve_chunk, [(c, L, k, nlim, 1) for c in chunks if c]):
                for idx, status, st, sub, stats, rows in res_list:
                    if status == "BLACK":
                        wi = len(witnesses)
                        witnesses.append((sub, L, stats, rows))
                        solved[idx] = ("DIRECT", wi)
                    else:
                        next_unsolved.append((idx, reps[idx]))
        unsolved = next_unsolved
        print(f"L={L}: solved={len(solved)}/{len(reps)}, remaining={len(unsolved)}, elapsed={time.time()-t0:.1f}s")

    # Deduplicate/minimize witness set (keep only non-redundant witnesses)
    print(f"\nRemaining {len(unsolved)} cost=0 models:")
    min_lens = Counter()
    for idx, m in unsolved:
        ml = min(len(p) for f in m for p in f)
        min_lens[ml] += 1
        # Show compact summary: short patterns (<7) per direction
        short = "/".join(",".join(sorted(pat_str(p) for p in f if len(p) < 7)) for f in m)
        print(f"  [{idx:3d}] min_len={ml}  {short}")
    print("Remaining min_len distribution:", dict(sorted(min_lens.items())))


if __name__ == "__main__":
    main()
