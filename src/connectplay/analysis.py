"""Deterministic, non-neural analysis baseline for rules-v1 positions."""

from __future__ import annotations

import math
from dataclasses import dataclass

from connectplay.game import DIRECTIONS, Player, Point, Position, is_winning_move


@dataclass(frozen=True, slots=True)
class Candidate:
    point: Point
    score: float
    weight: float
    tags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HeuristicAnalysis:
    source: str
    value_black: float
    candidates: tuple[Candidate, ...]


def candidate_points(position: Position, radius: int = 2) -> tuple[Point, ...]:
    """Return a finite local frontier without changing the legal move set."""

    if position.is_terminal:
        return ()
    if not position.occupied:
        return ((0, 0),)

    candidates: set[Point] = set()
    for stone_x, stone_y in position.occupied:
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                point = (stone_x + dx, stone_y + dy)
                if point not in position.occupied:
                    candidates.add(point)
    return tuple(sorted(candidates))


def _line_potential(
    stones: frozenset[Point], occupied: frozenset[Point], point: Point, k: int
) -> float:
    best = 0.0
    for dx, dy in DIRECTIONS:
        left = 0
        cursor = (point[0] - dx, point[1] - dy)
        while cursor in stones:
            left += 1
            cursor = (cursor[0] - dx, cursor[1] - dy)
        left_open = cursor not in occupied

        right = 0
        cursor = (point[0] + dx, point[1] + dy)
        while cursor in stones:
            right += 1
            cursor = (cursor[0] + dx, cursor[1] + dy)
        right_open = cursor not in occupied

        length = 1 + left + right
        openness = 0.75 + 0.125 * (int(left_open) + int(right_open))
        best = max(best, (min(length, k) / k) ** 3 * openness)
    return best


def _shape_strength(
    stones: frozenset[Point], occupied: frozenset[Point], candidates: tuple[Point, ...], k: int
) -> float:
    return max(
        (_line_potential(stones, occupied, point, k) for point in candidates), default=0.0
    )


def analyze(position: Position, limit: int = 12) -> HeuristicAnalysis:
    if position.winner is Player.BLACK:
        return HeuristicAnalysis("heuristic-v1", 1.0, ())
    if position.winner is Player.WHITE:
        return HeuristicAnalysis("heuristic-v1", -1.0, ())

    points = candidate_points(position)
    player = position.to_move
    own = position.stones(player)
    opponent = position.stones(player.opponent)
    scored: list[tuple[Point, float, tuple[str, ...]]] = []

    for point in points:
        own_after = own | {point}
        opponent_after = opponent | {point}
        wins_now = is_winning_move(own_after, point, position.rules.k)
        blocks_win = is_winning_move(opponent_after, point, position.rules.k)
        offense = _line_potential(own, position.occupied, point, position.rules.k)
        defense = _line_potential(opponent, position.occupied, point, position.rules.k)
        neighbor_density = sum(
            (point[0] + dx, point[1] + dy) in position.occupied
            for dx in range(-1, 2)
            for dy in range(-1, 2)
            if dx or dy
        ) / 8

        score = offense * 2.2 + defense * 1.7 + neighbor_density * 0.08
        tags: list[str] = []
        if wins_now:
            score += 100.0
            tags.append("wins_now")
        if blocks_win:
            score += 50.0
            tags.append("blocks_win")
        if not tags and offense >= 0.2:
            tags.append("develops")
        scored.append((point, score, tuple(tags)))

    scored.sort(key=lambda item: (-item[1], item[0][0], item[0][1]))
    selected = scored[:limit]
    if selected:
        maximum = selected[0][1]
        temperature = max(0.12, min(1.0, maximum * 0.35))
        exponentials = [
            math.exp(min(0.0, (score - maximum) / temperature))
            for _, score, _ in selected
        ]
        total = sum(exponentials)
    else:
        exponentials = []
        total = 1.0

    candidates = tuple(
        Candidate(point, round(score, 6), weight / total, tags)
        for (point, score, tags), weight in zip(selected, exponentials, strict=True)
    )

    black_strength = _shape_strength(position.black, position.occupied, points, position.rules.k)
    white_strength = _shape_strength(position.white, position.occupied, points, position.rules.k)
    value_black = math.tanh((black_strength - white_strength) * 2.4)
    if selected and "wins_now" in selected[0][2]:
        value_black = 0.98 if player is Player.BLACK else -0.98

    return HeuristicAnalysis("heuristic-v1", round(value_black, 6), candidates)
