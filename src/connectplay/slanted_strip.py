"""Period-one assignments of rules-v1 seven-windows to x - 2y strips.

A pattern records the r = x - 2y residues of an intersection in one strip.
The direction and the residues determine its geometry up to (2, 1) shifts.
"""

from collections import defaultdict
from functools import cache
from itertools import product

# H, D+, V, D- in order of increasing |delta r|. Orient toward increasing r.
DIRECTIONS = ((1, 0), (-1, -1), (0, -1), (1, -1))
type Pattern = frozenset[int]
type Family = frozenset[Pattern]
type Model = tuple[Family, ...]


def projections(direction: tuple[int, int], start: int) -> tuple[Pattern, ...]:
    """Split one actual seven into its nonempty strip intersections."""
    dx, dy = direction
    strips = defaultdict(set)
    for i in range(7):
        strip, r = divmod(start + i * dx - 2 * i * dy, 8)
        strips[strip].add(r)
    return tuple(frozenset(s) for s in strips.values())


def _weaker(left: Family, right: Family) -> bool:
    # A defender of right automatically blocks every target in left.
    return all(any(a <= b for a in right) for b in left)


@cache
def frontier(direction: tuple[int, int]) -> dict[Family, int]:
    """Least demanding target families, keeping the minimum number skipped (0 or 1)."""
    states: dict[Family, int] = {frozenset(): 0}
    for start in range(8):
        choices = [p for p in projections(direction, start) if len(p) >= 2]
        # Skipping this class consumes the entire budget. Singletons lose at once.
        new = {f: 1 for f, used in states.items() if not used}
        for family, used in states.items():
            for part in choices:
                targets = family | {part}
                small = frozenset(p for p in targets if not any(q < p for q in targets))
                new[small] = min(used, new.get(small, 1))
        states = new
    return {
        f: cost
        for f, cost in states.items()
        if not any(g != f and c <= cost and _weaker(g, f) for g, c in states.items())
    }


def models() -> dict[Model, int]:
    options = [frontier(d) for d in DIRECTIONS]
    result = {}
    for model in product(*options):
        cost = sum(o[f] for o, f in zip(options, model, strict=True))
        if cost <= 1:
            result[model] = cost
    return result


def label(model: Model) -> str:
    return "/".join(
        ",".join(sorted("".join(map(str, sorted(part))) for part in family)) for family in model
    )


def reflect(model: Model) -> Model:
    """The half-turn (x,y) -> (7-x,-y) preserves the infinite strip."""
    return tuple(frozenset(frozenset(7 - r for r in p) for p in family) for family in model)


def targets(model: Model, length: int, *, shift: bool = False, cyclic: bool = False) -> list[int]:
    """Return cell masks. Bit 8*t+r is at y=t (shifted cut uses t=y+floor(r/2))."""
    if not 1 <= length <= 8 or (shift and cyclic):
        raise ValueError("expected 1..8 rows and at most one boundary option")
    edges = []
    for y in range(-3, length + 7):
        for (dx, dy), family in zip(DIRECTIONS, model, strict=True):
            for part in sorted(map(sorted, family)):
                if cyclic and not 0 <= y < length:
                    continue
                mask = 0
                for i, r in enumerate(part):
                    if r != part[0] + i * (dx - 2 * dy):
                        raise ValueError("nonconsecutive strip intersection")
                    t = y + i * dy + (r // 2 if shift else 0)
                    if cyclic:
                        t %= length
                    if not 0 <= t < length:
                        break
                    mask |= 1 << (8 * t + r)
                else:
                    edges.append(mask)
    return edges


COMPACT = (
    frozenset((frozenset(range(4)), frozenset(range(4, 8)))),
    frozenset((frozenset(range(4)), frozenset(range(4, 8)))),
    frozenset((frozenset((0, 2, 4, 6)), frozenset((1, 3, 5, 7)))),
    frozenset((frozenset((0, 3, 6)), frozenset((1, 4, 7)))),
)
