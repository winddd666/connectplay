#!/usr/bin/env python3
"""
Track 50: General 2D Lattice Fundamental Domain (Non-Rectangular Tile) Engine.

Every 2D integer lattice L subset Z^2 of covolume N has a unique Hermite Normal Form:
    v1 = (w, 0),  v2 = (s, h),   w * h = N,  0 <= s < w.
Any fundamental domain T of Z^2 / L (exactly one representative per coset) tiles Z^2
with 100% zero overlap and zero gaps.
"""

from collections import defaultdict
import math

DIRS = [(1, 0), (0, 1), (1, 1), (1, -1)]


def hnf_from_basis(v1, v2):
    """Convert any 2D integer basis (v1, v2) to unique HNF (w, h, s) with w*h = |det|, 0 <= s < w."""
    x1, y1 = v1
    x2, y2 = v2
    det = abs(x1 * y2 - y1 * x2)
    if det == 0:
        raise ValueError("Degenerate lattice basis")
    # h = gcd(|y1|, |y2|)
    # Find integers p, q such that p*y1 + q*y2 = h
    def egcd(a, b):
        if b == 0:
            return (abs(a), 1 if a >= 0 else -1, 0)
        g, x, y = egcd(b, a % b)
        return (g, y, x - (a // b) * y)

    h, p, q = egcd(y1, y2)
    w = det // h
    s = (p * x1 + q * x2) % w
    return w, h, s


def canonical_hnf_d4(w, h, s):
    """Canonical representative of lattice L=(w,h,s) under D4 symmetries of Z^2."""
    # D4 preserves the 4 line directions {(1,0),(0,1),(1,1),(1,-1)}!
    v1 = (w, 0)
    v2 = (s, h)
    best = None
    transforms = [
        lambda x, y: (x, y),
        lambda x, y: (-x, y),
        lambda x, y: (x, -y),
        lambda x, y: (-x, -y),
        lambda x, y: (y, x),
        lambda x, y: (-y, x),
        lambda x, y: (y, -x),
        lambda x, y: (-y, -x),
    ]
    for tf in transforms:
        cand = hnf_from_basis(tf(*v1), tf(*v2))
        if best is None or cand < best:
            best = cand
    return best


def enumerate_lattices(n_min, n_max):
    """Enumerate all D4-inequivalent 2D integer lattices with covolume N in [n_min, n_max]."""
    seen = set()
    res = []
    for N in range(n_min, n_max + 1):
        for h in range(1, N + 1):
            if N % h != 0:
                continue
            w = N // h
            for s in range(w):
                can = canonical_hnf_d4(w, h, s)
                if can not in seen:
                    seen.add(can)
                    res.append(can)
    res.sort(key=lambda t: (t[0] * t[1], t))
    return res


def gauss_reduce(v1, v2):
    """Lagrange-Gauss lattice basis reduction in 2D."""
    u = [v1[0], v1[1]]
    v = [v2[0], v2[1]]
    while True:
        nu = u[0] * u[0] + u[1] * u[1]
        nv = v[0] * v[0] + v[1] * v[1]
        if nv < nu:
            u, v = v, u
            nu, nv = nv, nu
        if nu == 0:
            break
        dot = u[0] * v[0] + u[1] * v[1]
        mu = int(round(dot / nu))
        if mu == 0:
            break
        v[0] -= mu * u[0]
        v[1] -= mu * u[1]
    return (u[0], u[1]), (v[0], v[1])


def coset_id_and_lattice(x, y, w, h, s):
    """Return (coset_id, (lx, ly)) where (x, y) = (x0, y0) + (lx, ly), (lx, ly) in L."""
    j, y0 = divmod(y, h)
    i, x0 = divmod(x - j * s, w)
    return y0 * w + x0, (i * w + j * s, j * h)


def make_tile_lookup(w, h, s, tile_points):
    """
    Build O(1) lookup tables for a fundamental domain T = tile_points.
    Returns (coset_to_idx, coset_rep_lx, coset_rep_ly).
    Raises ValueError if T is not a valid complete residue system mod L.
    """
    N = w * h
    if len(tile_points) != N:
        raise ValueError(f"Expected {N} points, got {len(tile_points)}")
    coset_to_idx = [-1] * N
    coset_rep_lx = [0] * N
    coset_rep_ly = [0] * N
    for idx, (px, py) in enumerate(tile_points):
        cid, (lx, ly) = coset_id_and_lattice(px, py, w, h, s)
        if coset_to_idx[cid] != -1:
            raise ValueError(f"Duplicate coset {cid} for point {(px, py)}")
        coset_to_idx[cid] = idx
        coset_rep_lx[cid] = lx
        coset_rep_ly[cid] = ly
    return coset_to_idx, coset_rep_lx, coset_rep_ly


def reduce_antichain(masks):
    uniq = sorted(set(masks), key=lambda m: (m.bit_count(), m))
    res = []
    for m in uniq:
        if any((e & m) == e for e in res):
            continue
        res.append(m)
    return res


def compute_stats(edges, N):
    by_sz = [0] * 8
    es = 0.0
    for e in edges:
        k = e.bit_count()
        if k < 8:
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


def get_orbits_from_lookup(w, h, s, coset_to_idx, coset_rep_lx, coset_rep_ly):
    """
    Compute all 4*N translation orbits of 7-in-a-row lines in Z^2.
    Each orbit is a list of unique local bitmasks (sorted by popcount desc, mask asc).
    """
    orbits = []
    # Standard fundamental domain [0..w-1] x [0..h-1] covers all N starting cosets.
    for y0 in range(h):
        for x0 in range(w):
            for dx, dy in DIRS:
                bmap = {}
                x, y = x0, y0
                for _ in range(7):
                    j, ry = divmod(y, h)
                    i, rx = divmod(x - j * s, w)
                    cid = ry * w + rx
                    tlx = i * w + j * s - coset_rep_lx[cid]
                    tly = j * h - coset_rep_ly[cid]
                    key = (tlx, tly)
                    bit = 1 << coset_to_idx[cid]
                    if key in bmap:
                        bmap[key] |= bit
                    else:
                        bmap[key] = bit
                    x += dx
                    y += dy
                cands = sorted(set(bmap.values()), key=lambda m: (-m.bit_count(), m))
                orbits.append(cands)
    return orbits


def optimize_assignment(orbits, allow_free_cover=True, mode="balanced"):
    """
    Assign each 7-in-a-row orbit to one of its intersecting tile bitmasks (zero communication).
    Returns minimal antichain edge list.
    """
    max_cands = []
    for cands in orbits:
        mx = cands[0].bit_count()
        max_cands.append([m for m in cands if m.bit_count() == mx])

    chosen = [None] * len(orbits)
    forced_masks = set()
    for idx, mc in enumerate(max_cands):
        if len(mc) == 1:
            chosen[idx] = mc[0]
            forced_masks.add(mc[0])

    cur_antichain = reduce_antichain(forced_masks)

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

    if unresolved:
        freq = defaultdict(int)
        for idx in unresolved:
            for m in max_cands[idx]:
                freq[m] += 1

        if mode == "smallest_first":
            unresolved.sort(key=lambda i: (max_cands[i][0].bit_count(), len(max_cands[i])))
        else:
            # Largest frequency first among same size, smallest size first
            unresolved.sort(key=lambda i: (max_cands[i][0].bit_count(), len(max_cands[i]), -max(freq[m] for m in max_cands[i])))

        for idx in unresolved:
            check_pool = orbits[idx] if allow_free_cover else max_cands[idx]
            covered_m = None
            for m in check_pool:
                if any((e & m) == e for e in cur_antichain):
                    covered_m = m
                    break
            if covered_m is not None:
                chosen[idx] = covered_m
                continue

            mc = max_cands[idx]
            best_m = max(mc, key=lambda m: (freq[m], -m))
            chosen[idx] = best_m
            cur_antichain = reduce_antichain(cur_antichain + [best_m])

    return cur_antichain


def build_hypergraph(w, h, s, tile_points, allow_free_cover=True):
    lookup = make_tile_lookup(w, h, s, tile_points)
    orbits = get_orbits_from_lookup(w, h, s, *lookup)
    edges = optimize_assignment(orbits, allow_free_cover=allow_free_cover)
    stats = compute_stats(edges, w * h)
    return edges, stats


def is_connected_8(tile_points):
    """Check if tile_points is 8-connected in Z^2 (or 4-connected if needed)."""
    pts = set(tile_points)
    if not pts:
        return True
    start = next(iter(pts))
    stack = [start]
    seen = {start}
    while stack:
        x, y = stack.pop()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nb = (x + dx, y + dy)
                if nb in pts and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
    return len(seen) == len(pts)


def is_connected_4(tile_points):
    pts = set(tile_points)
    if not pts:
        return True
    start = next(iter(pts))
    stack = [start]
    seen = {start}
    while stack:
        x, y = stack.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = (x + dx, y + dy)
            if nb in pts and nb not in seen:
                seen.add(nb)
                stack.append(nb)
    return len(seen) == len(pts)


def normalize_tile_points(tile_points):
    """Translate tile so min_x=0, min_y=0 and sort deterministically."""
    min_x = min(p[0] for p in tile_points)
    min_y = min(p[1] for p in tile_points)
    pts = sorted((p[0] - min_x, p[1] - min_y) for p in tile_points)
    return pts


def generate_dirichlet_tile(w, h, s, norm="l2", center=(0.0, 0.0)):
    """
    Generate Dirichlet / Voronoi compact fundamental domain of Z^2 / L.
    For each coset, pick the representative minimizing the specified norm to center.
    norm in {'l2', 'l1', 'linf', 'oct'}.
    """
    u1, u2 = gauss_reduce((w, 0), (s, h))
    # Search radius in reduced basis coordinates
    # Every point can be reduced to within [-1, 1] of reduced basis, so [-3, 3] is plenty
    cx, cy = center

    def dist_key(px, py):
        dx = px - cx
        dy = py - cy
        ax = abs(dx)
        ay = abs(dy)
        if norm == "l2":
            d = dx * dx + dy * dy
        elif norm == "l1":
            d = ax + ay
        elif norm == "linf":
            d = max(ax, ay)
        elif norm == "oct":
            # Regular octagon norm: max(|x|, |y|, (|x|+|y|)/sqrt(2))
            d = max(ax, ay, (ax + ay) * 0.7071067811865475)
        else:
            raise ValueError(f"Unknown norm {norm}")
        # Deterministic tie-breaker
        return (round(d, 12), dx * dx + dy * dy, py, px)

    # First map each standard coset (x0, y0) near origin using reduced basis
    det_u = u1[0] * u2[1] - u1[1] * u2[0]
    tile = []
    for y0 in range(h):
        for x0 in range(w):
            # Project (x0 - cx, y0 - cy) onto (u1, u2)
            rx = x0 - cx
            ry = y0 - cy
            a_f = (rx * u2[1] - ry * u2[0]) / det_u
            b_f = (u1[0] * ry - u1[1] * rx) / det_u
            a0 = int(round(a_f))
            b0 = int(round(b_f))
            best_p = None
            best_k = None
            for da in range(-2, 3):
                for db in range(-2, 3):
                    aa = a0 + da
                    bb = b0 + db
                    px = x0 - aa * u1[0] - bb * u2[0]
                    py = y0 - aa * u1[1] - bb * u2[1]
                    k = dist_key(px, py)
                    if best_k is None or k < best_k:
                        best_k = k
                        best_p = (px, py)
            tile.append(best_p)
    return normalize_tile_points(tile)


def generate_parallelogram_tile(u1, u2, shift=(0.0, 0.0)):
    """
    Generate parallelogram fundamental domain for basis (u1, u2):
    T = { p in Z^2 : p = alpha*u1 + beta*u2, alpha in [shift[0], shift[0]+1), beta in [shift[1], shift[1]+1) }.
    """
    w, h, s = hnf_from_basis(u1, u2)
    det = u1[0] * u2[1] - u1[1] * u2[0]
    if det < 0:
        u1, u2 = u2, u1
        det = -det
    sh_a, sh_b = shift
    tile = []
    for y0 in range(h):
        for x0 in range(w):
            # Solve (x0, y0) = a*u1 + b*u2
            num_a = x0 * u2[1] - y0 * u2[0]
            num_b = u1[0] * y0 - u1[1] * x0
            # Shift so alpha in [sh_a, sh_a + 1), beta in [sh_b, sh_b + 1)
            ka = math.floor(num_a / det - sh_a + 1e-12)
            kb = math.floor(num_b / det - sh_b + 1e-12)
            px = x0 - ka * u1[0] - kb * u2[0]
            py = y0 - ka * u1[1] - kb * u2[1]
            tile.append((px, py))
    return (w, h, s), normalize_tile_points(tile)


def verify_tiling_and_coverage(w, h, s, tile_points, edges):
    """
    Independent zero-trust pure-Python verifier:
    1. Verifies tile_points is a complete residue system mod L = <(w,0), (s,h)> (zero overlap, zero gaps).
    2. Checks every 4-direction 7-in-a-row line in a large bounding box (covering all translations + margin)
       and confirms 100% of them contain at least one translated edge (e + l) with e in edges, l in L.
    Returns (ok, msg).
    """
    N = w * h
    if len(tile_points) != N:
        return False, f"len(tile_points)={len(tile_points)} != N={N}"
    if len(set(tile_points)) != N:
        return False, "Duplicate points in tile_points"

    # 1. Verify complete residue system mod L
    coset_seen = {}
    for idx, (px, py) in enumerate(tile_points):
        cid, lvec = coset_id_and_lattice(px, py, w, h, s)
        if cid in coset_seen:
            return False, f"Overlap! Points {tile_points[coset_seen[cid]]} and {(px, py)} share coset {cid}"
        coset_seen[cid] = idx
    if len(coset_seen) != N:
        return False, f"Gaps! Covered {len(coset_seen)}/{N} cosets"

    # Build direct coordinate-to-(lvec, idx) map on a large grid by explicitly placing tiles!
    # This avoids reusing coset math for the coverage check (true independent verification).
    min_x = min(p[0] for p in tile_points)
    max_x = max(p[0] for p in tile_points)
    min_y = min(p[1] for p in tile_points)
    max_y = max(p[1] for p in tile_points)
    diam = max(max_x - min_x, max_y - min_y) + 10

    # Test box: [0, w + 7] x [0, h + 7] covers every starting coset and every 7-line!
    bx0, bx1 = -2, w + 9
    by0, by1 = -2, h + 9

    # Stamp all tiles T + i*(w,0) + j*(s,h) that could intersect [bx0-7, bx1+7] x [by0-7, by1+7]
    j_min = (by0 - 7 - max_y) // h - 2
    j_max = (by1 + 7 - min_y) // h + 2

    grid_owner = {}
    for j in range(j_min, j_max + 1):
        base_y = j * h
        base_x_j = j * s
        i_min = (bx0 - 7 - max_x - base_x_j) // w - 2
        i_max = (bx1 + 7 - min_x - base_x_j) // w + 2
        for i in range(i_min, i_max + 1):
            lx = i * w + base_x_j
            ly = base_y
            for idx, (px, py) in enumerate(tile_points):
                gx, gy = px + lx, py + ly
                if bx0 - 7 <= gx <= bx1 + 7 and by0 - 7 <= gy <= by1 + 7:
                    if (gx, gy) in grid_owner:
                        return False, f"Explicit tiling overlap at {(gx, gy)}"
                    grid_owner[(gx, gy)] = ((i, j), idx)

    # Confirm zero gaps in [bx0, bx1+7] x [by0, by1+7]
    for gy in range(by0 - 7, by1 + 8):
        for gx in range(bx0 - 7, bx1 + 8):
            if (gx, gy) not in grid_owner:
                return False, f"Explicit tiling gap at {(gx, gy)}"

    # Check every 7-in-a-row starting in [bx0, bx1] x [by0, by1]
    checked = 0
    for y0 in range(by0, by1 + 1):
        for x0 in range(bx0, bx1 + 1):
            for dx, dy in DIRS:
                checked += 1
                by_tile = defaultdict(int)
                for t in range(7):
                    tkey, idx = grid_owner[(x0 + t * dx, y0 + t * dy)]
                    by_tile[tkey] |= (1 << idx)
                covered = False
                for mask in by_tile.values():
                    for e in edges:
                        if (e & mask) == e:
                            covered = True
                            break
                    if covered:
                        break
                if not covered:
                    return False, f"Uncovered 7-line at {(x0, y0)} dir={(dx, dy)}"

    return True, f"ALL PASS: valid tiling N={N}, {checked} 7-lines checked, 0 leaks"


if __name__ == "__main__":
    # Quick self-test against Track 44 10x4 s=5 benchmark
    pts_10x4 = [(x, y) for y in range(4) for x in range(10)]
    edges, stats = build_hypergraph(10, 4, 5, pts_10x4)
    ok, msg = verify_tiling_and_coverage(10, 4, 5, pts_10x4, edges)
    print("Self-test 10x4 s=5:", stats, "|", ok, msg)
    assert ok and abs(stats["es_per_cell"] - 3.0625 / 40) < 1e-9

    # Quick self-test for Dirichlet tile of a skewed lattice
    pts_v = generate_dirichlet_tile(10, 4, 5, norm="l2")
    edges_v, stats_v = build_hypergraph(10, 4, 5, pts_v)
    ok_v, msg_v = verify_tiling_and_coverage(10, 4, 5, pts_v, edges_v)
    print("Self-test Voronoi 10x4 s=5:", stats_v, "|", ok_v, msg_v)
    assert ok_v
