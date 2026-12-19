"""W12_TRUE on a cyclic three-row strip (vertices 12*t + r, t = y mod L)."""

from collections.abc import Iterator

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


def edges(length: int = 3) -> list[tuple[int, ...]]:
    """Return the cyclic target edges in the solver's input order."""
    result = []
    for y in range(length):
        for (dx, dy), family in zip(DIRECTIONS, W12_TRUE, strict=True):
            dr = dx - 2 * dy
            for part in family:
                verts = []
                for i, r in enumerate(part):
                    if r != part[0] + i * dr:
                        raise ValueError("nonconsecutive strip intersection")
                    t = (y + i * dy) % length
                    verts.append(12 * t + r)
                if len(set(verts)) != len(verts):
                    raise ValueError("duplicate vertex")
                result.append(tuple(sorted(verts)))
    if len(set(result)) != len(result):
        raise ValueError("duplicate edge")
    return result


def vertex_maps(length: int = 3) -> Iterator[list[int]]:
    """Translation mod length and half-turn (t, r) -> (-t + shift, 11 - r)."""
    for flip in (0, 1):
        for shift in range(length):
            vmap = []
            for v in range(12 * length):
                t, r = divmod(v, 12)
                nt = (-t + shift) % length if flip else (t + shift) % length
                nr = 11 - r if flip else r
                vmap.append(12 * nt + nr)
            yield vmap


def edge_permutations(length: int = 3) -> list[list[int]]:
    """Return the induced edge permutation for each vertex map."""
    es = edges(length)
    ids = {e: i for i, e in enumerate(es)}
    result = []
    for vmap in vertex_maps(length):
        result.append([ids[tuple(sorted(vmap[v] for v in e))] for e in es])
    return result


def orbits(length: int = 3) -> list[int]:
    vmaps = list(vertex_maps(length))
    covered = set()
    reps = []
    for r in range(12 * length):
        if r in covered:
            continue
        reps.append(r)
        for vmap in vmaps:
            covered.add(vmap[r])
    if covered != set(range(12 * length)):
        raise AssertionError("orbits do not cover vertices")
    return reps
