"""Inspect W12_TRUE and W12_4UNIFORM hypergraphs for cyclic and open shifted windows."""
from collections import defaultdict

DIRECTIONS = ((1, 0), (-1, -1), (0, -1), (1, -1))

W12_TRUE = (
    (
        (0, 1, 2, 3),
        (1, 2, 3, 4, 5, 6, 7),
        (2, 3, 4, 5, 6, 7, 8),
        (3, 4, 5, 6, 7, 8, 9),
        (4, 5, 6, 7, 8, 9, 10),
        (8, 9, 10, 11),
    ),
    (
        (0, 1, 2, 3),
        (1, 2, 3, 4, 5, 6, 7),
        (2, 3, 4, 5, 6, 7, 8),
        (3, 4, 5, 6, 7, 8, 9),
        (4, 5, 6, 7, 8, 9, 10),
        (8, 9, 10, 11),
    ),
    ((0, 2, 4, 6), (1, 3, 5, 7), (4, 6, 8, 10), (5, 7, 9, 11)),
    ((0, 3, 6, 9), (1, 4, 7, 10), (2, 5, 8, 11)),
)

W12_4UNIFORM = (
    ((0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11)),
    ((0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11)),
    ((0, 2, 4, 6), (1, 3, 5, 7), (4, 6, 8, 10), (5, 7, 9, 11)),
    ((0, 3, 6, 9), (1, 4, 7, 10), (2, 5, 8, 11)),
)


def build_edges(model, length, *, shift=False, cyclic=False):
    if shift and cyclic:
        raise ValueError("cannot set both shift and cyclic")
    edges = []
    edge_meta = []
    for y in range(-6, length + 10):
        if cyclic and not (0 <= y < length):
            continue
        for dir_idx, ((dx, dy), family) in enumerate(zip(DIRECTIONS, model)):
            dr = dx - 2 * dy
            for part in family:
                verts = []
                ok = True
                for i, r in enumerate(part):
                    assert r == part[0] + i * dr, (dir_idx, part, i, r)
                    t = y + i * dy + (r // 2 if shift else 0)
                    if cyclic:
                        t %= length
                    if not (0 <= t < length):
                        ok = False
                        break
                    verts.append(12 * t + r)
                if ok:
                    assert len(set(verts)) == len(verts), f"dup vertex in {verts}"
                    edges.append(tuple(sorted(verts)))
                    edge_meta.append((dir_idx, y, part))
    # check uniqueness
    assert len(set(edges)) == len(edges), "duplicate edges!"
    return edges, edge_meta


def verify_automorphisms_cyclic(edges, length):
    edge_set = set(edges)
    # 1. Translation y -> (y + 1) % L
    def trans(v):
        t, r = divmod(v, 12)
        return 12 * ((t + 1) % length) + r

    for e in edges:
        assert tuple(sorted(trans(v) for v in e)) in edge_set, "translation failed"

    # 2. Half-turn (x, y) -> (11 - x, -y), so r = x - 2y -> 11 - x - 2(-y) = 11 - r, y -> (-y) % L
    def halfturn(v):
        t, r = divmod(v, 12)
        return 12 * ((-t) % length) + (11 - r)

    for e in edges:
        assert tuple(sorted(halfturn(v) for v in e)) in edge_set, "half-turn failed"

    # Check orbits on vertices
    orbits = set()
    for v in range(12 * length):
        orb = set()
        cur = v
        for _ in range(length):
            orb.add(cur)
            orb.add(halfturn(cur))
            cur = trans(cur)
        orbits.add(min(orb))
    return sorted(orbits)


if __name__ == "__main__":
    for name, model in [("W12_TRUE", W12_TRUE), ("W12_4UNIFORM", W12_4UNIFORM)]:
        print(f"=== {name} ===")
        for L in (3, 4):
            edges, _ = build_edges(model, L, cyclic=True)
            orbs = verify_automorphisms_cyclic(edges, L)
            pot = sum(2.0 ** (-len(e)) for e in edges)
            # Check max vertex weight
            vw = defaultdict(float)
            for e in edges:
                w = 2.0 ** (-len(e))
                for v in e:
                    vw[v] += w
            print(
                f"  cyclic L={L}: V={12*L}, E={len(edges)}, orbits={orbs}, "
                f"ES_pot={pot:.4f}, max_vw={max(vw.values()):.4f}"
            )
        for L in (6, 8, 10, 12, 14, 16, 18, 20, 22, 24):
            edges, _ = build_edges(model, L, shift=True)
            print(f"  open_shift L={L:2d}: V={12*L:3d}, E={len(edges):3d}")
