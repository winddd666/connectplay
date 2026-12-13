#!/usr/bin/env python3
"""Explore W=12 slanted strip projections, per-direction frontiers, and cross-cost Pareto frontiers."""

from collections import Counter, defaultdict
from itertools import product

DIRECTIONS = ((1, 0), (-1, -1), (0, -1), (1, -1))
DIR_NAMES = ("H", "D+", "V", "D-")
W = 12


def projections12(direction: tuple[int, int], start: int) -> tuple[frozenset[int], ...]:
    dx, dy = direction
    strips = defaultdict(set)
    for i in range(7):
        strip, r = divmod(start + i * dx - 2 * i * dy, W)
        strips[strip].add(r)
    return tuple(frozenset(s) for s in strips.values())


def pat_str(p: frozenset[int]) -> str:
    return "".join(f"{r:x}" for r in sorted(p))


def fam_str(f: frozenset[frozenset[int]]) -> str:
    return ",".join(sorted(pat_str(p) for p in f))


def model_str(m: tuple[frozenset[frozenset[int]], ...]) -> str:
    return "/".join(fam_str(f) for f in m)


def weaker_fam(left: frozenset[frozenset[int]], right: frozenset[frozenset[int]]) -> bool:
    """True iff every target in left contains some target in right (so defending right defends left)."""
    return all(any(a <= b for a in right) for b in left)


def weaker_model(left, right) -> bool:
    return all(weaker_fam(lf, rf) for lf, rf in zip(left, right, strict=True))


def reflect_fam(f: frozenset[frozenset[int]]) -> frozenset[frozenset[int]]:
    return frozenset(frozenset(W - 1 - r for r in p) for p in f)


def reflect_model(m):
    return tuple(reflect_fam(f) for f in m)


def dir_states(direction: tuple[int, int], max_skip: int) -> dict[frozenset[frozenset[int]], int]:
    """Compute all minimal antichain families achievable with <= max_skip skipped classes,
    recording the minimum cost (number of skips) needed for each family."""
    states: dict[frozenset[frozenset[int]], int] = {frozenset(): 0}
    for start in range(W):
        choices = [p for p in projections12(direction, start) if len(p) >= 2]
        new: dict[frozenset[frozenset[int]], int] = {}
        for fam, used in states.items():
            # Option 1: skip this class
            if used < max_skip:
                c = used + 1
                if c < new.get(fam, max_skip + 1):
                    new[fam] = c
            # Option 2: pick one part
            for part in choices:
                targets = fam | {part}
                small = frozenset(p for p in targets if not any(q < p for q in targets))
                if used < new.get(small, max_skip + 1):
                    new[small] = used
        # Prune dominated states at each step (only prune if dominated by <= cost)
        # Wait: can we prune at intermediate steps? Yes, if g is weaker than f AND c(g) <= c(f),
        # then for all remaining starts, g can make the exact same choices as f and stay weaker with <= cost!
        items = list(new.items())
        pruned = {}
        for f, cost in items:
            if not any(g != f and c <= cost and weaker_fam(g, f) for g, c in items):
                pruned[f] = cost
        states = pruned
    return states


def global_pareto_dir(states: dict[frozenset[frozenset[int]], int], max_cost: int):
    """Return families in states with cost <= max_cost that are NOT strictly dominated by ANY
    other family in states with cost <= max_cost (regardless of whether the weaker one has higher cost!)."""
    sub = {f: c for f, c in states.items() if c <= max_cost}
    return {
        f: c
        for f, c in sub.items()
        if not any(g != f and weaker_fam(g, f) for g in sub)
    }


def main():
    print("=== 1. Projections per direction on W=12 ===")
    for name, d in zip(DIR_NAMES, DIRECTIONS):
        print(f"\nDirection {name} {d} (delta_r = {d[0] - 2*d[1]}):")
        for s in range(W):
            projs = projections12(d, s)
            ps = [pat_str(p) for p in sorted(projs, key=lambda x: (-len(x), min(x)))]
            print(f"  start={s:2d}: {ps}")

    print("\n=== 2. Per-direction frontiers (standard c <= cost pruning) for max_skip=2 ===")
    dir_frontiers = {}
    for name, d in zip(DIR_NAMES, DIRECTIONS):
        st = dir_states(d, 2)
        dir_frontiers[name] = st
        cnt = Counter(st.values())
        print(f"{name:2s}: total={len(st):3d}  cost0={cnt[0]:2d}  cost1={cnt[1]:2d}  cost2={cnt[2]:2d}")
        for cost in (0, 1, 2):
            fams = sorted([f for f, c in st.items() if c == cost], key=fam_str)
            min_sizes = Counter(min(len(p) for p in f) if f else 0 for f in fams)
            print(f"    cost={cost}: min_target_len dist = {dict(sorted(min_sizes.items()))}")
            if len(fams) <= 10:
                for f in fams:
                    print(f"      [{cost}] {fam_str(f)}")

    print("\n=== 3. Per-direction GLOBAL cross-cost Pareto (weakest at each budget K=0,1,2) ===")
    for K in (0, 1, 2):
        print(f"\n--- Budget K={K} ---")
        for name in DIR_NAMES:
            gp = global_pareto_dir(dir_frontiers[name], K)
            cnt = Counter(gp.values())
            print(f"  {name:2s}: global_pareto={len(gp):3d} (by true min-cost: {dict(sorted(cnt.items()))})")
            if len(gp) <= 15:
                for f in sorted(gp, key=fam_str):
                    print(f"    [true_cost={gp[f]}] {fam_str(f)}")

    print("\n=== 4. Full 4-direction model counts (c <= cost frontier) ===")
    opts = [dir_frontiers[n] for n in DIR_NAMES]
    models_by_cost = defaultdict(list)
    for m in product(*opts):
        c = sum(o[f] for o, f in zip(opts, m))
        if c <= 2:
            models_by_cost[c].append(m)
    for c in (0, 1, 2):
        ms = models_by_cost[c]
        reps = [m for m in ms if model_str(m) <= model_str(reflect_model(m))]
        ge4 = [m for m in ms if all(all(len(p) >= 4 for p in f) for f in m)]
        ge4_reps = [m for m in ge4 if model_str(m) <= model_str(reflect_model(m))]
        print(f"cost={c}: total={len(ms):6d}, mod_sym={len(reps):6d}, all_targets>=4: total={len(ge4)}, mod_sym={len(ge4_reps)}")

    print("\n=== 5. Global Cross-Cost Pareto Frontier across ALL 4 directions for cost <= K ===")
    # Note: for a product of 4 posets with additive cost sum(c_i) <= K,
    # M = (f0,f1,f2,f3) with sum(c_i) <= K is NOT dominated by any M' with sum(c'_i) <= K
    # iff there is NO M' != M with sum(c'_i) <= K and weaker(f'_i, f_i) for all i.
    # Notice: if sum(c_i) < K, we can try increasing any single coordinate's cost by up to K - sum(c_i)!
    # Let's compute this cleanly using per-direction dominance maps!
    for K in (0, 1, 2):
        # For each dir i and family f in opts[i], find all g in opts[i] with weaker_fam(g, f),
        # and specifically the minimal cost among g strictly weaker than f, or all g <= f.
        all_m = []
        for c in range(K + 1):
            all_m.extend((m, c) for m in models_by_cost[c])

        # Precompute for each dir and f: min_cost of any strictly weaker g in opts[i]
        strictly_weaker_min_cost = []
        for i in range(4):
            dmap = {}
            fams = list(opts[i].items())
            for f, cf in fams:
                sw = [cg for g, cg in fams if g != f and weaker_fam(g, f)]
                dmap[f] = min(sw) if sw else None
            strictly_weaker_min_cost.append(dmap)

        # Wait: could M be dominated by M' that changes MULTIPLE directions simultaneously?
        # Wait: if M' != M is weaker than M (weaker_fam(f'_i, f_i) for all i),
        # since M' != M, at least one coordinate j has f'_j != f_j and weaker_fam(f'_j, f_j).
        # Wait: could another coordinate k have f'_k != f_k with LOWER cost?
        # No! Because opts[k] already pruned anything dominated by a <= cost family,
        # so if f'_k != f_k and weaker_fam(f'_k, f_k), then c(f'_k) MUST BE STRICTLY GREATER than c(f_k)!
        # Let's double check that!
        # In opts[k], there is NO g != f with c(g) <= c(f) and weaker_fam(g, f).
        # Therefore, for ANY g != f in opts[k] with weaker_fam(g, f), we MUST have c(g) > c(f)!
        # Hence changing TWO coordinates only INCREASES the total cost strictly more than changing ONE coordinate!
        # Therefore, M is dominated by SOME M' != M with cost(M') <= K
        # IF AND ONLY IF there exists a SINGLE coordinate i and g != f_i in opts[i] with weaker_fam(g, f_i)
        # such that cost(M) - c(f_i) + c(g) <= K!
        # Let's verify this mathematically AND check directly!
        pareto = []
        for m, c in all_m:
            dominated = False
            for i in range(4):
                mc = strictly_weaker_min_cost[i][m[i]]
                if mc is not None and (c - opts[i][m[i]] + mc) <= K:
                    dominated = True
                    break
            if not dominated:
                pareto.append((m, c))
        reps = [(m, c) for m, c in pareto if model_str(m) <= model_str(reflect_model(m))]
        cost_dist = Counter(c for _, c in pareto)
        rep_cost_dist = Counter(c for _, c in reps)
        min_len_dist = Counter(min(len(p) for f in m for p in f) for m, _ in reps)
        print(f"K={K}: global_pareto={len(pareto)} (by cost: {dict(sorted(cost_dist.items()))}), "
              f"mod_sym={len(reps)} (by cost: {dict(sorted(rep_cost_dist.items()))})")
        print(f"      mod_sym min_target_size dist: {dict(sorted(min_len_dist.items()))}")

    print("\n=== 6. Inspect ALL >=4-cell models at cost=0, 1, 2 (mod sym) ===")
    for c in (0, 1, 2):
        ge4_reps = sorted(
            [m for m in models_by_cost[c]
             if all(all(len(p) >= 4 for p in f) for f in m)
             and model_str(m) <= model_str(reflect_model(m))],
            key=model_str,
        )
        print(f"\n>=4-cell models at cost={c} ({len(ge4_reps)} mod sym):")
        for m in ge4_reps:
            costs = tuple(opts[i][m[i]] for i in range(4))
            print(f"  costs={costs}  {model_str(m)}")


if __name__ == "__main__":
    main()
