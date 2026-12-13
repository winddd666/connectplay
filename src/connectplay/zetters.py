"""Finite, auditable experiments for the Zetters infinite-board defense.

Geometry transcribed from Norman Do, Mathellaneous (July 2005), pp. 154-155.
Local games use Maker-Breaker rules: White never wins by completing a local
edge. This stronger safety condition is what permits independent composition.
"""

from __future__ import annotations

from functools import cache
from itertools import product

from connectplay.game import DIRECTIONS, Point

CELLS: tuple[Point, ...] = tuple((u + r, r) for r in range(3) for u in range(4))
INDEX = {point: i for i, point in enumerate(CELLS)}
FULL = (1 << len(CELLS)) - 1


def mask(points: tuple[Point, ...]) -> int:
    return sum(1 << INDEX[p] for p in points)


TARGETS = tuple(
    [mask(tuple((u + r, r) for u in range(4))) for r in range(3)]
    + [mask(tuple((u + r, r) for r in range(3))) for u in range(4)]
    + [mask(((1, 0), (1, 1))), mask(((4, 1), (4, 2)))]
)


def bits(value: int):
    while value:
        bit = value & -value
        yield bit
        value ^= bit


class LocalSolver:
    """Exact AND/OR solver, with no depth limit, pruning heuristic or sampling."""

    def __init__(self, targets: tuple[int, ...] = TARGETS):
        if any(t <= 0 or t & ~FULL for t in targets):
            raise ValueError("targets must be nonempty subsets of the twelve cells")
        self.targets = tuple(sorted(set(targets)))
        # Per-instance cache avoids retaining solvers used by template sweeps.
        self.safe = cache(self._safe)

    def _safe(self, black: int, white: int) -> bool:
        if any(black & t == t for t in self.targets):
            return False
        if all(white & t for t in self.targets):
            return True
        empty = FULL ^ (black | white)
        if black.bit_count() == white.bit_count():
            return all(self.safe(black | b, white) for b in bits(empty))
        return any(self.safe(black, white | b) for b in bits(empty))

    def reply(self, black: int, white: int) -> int:
        if black.bit_count() != white.bit_count() + 1 or not self.safe(black, white):
            raise ValueError("reply requires a safe White-to-move state")
        return next(b for b in bits(FULL ^ (black | white)) if self.safe(black, white | b))

    def certificate(self) -> dict[tuple[int, int], int]:
        if not self.safe(0, 0):
            raise ValueError("no Breaker defense for these targets")
        choices: dict[tuple[int, int], int] = {}
        seen: set[tuple[int, int]] = set()

        def visit(black: int, white: int) -> None:
            if (black, white) in seen or all(white & t for t in self.targets):
                return
            seen.add((black, white))
            for b in bits(FULL ^ (black | white)):
                w = self.reply(black | b, white)
                choices[black | b, white] = w.bit_length() - 1
                visit(black | b, white | w)

        visit(0, 0)
        return choices

    def attack_certificate(self) -> dict[tuple[int, int], int]:
        """Select Black moves and expand every White reply in a lost local game."""
        if self.safe(0, 0):
            raise ValueError("Breaker can defend these targets")
        choices: dict[tuple[int, int], int] = {}

        def visit(black: int, white: int) -> None:
            if (black, white) in choices:
                return
            b = next(b for b in bits(FULL ^ (black | white)) if not self.safe(black | b, white))
            choices[black, white] = b.bit_length() - 1
            after = black | b
            if any(after & t == t for t in self.targets):
                return
            for w in bits(FULL ^ (after | white)):
                visit(after, white | w)

        visit(0, 0)
        return choices


def check_certificate(choices: dict[tuple[int, int], int]) -> dict[str, int]:
    """Replay all Black choices using sets, independently of the minimax oracle."""
    edges = [{i for i in range(12) if t >> i & 1} for t in TARGETS]
    seen: set[tuple[frozenset[int], frozenset[int]]] = set()
    checked = 0

    def visit(black: frozenset[int], white: frozenset[int]) -> None:
        nonlocal checked
        if any(e <= black for e in edges):
            raise ValueError("Black completed a protected target")
        if all(e & white for e in edges) or (black, white) in seen:
            return
        seen.add((black, white))
        for b in sorted(set(range(12)) - black - white):
            after = black | {b}
            if any(e <= after for e in edges):
                raise ValueError("Black wins before White can respond")
            key = (sum(1 << i for i in after), sum(1 << i for i in white))
            w = choices.get(key)
            if w not in set(range(12)) - after - white:
                raise ValueError(f"missing or illegal reply at {key}")
            checked += 1
            visit(after, white | {w})

    visit(frozenset(), frozenset())
    return {"black_turn_states": len(seen), "checked_black_moves": checked}


def check_attack_certificate(targets: tuple[int, ...], choices: dict) -> dict[str, int]:
    """Independent set-based replay of a finite Maker winning strategy."""
    edges = [{i for i in range(12) if t >> i & 1} for t in targets]
    seen = set()
    replies = 0

    def visit(black: frozenset[int], white: frozenset[int]) -> None:
        nonlocal replies
        if (black, white) in seen:
            return
        seen.add((black, white))
        key = sum(1 << i for i in black), sum(1 << i for i in white)
        b = choices.get(key)
        if b not in set(range(12)) - black - white:
            raise ValueError("missing or illegal attacker move")
        after = black | {b}
        if any(e <= after for e in edges):
            return
        empty = set(range(12)) - after - white
        if not empty:
            raise ValueError("attacker failed to complete a target")
        for w in sorted(empty):
            replies += 1
            visit(after, white | {w})

    visit(frozenset(), frozenset())
    return {"black_turn_states": len(seen), "checked_white_moves": replies}


def locate(point: Point, slopes: tuple[int, int] = (1, -1), phase: int = 0):
    """Return unique tile (column, band) and canonical cell index on all Z^2.

    Each three-row band consists of width-four rows shifted by +/-r.
    Odd bands may additionally shift by phase; both orientations are reflected
    into the one canonical twelve-cell board. Periods are (4, 0), (0, 6).
    """
    x, y = point
    band, r = divmod(y, 3)
    parity = band % 2
    slope = slopes[parity]
    shift = phase if parity else 0
    column, u = divmod(x - slope * r - shift, 4)
    canonical_u = u if slope == 1 else 3 - u
    return (column, band), r * 4 + canonical_u


def unlocate(tile: tuple[int, int], index: int) -> Point:
    column, band = tile
    r, u = divmod(index, 4)
    if band % 2:
        return 4 * column - r + 3 - u, 3 * band + r
    return 4 * column + r + u, 3 * band + r


def line_parts(start: Point, direction: Point, k: int, **tiling):
    parts: dict[tuple[int, int], int] = {}
    for i in range(k):
        p = start[0] + i * direction[0], start[1] + i * direction[1]
        tile, index = locate(p, **tiling)
        parts[tile] = parts.get(tile, 0) | (1 << index)
    return parts


def coverage(k: int, **tiling) -> dict:
    if k < 1:
        raise ValueError("k must be positive")
    failures = []
    for x, y, direction in product(range(4), range(6), DIRECTIONS):
        parts = line_parts((x, y), direction, k, **tiling)
        if not any(p & t == t for p in parts.values() for t in TARGETS):
            failures.append(
                {
                    "start": (x, y),
                    "direction": direction,
                    "parts": [{"tile": tile, "mask": p} for tile, p in parts.items()],
                }
            )
    return {"k": k, "checked": 96, "uncovered": len(failures), "failures": failures}


class ZettersDefense:
    """Executable infinite-board response; the caller handles normal termination."""

    def __init__(self, solver: LocalSolver | None = None):
        self.solver = solver or LocalSolver()
        self.boards: dict[tuple[int, int], tuple[int, int]] = {}

    def respond(self, point: Point) -> Point:
        tile, i = locate(point)
        black, white = self.boards.get(tile, (0, 0))
        if (black | white) >> i & 1:
            raise ValueError("occupied point")
        black |= 1 << i
        reply = self.solver.reply(black, white)
        self.boards[tile] = black, white | reply
        return unlocate(tile, reply.bit_length() - 1)
