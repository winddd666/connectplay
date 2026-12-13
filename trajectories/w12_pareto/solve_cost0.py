#!/usr/bin/env python3
"""Solve all 315 cost=0 models (mod sym) on open windows L=4..10 and extract minimal sub-model witnesses."""

import subprocess
import time
from collections import Counter
from itertools import product

from explore_pareto import (
    DIRECTIONS,
    DIR_NAMES,
    W,
    dir_states,
    model_str,
    pat_str,
    reflect_model,
    weaker_model,
)
from test_submodels import SOLVER, targets12


def run_batch(jobs):
    lines = []
    for label, limit_k, node_limit, emit_proof, edges in jobs:
        parts = [label, str(limit_k), str(node_limit), str(emit_proof), str(len(edges))]
        for e in edges:
            parts.append(str(len(e)))
            parts.extend(str(v) for v in e)
        lines.append(" ".join(parts))
    inp = "\n".join(lines) + "\n"
    res = subprocess.run([SOLVER], input=inp, text=True, capture_output=True, check=True)
    out = {}
    cur_label = None
    dags = {}
    for line in res.stdout.splitlines():
        if line.startswith("DAG "):
            dags[cur_label].append([int(x) for x in line.split()[1:]])
        else:
            toks = line.split()
            cur_label = toks[0]
            out[cur_label] = toks[1:]
            dags[cur_label] = []
    return out, dags


def verify_dag(edges: list[list[int]], rows: list[list[int]]) -> tuple[int, int, int, int]:
    """Generalized arbitrary-bitmask bottom-up DAG verifier (from audit_slanted_strip.py).
    Returns (black_req, free_cells, depth, used_edges_mask)."""
    edge_masks = []
    for e in edges:
        m = 0
        for v in e:
            m |= 1 << v
        edge_masks.append(m)

    plans = []
    for row in rows:
        if len(row) < 2 or row[0] < 0:
            raise ValueError(f"invalid move row: {row}")
        x = 1 << row[0]
        if row[1] < 0:
            j = -1 - row[1]
            if len(row) != 2 or j >= len(edge_masks) or not (edge_masks[j] & x):
                raise ValueError(f"invalid terminal target: {row}")
            plans.append((edge_masks[j] ^ x, x, 1, 1 << j))
            continue

        required = 0
        used = 0
        free = x
        common = -1
        depth = 0
        for j in row[1:]:
            if not (0 <= j < len(plans)):
                raise ValueError(f"invalid child {j}")
            cb, cf, cd, cu = plans[j]
            if cf & x:
                raise ValueError("cell reused")
            common &= cf
            required |= cb
            free |= cf
            used |= cu
            if cd > depth:
                depth = cd
        if common:
            raise ValueError("a White reply hits all children")
        if required & ~x & free:
            raise ValueError("conflicting cell requirements")
        plans.append((required & ~x, free, depth + 1, used))

    if not plans or plans[-1][0] != 0:
        raise ValueError("no attack from empty position")
    return plans[-1]


def targets12_with_meta(model, length: int, *, shift: bool = True, cyclic: bool = False):
    edges = []
    meta = []  # (dir_idx, pattern_frozenset, y)
    for y in range(-6, length + 7):
        if cyclic and not (0 <= y < length):
            continue
        for di, ((dx, dy), family) in enumerate(zip(DIRECTIONS, model, strict=True)):
            for part in sorted(family, key=lambda p: sorted(p)):
                spart = sorted(part)
                verts = []
                for i, r in enumerate(spart):
                    if r != spart[0] + i * (dx - 2 * dy):
                        raise ValueError("nonconsecutive")
                    t = y + i * dy + (r // 2 if shift else 0)
                    if cyclic:
                        t %= length
                    if not (0 <= t < length):
                        break
                    verts.append(W * t + r)
                else:
                    edges.append(verts)
                    meta.append((di, part, y))
    return edges, meta


def main():
    t0 = time.time()
    opts = [dir_states(d, 0) for d in DIRECTIONS]
    cost0 = [m for m in product(*opts)]
    reps = sorted([m for m in cost0 if model_str(m) <= model_str(reflect_model(m))], key=model_str)
    print(f"Cost=0: {len(cost0)} total, {len(reps)} mod sym")

    # Track solved models and extracted sub-model witnesses
    # Witness = (sub_model, L, dag_rows, used_edges_count, depth, cells_count)
    witnesses = []
    unsolved = list(reps)
    solved_by = {}

    for L, limit_k, node_lim in [
        (4, 4, 20000),
        (5, 4, 30000),
        (6, 4, 50000),
        (7, 4, 100000),
        (8, 5, 200000),
        (9, 5, 300000),
        (10, 6, 400000),
    ]:
        if not unsolved:
            break
        # First filter out any unsolved already dominated by existing witnesses (or their reflections)
        still = []
        for m in unsolved:
            mr = reflect_model(m)
            hit = None
            for wi, (sub, wL, *_) in enumerate(witnesses):
                if weaker_model(sub, m) or weaker_model(sub, mr):
                    hit = wi
                    break
            if hit is not None:
                solved_by[m] = ("WITNESS", hit)
            else:
                still.append(m)
        unsolved = still
        if not unsolved:
            break

        # Test remaining in small batches, updating witnesses dynamically!
        # Sort by min_target_len ascending so easiest 2-cell / 3-cell models go first
        unsolved.sort(key=lambda m: (min(len(p) for f in m for p in f), model_str(m)))
        next_unsolved = []
        idx = 0
        newly_broken = 0
        newly_covered = 0
        while idx < len(unsolved):
            m = unsolved[idx]
            idx += 1
            mr = reflect_model(m)
            # Re-check against newly added witnesses
            hit = None
            for wi, (sub, wL, *_) in enumerate(witnesses):
                if weaker_model(sub, m) or weaker_model(sub, mr):
                    hit = wi
                    break
            if hit is not None:
                solved_by[m] = ("WITNESS", hit)
                newly_covered += 1
                continue

            edges, meta = targets12_with_meta(m, L, shift=True)
            if len(edges) > 512:
                next_unsolved.append(m)
                continue
            out, dags = run_batch([(f"m", limit_k, node_lim, 1, edges)])
            st = out["m"]
            if st[0] == "BLACK":
                rows = dags["m"]
                _, free, depth, used_mask = verify_dag(edges, rows)
                # Extract minimal sub-model of patterns actually used in this DAG!
                sub_sets = [set(), set(), set(), set()]
                for ei in range(len(edges)):
                    if used_mask & (1 << ei):
                        di, part, _ = meta[ei]
                        sub_sets[di].add(part)
                sub = tuple(frozenset(s) for s in sub_sets)
                wi = len(witnesses)
                witnesses.append((sub, L, rows, used_mask.bit_count(), depth, free.bit_count()))
                solved_by[m] = ("DIRECT", wi)
                newly_broken += 1
            else:
                next_unsolved.append(m)
        unsolved = next_unsolved
        print(
            f"After L={L:2d} (k={limit_k}, nodes={node_lim}): "
            f"newly_broken={newly_broken}, covered_by_new={newly_covered}, "
            f"total_witnesses={len(witnesses)}, remaining={len(unsolved)}, "
            f"elapsed={time.time()-t0:.1f}s",
            flush=True,
        )

    print(f"\n=== Cost=0 Summary ===")
    print(f"Solved: {len(solved_by)} / {len(reps)} using ONLY {len(witnesses)} sub-model witnesses!")
    print(f"Remaining unsolved ({len(unsolved)}):")
    for m in unsolved:
        min_l = min(len(p) for f in m for p in f)
        print(f"  min_len={min_l}  {model_str(m)}")

    print(f"\nWitnesses ({len(witnesses)}):")
    for wi, (sub, L, rows, ne, dep, nc) in enumerate(witnesses):
        print(f"  W{wi:02d}: L={L:2d} edges={ne:2d} cells={nc:2d} depth={dep:2d}  {model_str(sub)}")


if __name__ == "__main__":
    main()
