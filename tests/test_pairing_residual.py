"""Independent matching enumeration, complete truth checks and malicious proof inputs."""

import copy
import json
import subprocess
from itertools import combinations
from pathlib import Path
from random import Random

import pytest

from connectplay.block_search import LocalGame
from connectplay.pairing_residual import (
    FORMAT,
    compress_defense,
    find_pairing,
    replay_pairing_residual,
    verify_pairing,
)
from connectplay.wide_residual import potential_safe, replay_wide_residual


def all_matchings(vertices):
    if not vertices:
        yield ()
        return
    a, *rest = vertices
    yield from all_matchings(rest)
    for b in rest:
        for after in all_matchings([v for v in rest if v != b]):
            yield (frozenset((a, b)), *after)


def native_answers(cases):
    binary = Path(__file__).resolve().parents[1] / (
        "certificates/defense-strip-literature-v1/wide-residual-control")
    if not binary.is_file():
        pytest.skip("the frozen potential64 control is required")
    commands = [" ".join(map(str, [size, 1_000_000, 2, len(targets), *targets]))
                for size, targets in cases]
    run = subprocess.run([str(binary)], input="\n".join(commands) + "\n", text=True,
                         capture_output=True, check=True, timeout=90)
    assert not run.stderr
    rows = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(rows) == len(cases)
    return rows


def source_proof(size, targets, result):
    return {"format": result["certificate_format"], "size": size, "targets": targets,
            "defender": result["status"] == "safe", "choices": result["residual_choices"]}


def pairing_root(size, targets, pairs):
    return {"format": FORMAT, "size": size, "targets": targets, "defender": True,
            "choices": [], "pairing_leaves": [[size, targets, pairs]]}


def test_all_four_cell_target_families_match_complete_matching_enumeration_and_game_truth():
    matchings = list(all_matchings(list(range(4))))
    families = {mask: frozenset(i for i in range(4) if mask & (1 << i))
                for mask in range(1, 16)}
    for subset in range(1 << 15):
        targets = [edge for edge in range(1, 16) if subset >> (edge - 1) & 1]
        expected = any(all(any(pair <= families[edge] for pair in matching)
                           for edge in targets) for matching in matchings)
        actual = find_pairing(targets, max_nodes=128)
        assert (actual is not None) == expected, targets
        if actual is not None:
            assert verify_pairing(4, targets, actual)
            assert LocalGame(4, targets).safe()
    # Odd residual parity: Maker already consumed one neutral cell.
    for subset in range(1 << 7):
        targets = [edge for edge in range(1, 8) if subset >> (edge - 1) & 1]
        actual = find_pairing(targets)
        if actual is not None:
            assert verify_pairing(3, targets, actual)
            assert LocalGame(4, targets).safe(8, 0)


def test_pairing_leaf_is_stronger_than_strict_potential_and_supports_bit63():
    for size in (6, 64):
        targets = [3 << (2 * i) for i in range(size // 2)]
        pairs = [[2 * i, 2 * i + 1] for i in range(size // 2)]
        assert not potential_safe(size, targets)
        assert find_pairing(targets) is not None
        stats = {}
        assert replay_pairing_residual(size, targets, pairing_root(size, targets, pairs),
                                       True, stats=stats) == 1
        assert stats == {"states": 1, "pairing_leaves": 1, "potential_leaves": 0, "choices": 0}


def test_failed_bounded_matching_is_not_a_game_exclusion():
    targets = [14, 19, 35, 42, 51, 52]
    assert find_pairing(targets, max_nodes=10000) is None
    assert LocalGame(6, targets).safe()
    assert find_pairing([3, 12, 48], max_nodes=0) is None
    assert LocalGame(6, [3, 12, 48]).safe()


def test_conversion_on_all_four_cell_families_and_random_larger_complete_proofs():
    cases = [(4, [edge for edge in range(1, 16) if subset >> (edge - 1) & 1])
             for subset in range(1 << 15)]
    rng = Random(19530906)
    for size in (6, 8):
        pool = [sum(1 << vertex for vertex in group) for length in (2, 3, 4)
                for group in combinations(range(size), length)]
        cases.extend((size, rng.sample(pool, rng.randint(3, 16))) for _ in range(128))
    for (size, targets), answer in zip(cases, native_answers(cases), strict=True):
        source = source_proof(size, targets, answer)
        truth = LocalGame(size, targets).safe()
        assert truth == source["defender"]
        if truth:
            converted = compress_defense(size, targets, source)
            assert replay_pairing_residual(size, targets, converted, True) > 0
        else:
            with pytest.raises(ValueError, match="identity"):
                compress_defense(size, targets, source)


def test_conditional_source_replies_and_all_opponent_moves_survive_compression():
    cases = [(6, [14, 19, 35, 42, 51, 52]),
             (6, [11, 22, 34, 38, 43, 44, 50]),
             (8, [9, 13, 19, 83, 152, 156, 195, 225])]
    for (size, targets), answer in zip(cases, native_answers(cases), strict=True):
        source = source_proof(size, targets, answer)
        assert replay_wide_residual(size, targets, source, True) > 1
        proof = compress_defense(size, targets, source)
        assert proof["choices"]
        assert replay_pairing_residual(size, targets, proof, True) > 1
        changed = copy.deepcopy(proof)
        changed["choices"].pop()
        with pytest.raises(ValueError, match="missing residual proof choice"):
            replay_pairing_residual(size, targets, changed, True)


@pytest.mark.parametrize("pairs", [[], [[0, 1], [2, 3]], [[0, 1], [1, 2], [4, 5]],
                                  [[0, 0], [2, 3], [4, 5]], [[0, 1], [2, 3], [4, 6]],
                                  [[False, 1], [2, 3], [4, 5]], [3, 12, 48]])
def test_missing_overlapping_outside_noninteger_pairing_cells_are_rejected(pairs):
    targets = [3, 12, 48]
    with pytest.raises(ValueError):
        replay_pairing_residual(6, targets, pairing_root(6, targets, pairs), True)


def test_certificate_identity_duplicate_unreachable_and_wrong_side_are_rejected():
    targets = [3, 12, 48]
    proof = pairing_root(6, targets, [[0, 1], [2, 3], [4, 5]])
    for key, value in (("size", 8), ("targets", [3, 5]), ("defender", False),
                       ("format", "unrecognized")):
        changed = copy.deepcopy(proof)
        changed[key] = value
        with pytest.raises(ValueError):
            replay_pairing_residual(6, targets, changed, True)
    changed = copy.deepcopy(proof)
    changed["pairing_leaves"] += changed["pairing_leaves"]
    with pytest.raises(ValueError, match="duplicate"):
        replay_pairing_residual(6, targets, changed, True)
    changed = copy.deepcopy(proof)
    changed["pairing_leaves"].append([5, [3, 12], [[0, 1], [2, 3]]])
    with pytest.raises(ValueError, match="unreachable"):
        replay_pairing_residual(6, targets, changed, True)
    proof["defender"] = False
    with pytest.raises(ValueError, match="attack"):
        replay_pairing_residual(6, targets, proof, False)


def test_attack_cannot_omit_the_neutral_opponent_move():
    targets = [3, 5]
    answer = native_answers([(6, targets)])[0]
    proof = source_proof(6, targets, answer)
    proof.update(format=FORMAT, pairing_leaves=[])
    assert replay_pairing_residual(6, targets, proof, False) > 1
    row = next(row for row in proof["choices"] if row[0] == 4 and row[1] == [1, 2])
    proof["choices"].remove(row)
    with pytest.raises(ValueError, match="missing residual proof choice"):
        replay_pairing_residual(6, targets, proof, False)
