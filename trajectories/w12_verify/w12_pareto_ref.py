"""Independent reference enumerator for width-12 slanted strip S_0 = {0 <= x - 2y <= 11}.

Computes exact projections12(dir, start), per-direction minimal families for skip in {0, 1, 2},
and global cross-cost Pareto frontier for cost <= 2 modulo half-turn symmetry r -> 11 - r.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import product

WIDTH = 12
DIRECTIONS = ((1, 0), (-1, -1), (0, -1), (1, -1))
DIR_NAMES = ("H", "D+", "V", "D-")


def projections_w(direction: tuple[int, int], start: int, width: int = WIDTH) -> tuple[frozenset[int], ...]:
    """Split one actual rules-v1 7-in-a-row line starting at r=start into nonempty strip intersections."""
    dx, dy = direction
    strips: dict[int, set[int]] = defaultdict(set)
    for i in range(7):
        strip, r = divmod(start + i * dx - 2 * i * dy, width)
        strips[strip].add(r)
    return tuple(frozenset(s) for s in strips.values())


def weaker(left: frozenset[frozenset[int]], right: frozenset[frozenset[int]]) -> bool:
    """Return True iff every target in `left` contains some target in `right`
    (so defending `right` automatically defends `left` -> `left` is weaker / easier for White)."""
    return all(any(a <= b for a in right) for b in left)


def minimize_family(targets: frozenset[frozenset[int]]) -> frozenset[frozenset[int]]:
    """Keep only inclusion-minimal targets (since defending A automatically defends B if A subset B)."""
    return frozenset(p for p in targets if not any(q < p for q in targets))


def dir_frontier(direction: tuple[int, int], max_skip: int = 2, width: int = WIDTH) -> dict[frozenset[frozenset[int]], int]:
    """Exact per-direction Pareto frontier for skip budget 0..max_skip.

    Returns {family: min_skip_cost} where no strictly weaker family has <= cost.
    Note: A family F with min_skip_cost c means White skips at most c of the `width` start classes
    in this direction, and covers the remaining (width - c) classes via targets in F.
    """
    states: dict[frozenset[frozenset[int]], int] = {frozenset(): 0}
    for start in range(width):
        choices = [p for p in projections_w(direction, start, width) if len(p) >= 2]
        new: dict[frozenset[frozenset[int]], int] = {}
        # Option 1: skip this start class (costs +1)
        for f, used in states.items():
            if used < max_skip:
                c = used + 1
                if c < new.get(f, max_skip + 1):
                    new[f] = c
        # Option 2: pick one intersection piece of size >= 2
        for f, used in states.items():
            for part in choices:
                small = minimize_family(f | {part})
                if used < new.get(small, max_skip + 1):
                    new[small] = used
        # Prune dominated states at each step: if g != f, c_g <= c_f, and weaker(g, f), f is dominated!
        items = list(new.items())
        pruned: dict[frozenset[frozenset[int]], int] = {}
        for f, cost in items:
            if not any(g != f and cg <= cost and weaker(g, f) for g, cg in items):
                pruned[f] = cost
        states = pruned
    return states


def reflect_family(family: frozenset[frozenset[int]], width: int = WIDTH) -> frozenset[frozenset[int]]:
    return frozenset(frozenset(width - 1 - r for r in p) for p in family)


def reflect_model(model: tuple[frozenset[frozenset[int]], ...], width: int = WIDTH):
    return tuple(reflect_family(f, width) for f in model)


def hex_digit(r: int) -> str:
    return format(r, "x")


def label_family(family: frozenset[frozenset[int]]) -> str:
    return ",".join(sorted("".join(hex_digit(r) for r in sorted(p)) for p in family))


def label_model(model: tuple[frozenset[frozenset[int]], ...]) -> str:
    return "/".join(label_family(f) for f in model)


def verify_model_coverage(model: tuple[frozenset[frozenset[int]], ...], width: int = WIDTH) -> int:
    """Independently count how many of the 4*width start classes are covered by `model`."""
    covered = 0
    for d, fam in zip(DIRECTIONS, model, strict=True):
        for start in range(width):
            parts = projections_w(d, start, width)
            if any(any(t <= part for t in fam) for part in parts):
                covered += 1
    return covered


if __name__ == "__main__":
    print("=== Width-12 per-direction frontier (max_skip=2) ===")
    dir_f = []
    for name, d in zip(DIR_NAMES, DIRECTIONS, strict=True):
        fr = dir_frontier(d, max_skip=2, width=12)
        cnt = Counter(fr.values())
        print(f"  {name:2s} {d}: total={len(fr)} by_skip={dict(sorted(cnt.items()))}")
        # Also check pure >=4-cell families per direction
        ge4 = {f: c for f, c in fr.items() if all(len(p) >= 4 for p in f)}
        print(f"       pure >=4-cell: {len(ge4)} -> {[(label_family(f), c) for f, c in sorted(ge4.items(), key=lambda x: (x[1], label_family(x[0])))]}")
        dir_f.append(fr)

    # Count full models by total cost <= 2
    by_cost = Counter()
    all_models: dict[tuple, int] = {}
    for combo in product(*(fr.items() for fr in dir_f)):
        cost = sum(c for _, c in combo)
        if cost <= 2:
            m = tuple(f for f, _ in combo)
            all_models[m] = cost
            by_cost[cost] += 1
    print("\nGlobal models with cost <= 2:", dict(sorted(by_cost.items())), "total:", len(all_models))

    # Global cross-cost Pareto frontier (minimal weakest models for cost <= 2)
    # A model m1 is weaker than m2 iff for ALL 4 dirs, weaker(m1[d], m2[d])!
    # Wait: a model at cost <= 2 is Pareto-minimal for refuting ALL cost <= 2 models iff
    # there is NO OTHER model m' with cost(m') <= 2 and m' strictly weaker than m!
    # Notice: since m' is chosen componentwise from dir_f[d], m' is componentwise weaker than m
    # and sum(cost(m'[d])) <= 2.
    # Let's compute exact global Pareto-minimal models for max_budget B in {0, 1, 2}!
    # Precompute per-direction weaker relation:
    dir_weaker_than = []
    for fr in dir_f:
        wm = defaultdict(list)
        for f in fr:
            for g in fr:
                if weaker(g, f):
                    wm[f].append(g)
        dir_weaker_than.append(wm)

    for budget in (0, 1, 2):
        # A model m with cost <= budget is dominated iff there exists g != m with cost(g) <= budget
        # and weaker(g[d], m[d]) for all d.
        minimal = []
        for m, c in all_models.items():
            if c > budget:
                continue
            dominated = False
            # Fast check: can we weaken at least one direction while keeping total cost <= budget?
            # Wait: check all combinations of weaker per-dir families!
            # Even faster: for each direction d, compute min cost among g in dir_weaker_than[d][m[d]]
            # and whether there's a STRICTLY weaker g.
            min_costs = [min(dir_f[d][g] for g in dir_weaker_than[d][m[d]]) for d in range(4)]
            # Wait: if min_costs[d] < cost(m[d]) for some d, then replacing d by that g strictly reduces cost
            # (hence g != m) and stays <= budget!
            # What if min_costs[d] == cost(m[d])? Could there be a strictly weaker g with cost > cost(m[d])
            # such that total cost is STILL <= budget? YES! If sum(cost) < budget!
            for d in range(4):
                other_min = sum(min_costs) - min_costs[d]
                for g in dir_weaker_than[d][m[d]]:
                    if g != m[d] and other_min + dir_f[d][g] <= budget:
                        dominated = True
                        break
                if dominated:
                    break
            if not dominated:
                minimal.append((m, c))
        # Mod symmetry r -> 11 - r
        reps = [m for m, _ in minimal if label_model(m) <= label_model(reflect_model(m))]
        ge4_reps = [m for m in reps if all(all(len(p) >= 4 for p in f) for f in m)]
        print(f"Budget <= {budget}: {len(minimal)} global Pareto-minimal models ({len(reps)} mod half-turn); pure >=4-cell reps: {len(ge4_reps)}")
        for m in ge4_reps[:10]:
            cov = verify_model_coverage(m)
            print(f"   >=4-cell rep (cov={cov}/48, cost={all_models[m]}): {label_model(m)}")
