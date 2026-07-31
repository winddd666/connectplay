"""Independently replay a ConnectPlay G(4) closure certificate."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from search_four import Board


@dataclass(frozen=True)
class State:
    black: int
    white: int
    outside: int


@dataclass(frozen=True)
class Certificate:
    core_width: int
    core_height: int
    halo: int
    depth: int
    opening_x: int
    opening_y: int
    choices: dict[State, int]
    white_states: set[State]


def decode_words(raw: list[str]) -> State:
    b0, b1, b2, w0, w1, w2, outside = map(int, raw)
    return State(b0 | b1 << 64 | b2 << 128, w0 | w1 << 64 | w2 << 128, outside)


def read_certificate(path: Path) -> Certificate:
    lines = path.read_text(encoding="ascii").splitlines()
    if not lines or lines[0] != "connectplay-g4-v2":
        raise ValueError("unsupported certificate format")
    core_width, core_height, halo, depth, opening_x, opening_y = map(int, lines[1].split())
    expected_choices, expected_white = map(int, lines[2].split())
    choices: dict[State, int] = {}
    white_states: set[State] = set()
    for raw_entry in lines[3:]:
        fields = raw_entry.split()
        if fields[0] == "C" and len(fields) == 9:
            state = decode_words(fields[1:8])
            if state in choices:
                raise ValueError("duplicate choice state")
            choices[state] = int(fields[8])
        elif fields[0] == "W" and len(fields) == 8:
            state = decode_words(fields[1:])
            if state in white_states:
                raise ValueError("duplicate white state")
            white_states.add(state)
        else:
            raise ValueError(f"malformed certificate entry: {raw_entry}")
    if len(choices) != expected_choices or len(white_states) != expected_white:
        raise ValueError("certificate entry count mismatch")
    return Certificate(
        core_width,
        core_height,
        halo,
        depth,
        opening_x,
        opening_y,
        choices,
        white_states,
    )


class Replay:
    def __init__(self, certificate: Certificate) -> None:
        self.certificate = certificate
        self.board = Board(
            certificate.core_width + 2 * certificate.halo,
            certificate.core_height + 2 * certificate.halo,
        )
        self.lines = self.board.lines()
        self.all_points = tuple(range(self.board.size))
        self.lines_by_point = tuple(
            tuple(line for line in self.lines if line >> point & 1)
            for point in self.all_points
        )
        self.core = 0
        for y in range(certificate.halo, certificate.halo + certificate.core_height):
            for x in range(certificate.halo, certificate.halo + certificate.core_width):
                self.core |= 1 << self.board.index(x, y)

    @cache
    def has_win(self, stones: int) -> bool:
        return any(stones & line == line for line in self.lines)

    def winning_moves(self, stones: int, occupied: int) -> tuple[int, ...]:
        result = 0
        for line in self.lines:
            missing = line & ~stones
            if missing and missing & (missing - 1) == 0 and not missing & occupied:
                result |= missing
        return tuple(point for point in self.all_points if result >> point & 1)

    def next_outside(self, state: State, point: int) -> int:
        return state.outside + int(not (self.core >> point & 1))

    def black_covered(self, state: State) -> bool:
        occupied = state.black | state.white
        if self.has_win(state.black):
            return True
        if self.has_win(state.white) or state.black.bit_count() >= self.certificate.depth:
            return False
        if self.winning_moves(state.black, occupied):
            return True
        white_threats = self.winning_moves(state.white, occupied)
        if len(white_threats) > 1:
            return False
        if white_threats:
            move = white_threats[0]
            if not self.core >> move & 1:
                return False
        else:
            move = self.certificate.choices.get(state, -1)
        if move < 0 or not self.core >> move & 1 or occupied >> move & 1:
            return False
        next_state = State(state.black | 1 << move, state.white, state.outside)
        return self.has_win(next_state.black) or next_state in self.certificate.white_states

    def white_move_safe(self, state: State, point: int) -> bool:
        occupied = state.black | state.white
        if occupied >> point & 1:
            return True
        outside = self.next_outside(state, point)
        next_white = state.white | 1 << point
        return outside < 4 and not any(
            next_white & line == line for line in self.lines_by_point[point]
        )

    def white_covered(self, state: State) -> bool:
        occupied = state.black | state.white
        if self.has_win(state.black):
            return True
        if (
            self.has_win(state.white)
            or self.winning_moves(state.white, occupied)
            or state.black.bit_count() > self.certificate.depth
            or state.outside + 1 >= 4
        ):
            return False
        black_threats = self.winning_moves(state.black, occupied)
        if len(black_threats) > 1:
            return black_threats[0] != black_threats[1] and all(
                self.white_move_safe(state, point) for point in self.all_points
            )
        if black_threats:
            if not all(self.white_move_safe(state, point) for point in self.all_points):
                return False
            forced = black_threats[0]
            next_state = State(
                state.black,
                state.white | 1 << forced,
                self.next_outside(state, forced),
            )
            return self.black_covered(next_state)
        if not self.black_covered(State(state.black, state.white, state.outside + 1)):
            return False
        for point in self.all_points:
            if occupied >> point & 1:
                continue
            next_state = State(
                state.black,
                state.white | 1 << point,
                self.next_outside(state, point),
            )
            if not self.white_move_safe(state, point) or not self.black_covered(next_state):
                return False
        return True

    def verify(self) -> bool:
        expected_metadata = (6, 5, 3, 5, 2, 2)
        actual_metadata = (
            self.certificate.core_width,
            self.certificate.core_height,
            self.certificate.halo,
            self.certificate.depth,
            self.certificate.opening_x,
            self.certificate.opening_y,
        )
        if actual_metadata != expected_metadata:
            raise ValueError(f"unexpected metadata: {actual_metadata}")
        opening = self.board.index(5, 5)
        initial = State(1 << opening, 0, 0)
        result = initial in self.certificate.white_states and all(
            self.white_covered(state) for state in self.certificate.white_states
        )
        print(
            f"result={result} choices={len(self.certificate.choices)} "
            f"white_states={len(self.certificate.white_states)}"
        )
        return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("certificate", type=Path)
    args = parser.parse_args()
    certificate = read_certificate(args.certificate)
    raise SystemExit(0 if Replay(certificate).verify() else 1)


if __name__ == "__main__":
    main()
