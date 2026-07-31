from __future__ import annotations

import json
import random
import unittest

from connectplay.game import (
    DIRECTIONS,
    GameAlreadyOverError,
    InvalidRecordError,
    OccupiedPointError,
    Player,
    Position,
    Rules,
    has_winning_line,
    is_winning_move,
)
from connectplay.reference import replay


def play_interleaved_black_line(k: int, direction: tuple[int, int]) -> Position:
    position = Position.empty(Rules(k))
    dx, dy = direction
    for index in range(k):
        position = position.place((index * dx, index * dy))
        if index < k - 1:
            position = position.place((100 + index, 200 + index))
    return position


class RuleTests(unittest.TestCase):
    def test_k_must_be_positive(self) -> None:
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Rules(value)  # type: ignore[arg-type]

    def test_k_one_ends_on_first_move(self) -> None:
        position = Position.empty(Rules(1)).place((123, -456))
        self.assertEqual(position.winner, Player.BLACK)
        self.assertTrue(position.is_terminal)

    def test_all_four_directions_win(self) -> None:
        for direction in DIRECTIONS:
            with self.subTest(direction=direction):
                position = play_interleaved_black_line(5, direction)
                self.assertEqual(position.winner, Player.BLACK)

    def test_overline_counts_as_win(self) -> None:
        stones = frozenset((x, 0) for x in range(-3, 4))
        self.assertTrue(has_winning_line(stones, 5))
        self.assertTrue(is_winning_move(stones, (0, 0), 5))

    def test_gapped_line_does_not_win(self) -> None:
        stones = frozenset({(0, 0), (1, 0), (3, 0), (4, 0), (5, 0)})
        self.assertFalse(has_winning_line(stones, 5))

    def test_occupied_point_is_illegal(self) -> None:
        position = Position.empty(Rules(4)).place((0, 0))
        with self.assertRaises(OccupiedPointError):
            position.place((0, 0))

    def test_moves_after_win_are_illegal(self) -> None:
        position = play_interleaved_black_line(3, (1, 0))
        with self.assertRaises(GameAlreadyOverError):
            position.place((50, 50))

    def test_turn_and_stone_counts_follow_parity(self) -> None:
        position = Position.empty(Rules(5))
        for ply in range(10):
            self.assertEqual(position.to_move, Player.BLACK if ply % 2 == 0 else Player.WHITE)
            position = position.place((ply, ply * 3))
            self.assertEqual(len(position.black), (position.ply + 1) // 2)
            self.assertEqual(len(position.white), position.ply // 2)

    def test_record_round_trip(self) -> None:
        position = Position.from_moves(Rules(5), [(0, 0), (3, -1), (1, 0)])
        encoded = json.loads(json.dumps(position.to_record()))
        self.assertEqual(Position.from_record(encoded), position)

    def test_record_rejects_unknown_rule_version(self) -> None:
        record = {"rules": {"version": "rules-v2", "k": 5}, "moves": []}
        with self.assertRaises(InvalidRecordError):
            Position.from_record(record)


class CrossCheckTests(unittest.TestCase):
    def test_random_histories_match_independent_reference(self) -> None:
        random_source = random.Random(20260731)
        grid = [(x, y) for x in range(-3, 4) for y in range(-3, 4)]

        for k in range(1, 7):
            for _ in range(150):
                random_source.shuffle(grid)
                position = Position.empty(Rules(k))
                for point in grid[:30]:
                    if position.is_terminal:
                        break
                    position = position.place(point)
                    expected = replay(position.rules, position.moves)
                    self.assertEqual(position.black, expected.black)
                    self.assertEqual(position.white, expected.white)
                    self.assertEqual(position.winner, expected.winner)

    def test_exhaustive_small_window_matches_reference(self) -> None:
        rules = Rules(3)
        window = tuple((x, y) for x in range(3) for y in range(3))
        initial = Position.empty(rules)
        stack = [initial]
        seen: set[tuple[frozenset[tuple[int, int]], frozenset[tuple[int, int]]]] = set()

        while stack:
            position = stack.pop()
            key = (position.black, position.white)
            if key in seen:
                continue
            seen.add(key)

            expected = replay(rules, position.moves)
            self.assertEqual(position.winner, expected.winner)
            if position.is_terminal:
                continue
            for point in window:
                if point not in position.occupied:
                    stack.append(position.place(point))

        self.assertEqual(len(seen), 5478)

    def test_lattice_symmetries_preserve_winner(self) -> None:
        transforms = (
            lambda x, y: (x, y),
            lambda x, y: (-y, x),
            lambda x, y: (-x, -y),
            lambda x, y: (y, -x),
            lambda x, y: (-x, y),
            lambda x, y: (x, -y),
            lambda x, y: (y, x),
            lambda x, y: (-y, -x),
        )
        moves = [(0, 0), (20, 20), (1, 1), (20, 21), (2, 2), (20, 22), (3, 3)]
        original = Position.from_moves(Rules(4), moves)

        for transform in transforms:
            with self.subTest(transform=transform):
                transformed = Position.from_moves(
                    original.rules,
                    [transform(x + 17, y - 31) for x, y in moves],
                )
                self.assertEqual(transformed.winner, original.winner)


if __name__ == "__main__":
    unittest.main()

