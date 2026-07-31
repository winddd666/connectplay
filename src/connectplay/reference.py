"""Slow rule oracle intentionally independent from the incremental checker."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from connectplay.game import DIRECTIONS, Player, Point, Rules


@dataclass(frozen=True, slots=True)
class ReferenceResult:
    black: frozenset[Point]
    white: frozenset[Point]
    winner: Player | None


def contains_segment(stones: frozenset[Point], k: int) -> bool:
    """Enumerate every possible segment anchored at an occupied point."""

    for start_x, start_y in stones:
        for dx, dy in DIRECTIONS:
            segment = {(start_x + offset * dx, start_y + offset * dy) for offset in range(k)}
            if segment <= stones:
                return True
    return False


def replay(rules: Rules, moves: Iterable[Point]) -> ReferenceResult:
    black: set[Point] = set()
    white: set[Point] = set()
    winner: Player | None = None

    for index, point in enumerate(moves):
        if winner is not None:
            raise ValueError("move made after terminal position")
        if point in black or point in white:
            raise ValueError("point already occupied")

        player = Player.BLACK if index % 2 == 0 else Player.WHITE
        own = black if player is Player.BLACK else white
        own.add(point)
        if contains_segment(frozenset(own), rules.k):
            winner = player

    return ReferenceResult(frozenset(black), frozenset(white), winner)
