"""Hales-Jewett G9 pairing, transcribed from Do (2005), p. 154.

Each pair below repeats under translations by (8, 0) and (0, 8).
Endpoints outside 0..7 explicitly join neighboring periods.
"""

from connectplay.game import DIRECTIONS, Point

PAIRS: tuple[tuple[Point, Point], ...] = (
    ((0, 0), (1, 1)),
    ((1, 0), (2, 0)),
    ((5, 0), (4, 1)),
    ((0, 1), (0, 2)),
    ((2, 1), (3, 2)),
    ((3, 1), (2, 2)),
    ((5, 1), (6, 1)),
    ((7, 1), (7, 2)),
    ((1, 2), (0, 3)),
    ((4, 2), (5, 3)),
    ((5, 2), (6, 2)),
    ((1, 3), (1, 4)),
    ((2, 3), (2, 4)),
    ((3, 3), (4, 3)),
    ((6, 3), (7, 4)),
    ((7, 3), (6, 4)),
    ((0, 4), (1, 5)),
    ((3, 4), (4, 4)),
    ((5, 4), (4, 5)),
    ((2, 5), (3, 6)),
    ((3, 5), (2, 6)),
    ((5, 5), (5, 6)),
    ((6, 5), (6, 6)),
    ((7, 5), (8, 5)),
    ((1, 6), (0, 7)),
    ((4, 6), (5, 7)),
    ((7, 6), (8, 6)),
    ((1, 7), (2, 7)),
    ((3, 7), (3, 8)),
    ((4, 7), (4, 8)),
    ((6, 7), (7, 8)),
    ((7, 7), (6, 8)),
)


def _offsets() -> dict[Point, Point]:
    result = {}
    for a, b in PAIRS:
        for p, q in ((a, b), (b, a)):
            key = p[0] % 8, p[1] % 8
            if key in result:
                raise ValueError("overlapping pairing orbits")
            result[key] = q[0] - p[0], q[1] - p[1]
    if len(result) != 64:
        raise ValueError("incomplete pairing")
    return result


OFFSETS = _offsets()


def partner(p: Point) -> Point:
    dx, dy = OFFSETS[p[0] % 8, p[1] % 8]
    return p[0] + dx, p[1] + dy


def pairing_coverage(k: int) -> dict[str, int]:
    if k < 1:
        raise ValueError("k must be positive")
    missed = 0
    for x in range(8):
        for y in range(8):
            for dx, dy in DIRECTIONS:
                line = {(x + i * dx, y + i * dy) for i in range(k)}
                missed += not any(partner(p) in line for p in line)
    return {"k": k, "checked": 256, "uncovered": missed}
