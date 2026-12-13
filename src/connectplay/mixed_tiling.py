"""Periodic multi-tile (heterogeneous) exact cover + deduplicated net-coverage solver.

Combines high-density independent tiles (8-cell shared ring T8, 6-cell partial ring T6,
and 2-cell glue pairs T2) in a single Z3 model on a periodic torus lattice, enforcing
both gapless tiling and deduplicated real 7-in-a-row orbit coverage.
"""

import z3

from connectplay.nested_ring import residue
from connectplay.shared_ring import POINTS as SR_POINTS
from connectplay.shared_ring import TARGETS as SR_TARGETS

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def all_symmetries(pts, targets):
    """Return all distinct orientations of (pts, targets) under the 8 square symmetries."""
    seen = {}
    for sx in (1, -1):
        for sy in (1, -1):
            for swap in (False, True):
                t_pts = [(sx * y, sy * x) if swap else (sx * x, sy * y) for x, y in pts]
                mx = min(p[0] for p in t_pts)
                my = min(p[1] for p in t_pts)
                t_pts = tuple((x - mx, y - my) for x, y in t_pts)
                t_targets = frozenset(frozenset(t_pts[i] for i in e) for e in targets)
                key = (frozenset(t_pts), t_targets)
                if key not in seen:
                    seen[key] = (t_pts, tuple(tuple(t_pts[i] for i in e) for e in targets))
    return list(seen.values())


def covered_lines_of_placed_tile(placed_targets):
    """Return the set of physical 7-in-a-row lines (sx, sy, d) covered by placed_targets."""
    covered = set()
    for t_pts in placed_targets:
        for d, (dx, dy) in enumerate(DIRECTIONS):
            p0 = t_pts[0]
            ok = True
            ks = []
            for p in t_pts:
                vx, vy = p[0] - p0[0], p[1] - p0[1]
                if dx == 0:
                    if vx != 0:
                        ok = False
                        break
                    ks.append(vy // dy)
                elif dy == 0:
                    if vy != 0:
                        ok = False
                        break
                    ks.append(vx // dx)
                else:
                    if vx * dy != vy * dx:
                        ok = False
                        break
                    ks.append(vx // dx)
            if not ok:
                continue
            lo, hi = min(ks), max(ks)
            if hi - lo <= 6:
                for ks0 in range(hi - 6, lo + 1):
                    covered.add((p0[0] + ks0 * dx, p0[1] + ks0 * dy, d))
                break
    return covered


def build_tile_library(include_span2_glue=False):
    """Build the default oriented tile library: T8 (2), T6 (4), T2 (4 [+4 span-2])."""
    tiles_8 = all_symmetries(SR_POINTS, SR_TARGETS)
    pts6_base = ((0, 0), (1, 1), (1, 0), (2, 0), (0, 1), (0, 2))
    targets6_base = ((0, 1), (0, 2, 3), (0, 4, 5), (1, 3, 5))
    tiles_6 = all_symmetries(pts6_base, targets6_base)
    tiles_2 = [(((0, 0), (dx, dy)), (((0, 0), (dx, dy)),)) for dx, dy in DIRECTIONS]
    lib = (
        [("T8", p, t) for p, t in tiles_8]
        + [("T6", p, t) for p, t in tiles_6]
        + [("T2", p, t) for p, t in tiles_2]
    )
    if include_span2_glue:
        tiles_2s2 = [
            (((0, 0), (2 * dx, 2 * dy)), (((0, 0), (2 * dx, 2 * dy)),))
            for dx, dy in DIRECTIONS
        ]
        lib.extend(("T2s2", p, t) for p, t in tiles_2s2)
    return lib


def solve_mixed_tiling(lat, area, target_cov, library=None, time_budget=5.0):
    """Jointly solve gapless periodic tiling and deduplicated net orbit coverage >= target_cov."""
    if library is None:
        library = build_tile_library()
    a, _b, d_lat = lat
    reps = [(xr, yr) for xr in range(a) for yr in range(d_lat)]
    rep_idx = {r: i for i, r in enumerate(reps)}

    placements = []
    cell_to_pl = [[] for _ in range(area)]
    orbit_to_pl = [[] for _ in range(4 * area)]

    for kind, pts, tgs in library:
        base_lines = covered_lines_of_placed_tile(tgs)
        for sx, sy in reps:
            cells = []
            ok = True
            for px, py in pts:
                ci = rep_idx[residue(sx + px, sy + py, lat)]
                if ci in cells:
                    ok = False
                    break
                cells.append(ci)
            if not ok:
                continue
            orbits = {
                area * d + rep_idx[residue(sx + lx, sy + ly, lat)] for lx, ly, d in base_lines
            }
            pid = len(placements)
            placements.append((kind, (sx, sy), tuple(cells), orbits))
            for ci in cells:
                cell_to_pl[ci].append(pid)
            for oi in orbits:
                orbit_to_pl[oi].append(pid)

    solver = z3.Solver()
    solver.set("timeout", int(time_budget * 1000))
    x = [z3.Bool(f"p_{i}") for i in range(len(placements))]

    for ci in range(area):
        if not cell_to_pl[ci]:
            return "unsat", None
        solver.add(z3.PbEq([(x[pid], 1) for pid in cell_to_pl[ci]], 1))

    y = []
    for oi in range(4 * area):
        if orbit_to_pl[oi]:
            yi = z3.Bool(f"o_{oi}")
            solver.add(z3.Implies(yi, z3.Or([x[pid] for pid in orbit_to_pl[oi]])))
            y.append(yi)
    if len(y) < target_cov:
        return "unsat", None
    solver.add(z3.PbGe([(yi, 1) for yi in y], target_cov))

    r = solver.check()
    if r == z3.sat:
        model = solver.model()
        chosen = [placements[i] for i in range(len(placements)) if z3.is_true(model[x[i]])]
        cov_cnt = sum(1 for yi in y if z3.is_true(model[yi]))
        return "sat", (cov_cnt, chosen)
    if r == z3.unsat:
        return "unsat", None
    return "timeout", None
