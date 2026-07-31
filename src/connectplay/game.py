"""Auditable implementation of the rules-v1 infinite k-in-a-row game."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from typing import Any, Final

type Point = tuple[int, int]
type Direction = tuple[int, int]

RULES_VERSION: Final = "rules-v1"
DIRECTIONS: Final[tuple[Direction, ...]] = ((1, 0), (0, 1), (1, 1), (1, -1))


class Player(IntEnum):
    """Stone owner. Integer values make color inversion explicit."""

    BLACK = 1
    WHITE = -1

    @property
    def opponent(self) -> Player:
        return Player(-self.value)


class Outcome(StrEnum):
    ONGOING = "ongoing"
    BLACK_WIN = "black_win"
    WHITE_WIN = "white_win"


class RuleError(ValueError):
    """Base class for invalid rule transitions."""


class OccupiedPointError(RuleError):
    pass


class GameAlreadyOverError(RuleError):
    pass


class InvalidRecordError(RuleError):
    pass


def _validate_point(point: Point) -> None:
    if (
        not isinstance(point, tuple)
        or len(point) != 2
        or isinstance(point[0], bool)
        or isinstance(point[1], bool)
        or not isinstance(point[0], int)
        or not isinstance(point[1], int)
    ):
        raise TypeError(f"point must be a pair of integers, got {point!r}")


@dataclass(frozen=True, slots=True)
class Rules:
    k: int
    version: str = RULES_VERSION

    def __post_init__(self) -> None:
        if isinstance(self.k, bool) or not isinstance(self.k, int) or self.k < 1:
            raise ValueError("k must be a positive integer")
        if self.version != RULES_VERSION:
            raise ValueError(f"unsupported rules version: {self.version!r}")


def _run_length(stones: frozenset[Point], point: Point, direction: Direction) -> int:
    dx, dy = direction
    length = 1

    cursor = (point[0] + dx, point[1] + dy)
    while cursor in stones:
        length += 1
        cursor = (cursor[0] + dx, cursor[1] + dy)

    cursor = (point[0] - dx, point[1] - dy)
    while cursor in stones:
        length += 1
        cursor = (cursor[0] - dx, cursor[1] - dy)

    return length


def is_winning_move(stones: frozenset[Point], point: Point, k: int) -> bool:
    """Check only lines through the newest stone."""

    if point not in stones:
        return False
    return any(_run_length(stones, point, direction) >= k for direction in DIRECTIONS)


def winning_run(stones: frozenset[Point], point: Point, k: int) -> tuple[Point, ...]:
    """Return the maximal winning run through ``point``, or an empty tuple."""

    if point not in stones:
        return ()

    for dx, dy in DIRECTIONS:
        start = point
        previous = (start[0] - dx, start[1] - dy)
        while previous in stones:
            start = previous
            previous = (start[0] - dx, start[1] - dy)

        run: list[Point] = []
        cursor = start
        while cursor in stones:
            run.append(cursor)
            cursor = (cursor[0] + dx, cursor[1] + dy)
        if len(run) >= k:
            return tuple(run)
    return ()


def has_winning_line(stones: frozenset[Point], k: int) -> bool:
    """Scan a finite stone set for any winning line."""

    return any(is_winning_move(stones, point, k) for point in stones)


@dataclass(frozen=True, slots=True)
class Position:
    """Immutable finite prefix of a rules-v1 game.

    The infinite board is represented sparsely. Instances should normally be
    created with ``empty``, ``from_moves``, or ``place``.
    """

    rules: Rules
    moves: tuple[Point, ...]
    black: frozenset[Point]
    white: frozenset[Point]
    winner: Player | None

    @classmethod
    def empty(cls, rules: Rules) -> Position:
        return cls(rules, (), frozenset(), frozenset(), None)

    @classmethod
    def from_moves(cls, rules: Rules, moves: Iterable[Point]) -> Position:
        position = cls.empty(rules)
        for index, point in enumerate(moves):
            try:
                position = position.place(point)
            except RuleError as error:
                raise InvalidRecordError(f"invalid move at index {index}: {error}") from error
        return position

    @property
    def ply(self) -> int:
        return len(self.moves)

    @property
    def to_move(self) -> Player:
        return Player.BLACK if self.ply % 2 == 0 else Player.WHITE

    @property
    def occupied(self) -> frozenset[Point]:
        return self.black | self.white

    @property
    def is_terminal(self) -> bool:
        return self.winner is not None

    @property
    def outcome(self) -> Outcome:
        if self.winner is Player.BLACK:
            return Outcome.BLACK_WIN
        if self.winner is Player.WHITE:
            return Outcome.WHITE_WIN
        return Outcome.ONGOING

    @property
    def winning_run(self) -> tuple[Point, ...]:
        if self.winner is None or not self.moves:
            return ()
        return winning_run(self.stones(self.winner), self.moves[-1], self.rules.k)

    def stones(self, player: Player) -> frozenset[Point]:
        return self.black if player is Player.BLACK else self.white

    def is_legal(self, point: Point) -> bool:
        _validate_point(point)
        return not self.is_terminal and point not in self.black and point not in self.white

    def place(self, point: Point) -> Position:
        _validate_point(point)
        if self.is_terminal:
            raise GameAlreadyOverError("the game ended on an earlier move")
        if point in self.black or point in self.white:
            raise OccupiedPointError(f"point {point!r} is already occupied")

        player = self.to_move
        if player is Player.BLACK:
            black = self.black | {point}
            white = self.white
            own_stones = black
        else:
            black = self.black
            white = self.white | {point}
            own_stones = white

        winner = player if is_winning_move(own_stones, point, self.rules.k) else None
        return Position(self.rules, (*self.moves, point), black, white, winner)

    def to_record(self) -> dict[str, Any]:
        return {
            "rules": {"version": self.rules.version, "k": self.rules.k},
            "moves": [[x, y] for x, y in self.moves],
        }

    @classmethod
    def from_record(cls, record: Mapping[str, Any]) -> Position:
        try:
            rule_data = record["rules"]
            raw_moves = record["moves"]
            if not isinstance(rule_data, Mapping) or not isinstance(raw_moves, list):
                raise TypeError
            rules = Rules(k=rule_data["k"], version=rule_data["version"])
            moves: list[Point] = []
            for raw_point in raw_moves:
                if not isinstance(raw_point, (list, tuple)) or len(raw_point) != 2:
                    raise TypeError
                point = (raw_point[0], raw_point[1])
                _validate_point(point)
                moves.append(point)
        except (KeyError, TypeError, ValueError) as error:
            raise InvalidRecordError("record does not conform to the rules-v1 schema") from error
        return cls.from_moves(rules, moves)
