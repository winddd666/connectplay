#!/usr/bin/env python3
"""
Track 44: 2D Brick-Wall Tiling (W x H, shift s) direct 7-in-a-row hypergraph scanner.
Tiling: T_{i,j} = [0..W-1]x[0..H-1] + i*(W, 0) + j*(s, H)
No vertical-strip double-cutting: every 4-direction 7-in-a-row in Z^2 is directly
projected onto its intersecting bricks and assigned to a single brick (zero communication).
"""

import json
import os
import sys
from collections import defaultdict

DIRS = [(1, 0), (0, 1), (1, 1), (1, -1)]


def brick_coords(x, y, W, H, s):
    j, yl = divmod(y, H)
    i, xl = divmod(x - j * s, W)
    return (i, j), yl * W + xl


def reduce_antichain(masks):
    # Sort by popcount ascending, keep minimal masks
    uniq = sorted(set(masks), key=lambda m: (m.bit_count(), m))
    res = []
    for m in uniq:
        if any((e & m) == e for e in res):
            continue
        res.append(m)
    return res


def compute_stats(edges, N):
    by_sz = defaultdict(int)
    es = 0.0
    for e in edges:
        k = e.bit_count()
        by_sz[k] += 1
        es += 2.0 ** (-k)
    return {
        "N": N,
        "num_edges": len(edges),
        "es": es,
        "es_per_cell": es / N,
        "s1": by_sz[1],
        "s2": by_sz[2],
        "s3": by_sz[3],
        "s4": by_sz[4],
        "s5": by_sz[5],
        "s6": by_sz[6],
        "s7": by_sz[7],
    }


def get_orbits(W, H, s):
    """Return list of orbits; each orbit is a list of unique local bitmasks (one per intersected brick)."""
    orbits = []
    for y0 in range(H):
        for x0 in range(W):
            for dx, dy in DIRS:
                bmap = defaultdict(int)
                for t in range(7):
                    b, idx = brick_coords(x0 + t * dx, y0 + t * dy, W, H, s)
                    bmap[b] |= (1 << idx)
                cands = sorted(set(bmap.values()), key=lambda m: (-m.bit_count(), m))
                orbits.append(cands)
    return orbits


def optimize_assignment(W, H, s, allow_free_cover=True):
    """
    Assign each 7-in-a-row orbit to one of its max-intersection bricks (or free-covered brick).
    Minimizes (size2_count, ES, size3_count).
    """
    orbits = get_orbits(W, H, s)

    # First restrict each orbit to max-popcount candidates (so we never artificially shrink edges)
    # Keep full candidates for free-cover pruning.
    max_cands = []
    for cands in orbits:
        mx = cands[0].bit_count()
        max_cands.append([m for m in cands if m.bit_count() == mx])

    # Step 1: Forced edges (orbits with unique max-intersection candidate)
    chosen = [None] * len(orbits)
    forced_masks = set()
    for idx, mc in enumerate(max_cands):
        if len(mc) == 1:
            chosen[idx] = mc[0]
            forced_masks.add(mc[0])

    cur_antichain = reduce_antichain(forced_masks)

    # Step 2: Check which remaining orbits are already covered by cur_antichain
    # (either via a max_cand or, if allow_free_cover, via any cand in orbits[idx])
    unresolved = []
    for idx, mc in enumerate(max_cands):
        if chosen[idx] is not None:
            continue
        check_pool = orbits[idx] if allow_free_cover else mc
        covered_m = None
        for m in check_pool:
            if any((e & m) == e for e in cur_antichain):
                covered_m = m
                break
        if covered_m is not None:
            chosen[idx] = covered_m
        else:
            unresolved.append(idx)

    # Step 3: Greedy assignment for unresolved ties (prefer candidates that appear in most unresolved orbits)
    # Process smallest max-size first (e.g., size 2/3 ties are most critical for ES)
    freq = defaultdict(int)
    for idx in unresolved:
        for m in max_cands[idx]:
            freq[m] += 1

    # Sort unresolved by (max_size asc, num_cands asc)
    unresolved.sort(key=lambda i: (max_cands[i][0].bit_count(), len(max_cands[i])))

    active_edges = list(cur_antichain)
    for idx in unresolved:
        check_pool = orbits[idx] if allow_free_cover else max_cands[idx]
        # Already covered?
        cov = None
        for m in check_pool:
            if any((e & m) == e for e in active_edges):
                cov = m
                break
        if cov is not None:
            chosen[idx] = cov
            continue
        # Pick max_cand that maximizes (count of other unresolved orbits it covers, -bit_count)
        best_m = max(max_cands[idx], key=lambda m: (freq[m], m))
        chosen[idx] = best_m
        active_edges.append(best_m)
        active_edges = reduce_antichain(active_edges)

    # Step 4: Free-cover cleanup: if an orbit's chosen edge is redundant because another brick
    # of the same orbit is covered by a DIFFERENT edge in active_edges, drop the redundant edge!
    if allow_free_cover:
        # Iteratively try removing each edge e in active_edges (largest ES contribution first, i.e., smallest size)
        changed = True
        while changed:
            changed = False
            active_edges.sort(key=lambda e: (e.bit_count(), e))
            for e in list(active_edges):
                trial = [x for x in active_edges if x != e]
                # Check if all orbits are still covered by trial
                ok = True
                for cands in orbits:
                    if not any(any((t & m) == t for t in trial) for m in cands):
                        ok = False
                        break
                if ok:
                    active_edges = trial
                    changed = True
                    break

    # Step 5: 1-swap local search on tie orbits to further reduce ES
    # Build mapping: for each edge in active_edges, which orbits rely ONLY on it
    # (Skip if too slow; orbits <= 256 so this is super fast)
    def score(edges):
        s2 = sum(1 for e in edges if e.bit_count() == 2)
        s3 = sum(1 for e in edges if e.bit_count() == 3)
        es = sum(2.0 ** (-e.bit_count()) for e in edges)
        return (s2, round(es, 12), s3, len(edges))

    cur_score = score(active_edges)
    # Try replacing any single edge e that is only needed by orbits having alternative max_cands
    for _pass in range(3):
        improved = False
        for e in list(active_edges):
            # Find orbits not covered without e
            without_e = [x for x in active_edges if x != e]
            uncovered = []
            for idx, cands in enumerate(orbits):
                if not any(any((t & m) == t for t in without_e) for m in cands):
                    uncovered.append(idx)
            if not uncovered:
                active_edges = without_e
                cur_score = score(active_edges)
                improved = True
                break
            # Check if a single alternative mask m (from max_cands of uncovered[0]) covers all uncovered
            alt_pool = [m for m in max_cands[uncovered[0]] if m != e]
            for alt in alt_pool:
                cand_edges = reduce_antichain(without_e + [alt])
                if all(any(any((t & m) == t for t in cand_edges) for m in orbits[u]) for u in uncovered):
                    sc = score(cand_edges)
                    if sc < cur_score:
                        active_edges = cand_edges
                        cur_score = sc
                        improved = True
                        break
            if improved:
                break
        if not improved:
            break

    return reduce_antichain(active_edges)


def verify_plane_coverage(W, H, s, edges, box_max=32):
    """
    Independent pure-Python zero-trust verifier on [0..box_max]^2:
    1) Verify brick partition has 0 overlap and 0 gaps on [-6..box_max+6]^2.
    2) Verify EVERY 4-direction 7-in-a-row starting in [0..box_max]^2 is covered by
       at least one brick's local edge in `edges`.
    """
    seen_global = {}
    for y in range(-6, box_max + 7):
        for x in range(-6, box_max + 7):
            b, idx = brick_coords(x, y, W, H, s)
            assert 0 <= idx < W * H
            key = (b, idx)
            if key in seen_global:
                return False, f"Overlap at {key}: {seen_global[key]} vs {(x,y)}"
            seen_global[key] = (x, y)

    total_lines = 0
    for y0 in range(box_max + 1):
        for x0 in range(box_max + 1):
            for dx, dy in DIRS:
                total_lines += 1
                bmap = defaultdict(int)
                for t in range(7):
                    b, idx = brick_coords(x0 + t * dx, y0 + t * dy, W, H, s)
                    bmap[b] |= (1 << idx)
                covered = False
                for m in bmap.values():
                    if any((e & m) == e for e in edges):
                        covered = True
                        break
                if not covered:
                    return False, f"Uncovered line start=({x0},{y0}) dir=({dx},{dy})"
    return True, f"OK ({total_lines} lines verified)"


def main():
    results = []
    for W in range(4, 17):
        for H in range(4, 17):
            N = W * H
            if N > 64:
                continue
            for s in range(0, W // 2 + 1):
                edges = optimize_assignment(W, H, s, allow_free_cover=True)
                ok, msg = verify_plane_coverage(W, H, s, edges, box_max=32)
                if not ok:
                    print(f"VERIFY FAILED for {W}x{H} s={s}: {msg}", file=sys.stderr)
                    sys.exit(1)
                st = compute_stats(edges, N)
                st.update({"W": W, "H": H, "s": s, "edges": edges})
                results.append(st)

    # Sort by (s1, s2, es_per_cell, s3, N)
    results.sort(key=lambda r: (r["s1"], r["s2"], r["es_per_cell"], r["s3"], r["N"]))

    out_json = "/tmp/connectplay-t44-brickwall/brickwall_scan.json"
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)

    print(f"Total brick-wall configs scanned & verified (0 leaks on [0..32]^2): {len(results)}")
    print("\n=== TOP 30 BRICK-WALLS (sorted by s2, ES/N, s3) ===")
    hdr = f"{'Rank':>4} {'WxH':>6} {'s':>2} {'N':>2} {'|E|':>4} {'ES':>8} {'ES/N':>8} {'s2':>3} {'s3':>3} {'s4':>3} {'s5':>3} {'s6':>3} {'s7':>3}"
    print(hdr)
    print("-" * len(hdr))
    for i, r in enumerate(results[:30], 1):
        print(f"{i:4d} {r['W']:2d}x{r['H']:<2d}  {r['s']:2d} {r['N']:2d} {r['num_edges']:4d} "
              f"{r['es']:8.4f} {r['es_per_cell']:8.5f} {r['s2']:3d} {r['s3']:3d} {r['s4']:3d} "
              f"{r['s5']:3d} {r['s6']:3d} {r['s7']:3d}")

    print("\n=== ZERO-SIZE-2 BRICK-WALLS (sorted by ES/N) ===")
    z2 = [r for r in results if r["s1"] == 0 and r["s2"] == 0]
    print(f"Count with s2 == 0: {len(z2)}")
    for i, r in enumerate(z2[:25], 1):
        print(f"{i:4d} {r['W']:2d}x{r['H']:<2d}  {r['s']:2d} {r['N']:2d} {r['num_edges']:4d} "
              f"{r['es']:8.4f} {r['es_per_cell']:8.5f} {r['s2']:3d} {r['s3']:3d} {r['s4']:3d} "
              f"{r['s5']:3d} {r['s6']:3d} {r['s7']:3d}")

    print("\n=== NOTABLE CONFIGS (Pluhar 8x4 s=4, 4x8 s=2, 6x8 s=3, 7x7 s=3, etc.) ===")
    notable = [(8, 4, 4), (8, 4, 0), (4, 8, 2), (10, 4, 5), (12, 4, 6), (8, 5, 4), (5, 8, 2),
               (6, 6, 3), (6, 7, 3), (7, 6, 3), (6, 8, 3), (8, 6, 4), (7, 7, 3), (8, 7, 4), (8, 8, 4)]
    rmap = {(r["W"], r["H"], r["s"]): r for r in results}
    for key in notable:
        if key in rmap:
            r = rmap[key]
            print(f"     {r['W']:2d}x{r['H']:<2d}  {r['s']:2d} {r['N']:2d} {r['num_edges']:4d} "
                  f"{r['es']:8.4f} {r['es_per_cell']:8.5f} {r['s2']:3d} {r['s3']:3d} {r['s4']:3d} "
                  f"{r['s5']:3d} {r['s6']:3d} {r['s7']:3d}")


if __name__ == "__main__":
    main()
