"""Search for a local G(4) strategy candidate.

This is a certificate generator, not a proof. White moves outside the finite
window are conservatively represented by PASS; four such moves are treated as
an immediate failure because they could themselves form a line. Any candidate
found here still has to be replayed by the Lean checker.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import cache

PASS = -1


@dataclass(frozen=True)
class Board:
    width: int
    height: int
    k: int = 4

    @property
    def size(self) -> int:
        return self.width * self.height

    def index(self, x: int, y: int) -> int:
        return y * self.width + x

    def point(self, index: int) -> tuple[int, int]:
        return index % self.width, index // self.width

    def lines(self) -> tuple[int, ...]:
        result: list[int] = []
        for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
            for y in range(self.height):
                for x in range(self.width):
                    end_x = x + (self.k - 1) * dx
                    end_y = y + (self.k - 1) * dy
                    if 0 <= end_x < self.width and 0 <= end_y < self.height:
                        mask = 0
                        for offset in range(self.k):
                            mask |= 1 << self.index(x + offset * dx, y + offset * dy)
                        result.append(mask)
        return tuple(result)


class Search:
    def __init__(self, core_width: int, core_height: int, max_black_moves: int) -> None:
        self.halo = 3
        self.core_width = core_width
        self.core_height = core_height
        self.board = Board(core_width + 2 * self.halo, core_height + 2 * self.halo)
        self.max_black_moves = max_black_moves
        self.lines = self.board.lines()
        self.all_points = (1 << self.board.size) - 1
        self.core = 0
        for y in range(self.halo, self.halo + core_height):
            for x in range(self.halo, self.halo + core_width):
                self.core |= 1 << self.board.index(x, y)
        self.nodes = 0
        self.opening_index: int | None = None

    def has_win(self, stones: int) -> bool:
        return any(stones & line == line for line in self.lines)

    def winning_moves(self, stones: int, occupied: int) -> tuple[int, ...]:
        result = 0
        for line in self.lines:
            missing = line & ~stones
            if missing and missing & (missing - 1) == 0 and not missing & occupied:
                result |= missing
        return tuple(index for index in range(self.board.size) if result >> index & 1)

    def ordered_moves(self, black: int, white: int, allowed: int) -> tuple[int, ...]:
        occupied = black | white
        center_x = (self.board.width - 1) / 2
        center_y = (self.board.height - 1) / 2

        def score(index: int) -> tuple[int, float]:
            bit = 1 << index
            line_count = sum(bool(line & bit) for line in self.lines)
            x, y = self.board.point(index)
            distance = abs(x - center_x) + abs(y - center_y)
            return -line_count, distance

        return tuple(
            sorted(
                (
                    index
                    for index in range(self.board.size)
                    if allowed >> index & 1 and not occupied >> index & 1
                ),
                key=score,
            )
        )

    def solve(self, opening: tuple[int, int] | None = None) -> bool:
        @cache
        def black_turn(black: int, white: int, outside: int, black_moves: int) -> bool:
            self.nodes += 1
            occupied = black | white
            wins = self.winning_moves(black, occupied)
            if wins:
                return True
            if black_moves >= self.max_black_moves:
                return False

            white_threats = self.winning_moves(white, occupied)
            if len(white_threats) > 1:
                return False
            if white_threats and not (self.core >> white_threats[0] & 1):
                return False
            candidates = white_threats or self.ordered_moves(black, white, self.core)
            for move in candidates:
                if white >> move & 1:
                    continue
                next_black = black | 1 << move
                if self.has_win(next_black) or white_turn(
                    next_black, white, outside, black_moves + 1
                ):
                    if black == 0 and white == 0:
                        self.opening_index = move
                    return True
            return False

        @cache
        def white_turn(black: int, white: int, outside: int, black_moves: int) -> bool:
            self.nodes += 1
            occupied = black | white
            white_wins = self.winning_moves(white, occupied)
            if white_wins:
                return False

            # PASS is an adversarial action too. Check it before local Black
            # threats: White's fourth outside stone may end the real game first.
            if outside + 1 >= self.board.k:
                return False

            black_threats = self.winning_moves(black, occupied)
            if len(black_threats) > 1:
                return True
            if black_threats:
                move = black_threats[0]
                next_outside = outside + int(not (self.core >> move & 1))
                return black_turn(black, white | 1 << move, next_outside, black_moves)

            if not black_turn(black, white, outside + 1, black_moves):
                return False
            for move in self.ordered_moves(black, white, self.all_points):
                next_white = white | 1 << move
                next_outside = outside + int(not (self.core >> move & 1))
                if next_outside >= self.board.k:
                    return False
                if self.has_win(next_white) or not black_turn(
                    black, next_white, next_outside, black_moves
                ):
                    return False
            return True

        if opening is None:
            result = black_turn(0, 0, 0, 0)
            opening_index = self.opening_index
        else:
            x, y = opening
            if not (0 <= x < self.core_width and 0 <= y < self.core_height):
                raise ValueError("opening must lie inside the core")
            opening_index = self.board.index(x + self.halo, y + self.halo)
            result = white_turn(1 << opening_index, 0, 0, 1)
        info_black = black_turn.cache_info()
        info_white = white_turn.cache_info()
        print(
            f"core={self.core_width}x{self.core_height} "
            f"halo={self.board.width}x{self.board.height} "
            f"depth={self.max_black_moves} result={result} nodes={self.nodes} "
            f"black_states={info_black.currsize} white_states={info_white.currsize}"
        )
        if result and opening_index is not None:
            halo_x, halo_y = self.board.point(opening_index)
            print(f"opening={(halo_x - self.halo, halo_y - self.halo)}")
        return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--width", type=int, default=6)
    parser.add_argument("--height", type=int, default=5)
    parser.add_argument("--depth", type=int, required=True)
    parser.add_argument("--opening", default=None, help="fixed core coordinate, for example 2,2")
    args = parser.parse_args()
    search = Search(args.width, args.height, args.depth)
    opening = tuple(map(int, args.opening.split(","))) if args.opening else None
    raise SystemExit(0 if search.solve(opening) else 1)


if __name__ == "__main__":
    main()
