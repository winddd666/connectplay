"""Regression checks for literature transcription and finite defense evidence."""

from itertools import product

import pytest

from connectplay.game import DIRECTIONS, Player, Position, Rules
from connectplay.pairing import pairing_coverage, partner
from connectplay.zetters import (
    CELLS,
    TARGETS,
    LocalSolver,
    ZettersDefense,
    check_attack_certificate,
    check_certificate,
    coverage,
    line_parts,
    locate,
    unlocate,
)


@pytest.fixture(scope="module")
def solver():
    return LocalSolver()


def test_source_geometry():
    expected_cells = tuple((x, y) for y in range(3) for x in range(y, y + 4))
    assert expected_cells == CELLS
    edges = [{i for i in range(12) if t >> i & 1} for t in TARGETS]
    assert edges == [
        {0, 1, 2, 3},
        {4, 5, 6, 7},
        {8, 9, 10, 11},
        {0, 4, 8},
        {1, 5, 9},
        {2, 6, 10},
        {3, 7, 11},
        {1, 4},
        {7, 10},
    ]


def test_partition_and_translation_on_negative_coordinates():
    for x, y in product(range(-15, 16), repeat=2):
        tile, i = locate((x, y))
        assert unlocate(tile, i) == (x, y)
        assert locate((x + 4, y)) == ((tile[0] + 1, tile[1]), i)
        assert locate((x, y + 6)) == ((tile[0], tile[1] + 2), i)
    for tile in product(range(-3, 4), repeat=2):
        assert {locate(unlocate(tile, i)) for i in range(12)} == {(tile, i) for i in range(12)}


def test_local_defense_and_certificate_rejection(solver):
    certificate = solver.certificate()
    assert check_certificate(certificate) == {
        "black_turn_states": 909,
        "checked_black_moves": 4224,
    }
    del certificate[1, 0]
    with pytest.raises(ValueError, match="missing or illegal"):
        check_certificate(certificate)


def test_periodic_coverage_includes_cross_boundary_lines():
    assert [coverage(k)["uncovered"] for k in (6, 7, 8, 9)] == [26, 8, 0, 0]
    for x, y, direction in product(range(-8, 9), range(-8, 9), DIRECTIONS):
        parts = line_parts((x, y), direction, 8)
        assert any(p & t == t for p in parts.values() for t in TARGETS)


def test_g9_pairing():
    for x, y in product(range(-16, 17), repeat=2):
        p = x, y
        q = partner(p)
        assert q != p and partner(q) == p
        assert partner((x + 8, y - 8)) == (q[0] + 8, q[1] - 8)
    assert [pairing_coverage(k)["uncovered"] for k in (7, 8, 9)] == [64, 32, 0]


def test_all_gap_extensions_have_checked_attacks():
    extras = {p["mask"] for f in coverage(7)["failures"] for p in f["parts"]}
    assert len(extras) == 16
    for extra in sorted(extras):
        candidate = LocalSolver((*TARGETS, extra))
        attack = candidate.attack_certificate()
        assert check_attack_certificate((*TARGETS, extra), attack)["black_turn_states"] > 0
        del attack[0, 0]
        with pytest.raises(ValueError, match="missing or illegal"):
            check_attack_certificate((*TARGETS, extra), attack)
        candidate.safe.cache_clear()


def test_policy_fails_g7_in_13_plies_but_blocks_g8(solver):
    for k in (7, 8):
        defense = ZettersDefense(solver)
        position = Position.empty(Rules(k))
        for i in range(7):
            black_move = (i, i + 1)
            position = position.place(black_move)
            if position.is_terminal:
                break
            position = position.place(defense.respond(black_move))
        if k == 7:
            assert position.ply == 13 and position.winner is Player.BLACK
        else:
            assert position.winner is None
            assert (7, 8) in position.white


def test_tiling_family_has_no_g7_cover():
    counts = [
        coverage(7, slopes=slopes, phase=phase)["uncovered"]
        for slopes in product((1, -1), repeat=2)
        for phase in range(4)
    ]
    assert len(counts) == 16 and min(counts) == 8
