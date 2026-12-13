"""Independent exhaustive, boundary and adversarial checks for potential64 proofs."""

import copy
import json
import os
import shutil
import subprocess
from itertools import combinations
from pathlib import Path
from random import Random

import pytest

pytest.importorskip("z3")

from connectplay.block_search import LocalGame, SearchLimit
from connectplay.wide_residual import (
    FORMAT,
    WideResidualLocalGame,
    potential_safe,
    replay_wide_residual,
)


@pytest.fixture(scope="module")
def binaries(tmp_path_factory):
    compiler = shutil.which("g++")
    if compiler is None:
        pytest.skip("wide residual differential tests require g++")
    root = Path(__file__).resolve().parents[1]
    directory = tmp_path_factory.mktemp("wide-residual", numbered=False)
    source = root / os.environ.get("CONNECTPLAY_WIDE_SOURCE", "tools/local_game_wide_residual.cpp")
    sanitized = directory / "wide-residual-ubsan"
    subprocess.run([compiler, "-O2", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                    str(source), "-o", str(sanitized)], check=True, capture_output=True, timeout=60)
    control = root / os.environ.get("CONNECTPLAY_WIDE_CONTROL", (
        "certificates/defense-strip-literature-v1/wide-residual-control"))
    return control if control.exists() else sanitized, sanitized


def batch(binary, cases, *, flag=2, budget=1_000_000):
    records = [" ".join(map(str, [size, budget, flag, len(targets), *targets]))
               for size, targets in cases]
    run = subprocess.run([str(binary)], input="\n".join(records) + "\n", text=True,
                         check=True, capture_output=True, timeout=90)
    assert not run.stderr, run.stderr
    answers = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(answers) == len(cases)
    return answers


def certificate(size, targets, answer):
    assert answer["certificate_format"] == FORMAT
    return {"format": FORMAT, "size": size, "targets": targets,
            "defender": answer["status"] == "safe", "choices": answer["residual_choices"]}


def check_answer(size, targets, answer, expected):
    assert answer["status"] == ("safe" if expected else "unsafe"), (size, targets, answer)
    count = replay_wide_residual(size, targets, certificate(size, targets, answer), expected)
    assert count == answer["certificate_states"]
    return count


def test_all_32768_four_cell_families_and_full_proofs(binaries):
    # Both the supplied control and a fresh UBSan build use a persistent input
    # stream. The expected value uses the old labelled exact solver, which has
    # no residual normalization, twin pruning or potential leaves.
    cases = [(4, [edge for edge in range(1, 16) if subset >> (edge - 1) & 1])
             for subset in range(1 << 15)]
    expected = [LocalGame(size, targets).safe() for size, targets in cases]
    for binary in dict.fromkeys(binaries):
        answers = batch(binary, cases)
        for (size, targets), answer, safe in zip(cases, answers, expected, strict=True):
            check_answer(size, targets, answer, safe)


def test_random_six_and_eight_cell_games_include_redundancy_and_neutral_cells(binaries):
    rng = Random(202609061819)
    cases = []
    for size in (6, 8):
        for _ in range(96):
            active = rng.randint(2, size)
            cells = rng.sample(range(size), active)
            pool = [sum(1 << cells[index] for index in group)
                    for length in range(2, min(active, 4) + 1)
                    for group in combinations(range(active), length)]
            targets = rng.sample(pool, rng.randint(0, min(len(pool), 16)))
            if targets and rng.randrange(3) == 0:
                targets.extend([targets[0], (1 << size) - 1])
            cases.append((size, targets))
    for (size, targets), answer in zip(cases, batch(binaries[1], cases), strict=True):
        check_answer(size, targets, answer, LocalGame(size, targets, max_states=500_000).safe())


def test_potential_sufficient_condition_for_both_legal_turn_parities():
    # Enumerate all odd three-cell residual games: Black already used the
    # fourth, neutral cell, so the exact labelled solver starts at White's turn.
    for subset in range(1 << 7):
        targets = [edge for edge in range(1, 8) if subset >> (edge - 1) & 1]
        if potential_safe(3, targets):
            assert LocalGame(4, targets).safe(8, 0), targets
    # Same hypergraph, different parity: triangle is safe with Breaker first.
    assert potential_safe(3, [3, 5, 6])
    assert LocalGame(4, [3, 5, 6]).safe(8, 0)
    assert not potential_safe(4, [3, 5, 6])
    assert not LocalGame(4, [3, 5, 6]).safe()
    assert potential_safe(4, [])
    assert not potential_safe(3, [0])


def test_exact_threshold_equality_is_not_accepted_and_failure_is_not_unsafety(binaries):
    # Maker: Phi=1/2 and maximum incidence=1/2, an immediate fork.
    assert not potential_safe(4, [3, 5])
    assert not LocalGame(4, [3, 5]).safe()
    # Breaker: four cycle edges give Phi=1, and any reply leaves a Maker fork.
    cycle = [3, 6, 12, 9]
    assert not potential_safe(5, cycle)
    assert not LocalGame(6, cycle).safe(32, 0)
    # Equality can also be safe: three disjoint pairs have Phi+max=1.
    targets = [3, 12, 48]
    assert not potential_safe(6, targets)
    assert LocalGame(6, targets).safe()
    answer = batch(binaries[1], [(6, targets)])[0]
    assert answer["residual_choices"]
    assert check_answer(6, targets, answer, True) > 1


def test_full_width_masks_and_every_dense_bit_including_63(binaries):
    full = (1 << 64) - 1
    high = 1 << 63
    cases = [(64, []), (64, [high]), (64, [full]),
             (64, [3 << 62, (1 << 61) | high]),
             (64, [3 << (2 * pair) for pair in range(32)]),
             (64, [full ^ (1 << index) for index in range(64)])]
    expected = [True, False, True, False, True, True]
    for binary in dict.fromkeys(binaries):
        answers = batch(binary, cases)
        for (size, targets), answer, safe in zip(cases, answers, expected, strict=True):
            check_answer(size, targets, answer, safe)
            if targets == [full]:
                assert answer["potential_leaves"] == 1
                assert answer["residual_choices"] == []
    # Very small dyadic weights must remain exact integers at exponent 64.
    assert potential_safe(64, [full])
    assert not potential_safe(64, [high])


def test_high_sparse_labels_with_explicit_pairing_defenses_and_immediate_forks(binaries):
    locations = [0, 2, 17, 40, 62, 63]
    small = [[], [1], [3, 5], [3, 12, 48], [7, 56], [7, 11, 13, 14]]
    cases = [(64, [sum(1 << locations[index] for index in range(6) if edge >> index & 1)
                   for edge in targets]) for targets in small]
    answers = batch(binaries[1], cases)
    expected = [True, False, False, True, True, True]
    for original, (size, targets), answer, safe in zip(
            small, cases, answers, expected, strict=True):
        # The positive examples have explicit pairing defenses on six cells;
        # pair all 58 new neutral cells among themselves. The negative examples
        # are an immediate singleton or a two-threat fork, regardless of passes.
        assert LocalGame(6, original).safe() == safe
        check_answer(size, targets, answer, safe)


def test_attack_proof_cannot_omit_the_opponents_neutral_branch(binaries):
    targets = [3, 5]
    answer = batch(binaries[1], [(6, targets)])[0]
    proof = certificate(6, targets, answer)
    check_answer(6, targets, answer, False)
    # Maker takes the common vertex; if Breaker plays neutral, both singleton
    # threats remain. An active Breaker reply would leave only one singleton.
    neutral = next(row for row in proof["choices"] if row[0] == 4 and row[1] == [1, 2])
    changed = copy.deepcopy(proof)
    changed["choices"].remove(neutral)
    with pytest.raises(ValueError, match="missing residual certificate choice"):
        replay_wide_residual(6, targets, changed, False)


def test_tampered_identity_choices_and_reachability_are_rejected(binaries):
    targets = [3, 12, 48]
    answer = batch(binaries[1], [(6, targets)])[0]
    proof = certificate(6, targets, answer)
    assert replay_wide_residual(6, targets, proof, True) > 1
    for key, value in (("size", 8), ("defender", False), ("targets", [1]), ("format", "old")):
        changed = copy.deepcopy(proof)
        changed[key] = value
        with pytest.raises(ValueError):
            replay_wide_residual(6, targets, changed, True)
    for move in (64, True):
        changed = copy.deepcopy(proof)
        changed["choices"][0][2] = move
        with pytest.raises(ValueError):
            replay_wide_residual(6, targets, changed, True)
    changed = copy.deepcopy(proof)
    changed["choices"][0][0] -= 1
    with pytest.raises(ValueError, match="wrong player"):
        replay_wide_residual(6, targets, changed, True)
    changed = copy.deepcopy(proof)
    changed["choices"].append(changed["choices"][0])
    with pytest.raises(ValueError, match="duplicate"):
        replay_wide_residual(6, targets, changed, True)
    changed = copy.deepcopy(proof)
    changed["choices"][0][1].append(changed["choices"][0][1][0])
    with pytest.raises(ValueError, match="noncanonical"):
        replay_wide_residual(6, targets, changed, True)
    changed = copy.deepcopy(proof)
    changed["choices"].pop()
    with pytest.raises(ValueError, match="missing residual certificate choice"):
        replay_wide_residual(6, targets, changed, True)
    # A row for an otherwise safe potential leaf is unused and must be rejected.
    changed = {"format": FORMAT, "size": 6, "targets": [7], "defender": True,
               "choices": [[5, [3], 0]]}
    with pytest.raises(ValueError, match="unreachable"):
        replay_wide_residual(6, [7], changed, True)
    with pytest.raises(ValueError, match="side"):
        replay_wide_residual(6, targets, proof, 1)
    with pytest.raises(ValueError, match="potential defense"):
        replay_wide_residual(6, [7], {"format": FORMAT, "size": 6, "targets": [7],
                                      "defender": False, "choices": []}, False)


@pytest.mark.parametrize("size,target", [
    (64, 0), (64, -1), (64, 1 << 64), (62, 1 << 62), (66, 3), (63, 3),
    (64, "-18446744073709551615"), (64, "18446744073709551616"), (64, "3x"),
])
def test_native_rejects_out_of_range_or_malformed_full_width_masks(binaries, size, target):
    result = subprocess.run([str(binaries[1])], input=f"{size} 1000 2 1 {target}\n", text=True,
                            capture_output=True, timeout=5)
    assert result.returncode == 2
    assert not result.stderr


def test_wrapper_budget_side_and_separate_format_contract(binaries):
    with pytest.raises(SearchLimit):
        WideResidualLocalGame(64, [3], 0, binary=binaries[0]).safe()
    with pytest.raises(SearchLimit):
        WideResidualLocalGame(64, [3], 0, binary=binaries[0]).certificate(True)
    with pytest.raises(ValueError, match="wrong side"):
        WideResidualLocalGame(64, [1 << 63], binary=binaries[0]).certificate(True)
    with pytest.raises(ValueError, match="at most 64"):
        WideResidualLocalGame(66, [3], binary=binaries[0])
    game = WideResidualLocalGame(64, [(1 << 64) - 1], 1, binary=binaries[0])
    proof = game.certificate(True)
    assert proof["format"] == FORMAT
    assert replay_wide_residual(64, [(1 << 64) - 1], proof, True) == 1
