from copy import deepcopy
from dataclasses import asdict
from itertools import product

import pytest

from connectplay.block_search import LocalGame, replay_search_certificate, synthesize
from connectplay.game import DIRECTIONS
from connectplay.lattice_cover import (
    COVER_RESULT_SCHEMA,
    LatticeTiling,
    digest,
    make_lattice_cover_problem,
    verify_lattice_cover_problem,
    verify_lattice_search_result,
)

CELLS = (
    (0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2),
    (1, 3), (2, 1), (2, 2), (2, 3), (2, 4), (3, 2),
)


def test_lattice_owner_and_quotient_counts():
    tiling = LatticeTiling(CELLS, (6, 3, 2), (2, 3))
    for m in range(-3, 4):
        for n in range(-3, 4):
            for index, (x, y) in enumerate(CELLS):
                point = x + 6 * m + 3 * n, y + 2 * n
                tile, kind, cell = tiling.locate(point)
                assert tile == (m, n)
                assert kind == (m % 2) * 3 + n % 3
                assert cell == index
    assert len(tiling.intersection_classes(7)) == 48 * 6


def independent_intersections(tiling, k):
    a, b, c = tiling.lattice
    p, q = tiling.kind_period

    def owner(point):
        answers = []
        for index, cell in enumerate(tiling.cells):
            dy = point[1] - cell[1]
            if dy % c:
                continue
            n = dy // c
            dx = point[0] - cell[0] - b * n
            if dx % a:
                continue
            m = dx // a
            answers.append(((m, n), (m % p) * q + n % q, index))
        assert len(answers) == 1
        return answers[0]

    lines = []
    for m, n, cell, direction in product(range(p), range(q), tiling.cells, DIRECTIONS):
        start = cell[0] + a * m + b * n, cell[1] + c * n
        parts = {}
        for offset in range(k):
            point = (start[0] + offset * direction[0],
                     start[1] + offset * direction[1])
            tile, kind, index = owner(point)
            parts[tile, kind] = parts.get((tile, kind), 0) | 1 << index
        lines.append(tuple(sorted({(kind, mask) for (_, kind), mask in parts.items()
                                   if mask.bit_count() >= 2})))
    return lines


@pytest.mark.parametrize("period", [(1, 1), (2, 1), (1, 2), (2, 2), (3, 2), (2, 3)])
def test_lattice_quotient_matches_independent_owner_enumeration(period):
    tiling = LatticeTiling(CELLS, (6, 3, 2), period)
    assert tiling.intersection_classes(7) == independent_intersections(tiling, 7)


def test_five_tile_patch_has_exact_free_boundary_geometry():
    patch = ((0, 2), (0, 3), (1, 0), (1, 1), (1, 2))
    tiling = LatticeTiling(CELLS, (6, 3, 2), (2, 4))
    lines = tiling.window_intersections(7, patch)
    assert len(lines) == 67
    assert len({item for line in lines for item in line}) == 96
    assert {kind for line in lines for kind, _ in line} == {2, 3, 4, 5, 6}


def attack_core(tiling):
    pairs = sorted({mask for line in tiling.intersection_classes(7)
                    for _, mask in line if mask.bit_count() == 2})
    left, right = next((left, right) for left in pairs for right in pairs
                       if left != right and left & right)
    targets = [left, right]
    game = LocalGame(tiling.size, targets)
    attack = game.certificate(False)
    source_sha = "a" * 64
    return {
        "kind": 0,
        "kinds": [0],
        "targets": targets,
        "attack": attack,
        "checked_states": replay_search_certificate(
            tiling.size, targets, attack, defender=False
        ),
        "source_result_sha256": source_sha,
    }, source_sha


def test_problem_replays_seed_and_result_binds_seed_prefix_and_flags():
    tiling = LatticeTiling(CELLS, (6, 3, 2), (1, 1))
    core, source_sha = attack_core(tiling)
    problem = make_lattice_cover_problem(
        tiling, 7, [core], source={"capacity_results": {"source": source_sha}}
    )
    seed = {"tiling": asdict(tiling), "k": 7, "cores": [core], "window": None}
    search = synthesize(tiling, k=7, seed_result=seed, max_rounds=0)
    result = {"schema": COVER_RESULT_SCHEMA, "problem": problem,
              "problem_sha256": problem["problem_sha256"], "search": search}
    assert verify_lattice_search_result(result)["verified"]

    forged = deepcopy(result)
    forged["search"]["recursive_forks"] = True
    with pytest.raises(ValueError, match="frozen problem"):
        verify_lattice_search_result(forged)

    forged = deepcopy(result)
    forged["search"]["cores"] = deepcopy(forged["search"]["cores"])
    forged["search"]["cores"][0]["source_result_sha256"] = "b" * 64
    with pytest.raises(ValueError, match="frozen problem"):
        verify_lattice_search_result(forged)

    forged_problem = deepcopy(problem)
    forged_problem["seed_cores"][0]["checked_states"] += 1
    forged_problem["problem_sha256"] = digest(
        {key: value for key, value in forged_problem.items()
         if key != "problem_sha256"}
    )
    with pytest.raises(ValueError, match="replay count"):
        verify_lattice_cover_problem(forged_problem)
