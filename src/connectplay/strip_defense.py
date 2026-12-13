"""Finite four-row target families with direct infinite-board coverage checks.

The 'upper' convention follows the geometric construction in Section III of
https://ieee-cog.org/2021/assets/papers/paper_125.pdf . Some printed subscripts
are inconsistent with the figure. Coordinates below are explicit and coverage
is independently checked on every seven-line representative. Alternative
corner assignments are experiments, not claims about that paper's results.
"""

from collections import Counter
from itertools import product

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def strip_targets(width, corner="upper"):
    if type(width) is not int or not 4 <= width <= 16:
        raise ValueError("strip width must be 4 to 16")
    if corner not in ("upper", "lower", "left", "right"):
        raise ValueError("unknown corner assignment")
    targets = []

    def add(points):
        points = list(points)
        if any(not 0 <= x < width or not 0 <= y < 4 for x, y in points):
            raise ValueError("strip target outside its tile")
        targets.append(sum(1 << (y * width + x) for x, y in points))

    for y in range(4):
        add((x, y) for x in range(4))
        add((x, y) for x in range(width - 4, width))
        for start in range(1, width - 7):
            add((x, y) for x in range(start, start + 7))
    for x in range(width):
        add((x, y) for y in range(4))
    for x in range(width - 3):
        add((x + y, y) for y in range(4))
        add((x + 3 - y, y) for y in range(4))
    # A diagonal four-line split 3+1 is assigned to its three-cell part.
    add(((2, 0), (1, 1), (0, 2)))
    add(((0, 1), (1, 2), (2, 3)))
    add(((width - 3, 0), (width - 2, 1), (width - 1, 2)))
    add(((width - 1, 1), (width - 2, 2), (width - 3, 3)))
    # A 2+2 split has two legal assignments, independently per slope.
    add(((width - 2, 0), (width - 1, 1)) if corner in ("upper", "right")
        else ((0, 2), (1, 3)))
    add(((1, 0), (0, 1)) if corner in ("upper", "left")
        else ((width - 1, 2), (width - 2, 3)))
    ordered = sorted(set(targets), key=lambda mask: (mask.bit_count(), mask))
    return tuple(mask for mask in ordered if not any(
        other != mask and other & mask == other for other in ordered))


def verify_strip_coverage(width, targets):
    """Reconstruct physical cells; wrapping indices never creates a target.

    Translation by (width, 0) or (0, 4) preserves this partition and target
    family, so width*4 starts in each of four directions exhaust all lines.
    """
    if type(width) is not int or width < 4:
        raise ValueError("invalid strip width")
    if any(type(mask) is not int or mask <= 0 or mask >> (4 * width) for mask in targets):
        raise ValueError("invalid strip mask")
    local_sets = [(mask, frozenset((i % width, i // width)
                                 for i in range(4 * width) if mask & (1 << i)))
                  for mask in targets]
    witnesses, missing = [], []
    for x, y, (dx, dy) in product(range(width), range(4), DIRECTIONS):
        line = frozenset((x + j * dx, y + j * dy) for j in range(7))
        tiles = sorted({(u // width, v // 4) for u, v in line})
        found = None
        for tx, ty in tiles:
            for mask, cells in local_sets:
                translated = frozenset((u + tx * width, v + ty * 4) for u, v in cells)
                if translated <= line:
                    found = {"start": [x, y], "direction": [dx, dy],
                             "tile": [tx, ty], "target": mask}
                    break
            if found is not None:
                break
        if found is None:
            missing.append({"start": [x, y], "direction": [dx, dy]})
        else:
            witnesses.append(found)
    return {"width": width, "height": 4, "area": width * 4,
            "total": width * 16, "covered": len(witnesses),
            "complete": not missing, "target_count": len(targets),
            "target_length_counts": dict(sorted(Counter(
                mask.bit_count() for mask in targets).items())),
            "witnesses": witnesses, "missing": missing,
            "finite_local_game_solved": False}
