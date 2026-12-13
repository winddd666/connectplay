"""Analyze Z^2 block partition geometry for width-12 slanted strip S_0."""
from collections import defaultdict

DIRECTIONS = [
    ("H", (1, 0)),
    ("D+", (-1, -1)),
    ("V", (0, -1)),
    ("D-", (1, -1)),
]

def cell_to_block(x, y, L):
    """Map (x, y) in Z^2 to ((m, k), (t, r)) where:
    x - 2y = 12*m + r, r in 0..11
    x' = x - 12*m, floor(x'/2) = k*L + t, t in 0..L-1
    """
    m, r = divmod(x - 2 * y, 12)
    xp = x - 12 * m
    k, t = divmod(xp // 2, L)
    return (m, k), (t, r)

def block_to_cell(m, k, t, r, L):
    xp = 2 * (k * L + t) + (r & 1)
    y = (k * L + t) - (r // 2)
    x = xp + 12 * m
    assert cell_to_block(x, y, L) == ((m, k), (t, r))
    return (x, y)

def get_all_orbits(L):
    """Enumerate all 48*L physical 7-in-a-row translation orbits mod Lambda = Z(12,0) + Z(2L, L).
    Each orbit is uniquely indexed by (dir_idx, start_cell_in_B00).
    """
    orbits = []
    for d_idx, (dname, (dx, dy)) in enumerate(DIRECTIONS):
        for t in range(L):
            for r in range(12):
                x0, y0 = block_to_cell(0, 0, t, r, L)
                cells = [(x0 + i * dx, y0 + i * dy) for i in range(7)]
                by_block = defaultdict(list)
                for cx, cy in cells:
                    bk, tr = cell_to_block(cx, cy, L)
                    by_block[bk].append(tr)
                pieces = []
                for bk, trs in sorted(by_block.items()):
                    # local bitmask in B00
                    mask = sum(1 << (12 * lt + lr) for lt, lr in trs)
                    pieces.append((bk, mask, tuple(sorted(trs))))
                orbits.append({
                    "id": len(orbits),
                    "dir": dname,
                    "start_tr": (t, r),
                    "start_xy": (x0, y0),
                    "cells_xy": cells,
                    "pieces": pieces,
                })
    return orbits

for L in [2, 3, 4]:
    orbits = get_all_orbits(L)
    print(f"\n=== L={L} (N={12*L} cells, {len(orbits)} orbits) ===")
    # Check piece size distributions
    max_sizes = defaultdict(int)
    top2_sizes = defaultdict(int)
    for o in orbits:
        sizes = sorted([len(p[2]) for p in o["pieces"]], reverse=True)
        max_sizes[sizes[0]] += 1
        top2 = (sizes[0], sizes[1] if len(sizes) > 1 else 0)
        top2_sizes[top2] += 1
    print("  max single-block piece size:", dict(sorted(max_sizes.items())))
    print("  top-2 piece sizes:", dict(sorted(top2_sizes.items())))

# Also inspect W12_TRUE targets and their t-spans!
W12_TRUE = {
    "H":  [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
    "D+": [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
    "V":  [(0,2,4,6), (1,3,5,7), (4,6,8,10), (5,7,9,11)],
    "D-": [(0,3,6,9), (1,4,7,10), (2,5,8,11)],
}
print("\n=== W12_TRUE target t-offsets (for y=0) ===")
for dname, (dx, dy) in DIRECTIONS:
    dr = dx - 2 * dy
    for pat in W12_TRUE[dname]:
        ts = [0 + i * dy + (r // 2) for i, r in enumerate(pat)]
        t0 = min(ts)
        rel_ts = [t - t0 for t in ts]
        # count how many cells at each relative t
        hist = defaultdict(int)
        for rt in rel_ts:
            hist[rt] += 1
        span = max(rel_ts) - min(rel_ts) + 1
        print(f"  {dname:2s} {pat}: rel_t={rel_ts}, span={span}, split_counts={[hist[k] for k in range(span)]}")
