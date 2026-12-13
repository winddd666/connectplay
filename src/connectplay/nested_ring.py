"""Recursive Hub-Split (nested shared ring) mechanism and Z3+CEGIS periodic-tile solver.

Recursive Hub-Split Theorem:
Given an even vertex set V, a hub pair {a, b} in V, and any two White-safe hypergraphs
F_a, F_b on R = V \\ {a, b}, the combined family
    F = {{a, b}} U {{a} U e : e in F_a} U {{b} U e : e in F_b}
is White-safe on V.
"""

from collections import defaultdict
from time import monotonic

import z3

from connectplay.block_search import LocalGame, SearchLimit, replay_local

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def to_mask(indices):
    return sum(1 << i for i in indices)


def hub_split_targets(hub_a, hub_b, sub_a, sub_b):
    """Combine two sub-target families on R = V \\ {hub_a, hub_b} via Recursive Hub-Split."""
    out = [(hub_a, hub_b)]
    out.extend(tuple(sorted((hub_a, *e))) for e in sub_a)
    out.extend(tuple(sorted((hub_b, *e))) for e in sub_b)
    return tuple(out)


def nested_shared_ring_examples():
    """Return canonical verified examples of two-stage nested shared rings."""
    # 1. 10-cell two-stage nested (disjoint secondary hubs {2,3} vs {4,5}), 15 targets
    sub_0 = hub_split_targets(2, 3, ((4, 5), (6, 7), (8, 9)), ((4, 6), (5, 8), (7, 9)))
    sub_1 = hub_split_targets(4, 5, ((2, 6), (3, 8), (7, 9)), ((2, 7), (3, 9), (6, 8)))
    nested_10_disjoint = hub_split_targets(0, 1, sub_0, sub_1)

    # 2. 10-cell two-stage nested (shared secondary hub {2,3}), 15 targets
    sub_1_same = hub_split_targets(2, 3, ((4, 7), (5, 9), (6, 8)), ((4, 8), (5, 6), (7, 9)))
    nested_10_shared = hub_split_targets(0, 1, sub_0, sub_1_same)

    # 3. 10-cell hybrid (1 static pair + 6-cell secondary shared ring per branch), 13 targets
    hyb_0 = ((2, 3), *hub_split_targets(4, 5, ((6, 7), (8, 9)), ((6, 8), (7, 9))))
    hyb_1 = ((6, 7), *hub_split_targets(8, 9, ((2, 4), (3, 5)), ((2, 5), (3, 4))))
    hybrid_10 = hub_split_targets(0, 1, hyb_0, hyb_1)

    # 4. 8-cell two-stage nested (two 6-cell secondary shared rings), 11 targets
    sub8_0 = hub_split_targets(2, 3, ((4, 5), (6, 7)), ((4, 6), (5, 7)))
    sub8_1 = hub_split_targets(4, 5, ((2, 6), (3, 7)), ((2, 7), (3, 6)))
    nested_8 = hub_split_targets(0, 1, sub8_0, sub8_1)

    return {
        "nested_10_disjoint": (10, nested_10_disjoint),
        "nested_10_shared": (10, nested_10_shared),
        "hybrid_10": (10, hybrid_10),
        "nested_8": (8, nested_8),
    }


def verify_and_replay(size, targets):
    """Verify White-safety with LocalGame and independently replay the winning certificate."""
    game = LocalGame(size, [to_mask(t) for t in targets])
    if not game.safe():
        return False, 0
    cert = game.certificate(True)
    states = replay_local(size, list(game.targets), cert, True)
    return True, states


def lattices_of_area(area):
    """Enumerate all 2D integer lattices of determinant `area` in Hermite normal form."""
    res = []
    for d in range(1, area + 1):
        if area % d == 0:
            a = area // d
            for b in range(a):
                res.append((a, b, d))
    return res


def residue(x, y, lat):
    a, b, d = lat
    q, y_rem = divmod(y, d)
    x_rem = (x - q * b) % a
    return (x_rem, y_rem)


def voronoi_domain(lat, shift=(0.0, 0.0), radius=9):
    best_for_r = {}
    sx, sy = shift
    for x in range(-radius, radius + 1):
        for y in range(-radius, radius + 1):
            r = residue(x, y, lat)
            dist = (x - sx) ** 2 + (y - sy) ** 2
            if r not in best_for_r or dist < best_for_r[r][0]:
                best_for_r[r] = (dist, (x, y))
    return tuple(sorted(v[1] for v in best_for_r.values()))


def canonical_pts(pts):
    mx = min(p[0] for p in pts)
    my = min(p[1] for p in pts)
    return tuple(sorted((x - mx, y - my) for x, y in pts))


def cegis_solve_tile(pts, lat, size, target_cov, time_budget=3.0, max_states=250_000):
    """Exact Z3 + minimal-UNSAT-core (CEGIS) check for whether an independent local
    strategy on periodic domain `pts` with lattice `lat` can safely cover >= `target_cov`
    real 7-in-a-row orbits (out of 4 * size).
    """
    res_map = {}
    for i, p in enumerate(pts):
        r = residue(p[0], p[1], lat)
        if r in res_map:
            return "invalid", None
        res_map[r] = (i, p)
    if len(res_map) != size:
        return "invalid", None

    def locate_lat(x, y):
        i, (px, py) = res_map[residue(x, y, lat)]
        return (x - px, y - py), i

    a, _b, d_lat = lat
    reps = [(xr, yr) for xr in range(a) for yr in range(d_lat)]
    mask_orbits = defaultdict(int)
    for d_idx, (dx, dy) in enumerate(DIRECTIONS):
        for r_idx, (sx, sy) in enumerate(reps):
            orbit_bit = 1 << (size * d_idx + r_idx)
            by_block = defaultdict(int)
            for j in range(7):
                sh, lbl = locate_lat(sx + j * dx, sy + j * dy)
                by_block[sh] |= 1 << lbl
            for m in by_block.values():
                if m.bit_count() >= 2:
                    mask_orbits[m] |= orbit_bit

    all_masks = list(mask_orbits.keys())
    eff_orbits = {}
    for m in all_masks:
        orb = 0
        for m2, o2 in mask_orbits.items():
            if (m & m2) == m:
                orb |= o2
        eff_orbits[m] = orb

    cand_masks = [
        m
        for m in all_masks
        if not any(
            m2 != m and (m & m2) == m and (eff_orbits[m] | eff_orbits[m2]) == eff_orbits[m2]
            for m2 in all_masks
        )
    ]

    geom_all = 0
    for m in cand_masks:
        geom_all |= eff_orbits[m]
    if geom_all.bit_count() < target_cov:
        return "unsat_geom", geom_all.bit_count()

    solver = z3.Solver()
    x = {m: z3.Bool(f"m_{m}") for m in cand_masks}
    twos = [m for m in cand_masks if m.bit_count() == 2]
    for i in range(len(twos)):
        for j in range(i + 1, len(twos)):
            if twos[i] & twos[j]:
                solver.add(z3.Not(z3.And(x[twos[i]], x[twos[j]])))
    if twos:
        solver.add(z3.PbLe([(x[m], 1) for m in twos], size // 2))

    orbit_vars = []
    for o_idx in range(4 * size):
        bit = 1 << o_idx
        coverers = [x[m] for m in cand_masks if eff_orbits[m] & bit]
        if coverers:
            ov = z3.Bool(f"o_{o_idx}")
            solver.add(z3.Implies(ov, z3.Or(coverers)))
            orbit_vars.append(ov)
    if len(orbit_vars) < target_cov:
        return "unsat_geom", len(orbit_vars)
    solver.add(z3.PbGe([(ov, 1) for ov in orbit_vars], target_cov))

    deadline = monotonic() + time_budget
    iters = 0
    while monotonic() < deadline:
        iters += 1
        rem_ms = max(10, int((deadline - monotonic()) * 1000))
        solver.set("timeout", rem_ms)
        r = solver.check()
        if r == z3.unsat:
            return "unsat", iters
        if r == z3.unknown:
            return "timeout", iters
        model = solver.model()
        chosen = [m for m in cand_masks if z3.is_true(model[x[m]])]
        try:
            game = LocalGame(size, chosen, max_states=max_states, deadline=deadline)
            if game.safe():
                return "sat", chosen
        except SearchLimit:
            return "timeout", iters

        core = sorted(chosen, key=lambda m: (m.bit_count(), m))
        idx = len(core) - 1
        while idx >= 0 and monotonic() < deadline:
            trial = core[:idx] + core[idx + 1 :]
            try:
                if not LocalGame(size, trial, max_states=max_states // 2, deadline=deadline).safe():
                    core = trial
            except SearchLimit:
                break
            idx -= 1
        solver.add(z3.Not(z3.And([x[m] for m in core])))

    return "timeout", iters
