"""Independent truth and full certificate checks for the DFPN/pairing combination."""

import copy
import json
import os
import subprocess
from itertools import combinations
from pathlib import Path
from random import Random

import pytest

from connectplay.block_search import LocalGame
from connectplay.pairing_residual import FORMAT, replay_pairing_residual
from connectplay.wide_residual import potential_safe


@pytest.fixture(scope="module")
def binaries(tmp_path_factory):
    root = Path(__file__).resolve().parents[1]
    destination = tmp_path_factory.mktemp("pairing-dfpn", numbered=False) / "ubsan"
    subprocess.run(["g++", "-O2", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                    str(root / "tools/local_game_pairing_dfpn.cpp"), "-o", str(destination)],
                   capture_output=True, check=True, timeout=60)
    control = root / "certificates/defense-pairing-dfpn-v1/pairing-dfpn-static"
    assert control.is_file(), "compile the explicit static acceptance binary first"
    return control, destination


def batch(binary, cases, *, nodes=128, budget=1_000_000):
    commands = [" ".join(map(str, [size, budget, 2, len(targets), *targets]))
                for size, targets in cases]
    run = subprocess.run([str(binary)], input="\n".join(commands) + "\n", text=True,
                         capture_output=True, check=True, timeout=90,
                         env={**os.environ, "CONNECTPLAY_PAIRING_NODES": str(nodes)})
    assert not run.stderr, run.stderr
    answers = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(answers) == len(cases)
    return answers


def proof(size, targets, answer):
    assert answer["certificate_format"] == FORMAT
    return {"format": FORMAT, "size": size, "targets": targets,
            "defender": answer["status"] == "safe", "choices": answer["residual_choices"],
            "pairing_leaves": answer["residual_pairing_leaves"]}


def check(size, targets, answer, truth):
    assert answer["algorithm"] == "dfpn-pairing64-v1"
    assert answer["status"] == ("safe" if truth else "unsafe"), (size, targets, answer)
    certificate = proof(size, targets, answer)
    assert replay_pairing_residual(size, targets, certificate, truth) == answer[
        "certificate_states"]
    return certificate


def test_all_four_cell_families_static_and_ubsan_every_ablation_full_proof(binaries):
    # Labelled LocalGame has neither residual normalization, twin reduction,
    # potential leaves, bounded matchings nor proof-number search.
    cases = [(4, [edge for edge in range(1, 16) if subset >> (edge - 1) & 1])
             for subset in range(1 << 15)]
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    for binary in binaries:
        for nodes in (0, 32, 128):
            for (size, targets), answer, safe in zip(
                    cases, batch(binary, cases, nodes=nodes), truth, strict=True):
                check(size, targets, answer, safe)


def test_disabled_pairing_preserves_old_dfpn_counts_and_choices_exactly(binaries):
    root = Path(__file__).resolve().parents[1]
    original = root / "certificates/defense-wide-dfpn-v1/wide-dfpn-static-v1"
    assert original.is_file()
    rng = Random(202609061954)
    cases = [(size, rng.sample(range(1, 1 << size), rng.randrange(1, 20)))
             for size in (6, 8) for _ in range(96)]
    cases += [(6, [3, 12, 48]), (6, [14, 19, 35, 42, 51, 52]), (8, [3, 5])]
    # No altered PN initialization or ordering may hide inside the new leaf.
    for before, after in zip(batch(original, cases),
                             batch(binaries[0], cases, nodes=0), strict=True):
        for key, value in before.items():
            if key not in {"algorithm", "certificate_format"}:
                assert after[key] == value, (key, before, after)
        assert after["pairing_attempts"] == after["pairing_nodes"] == 0
        assert after["pairing_leaves"] == after["pairing_certificate_nodes"] == 0
        assert not after["residual_pairing_leaves"]


def test_random_larger_games_redundancy_neutral_cells_and_tiny_pair_budget(binaries):
    rng = Random(202609061958)
    cases = []
    for size in (6, 8):
        for _ in range(128):
            active = rng.randrange(2, size + 1)
            cells = rng.sample(range(size), active)
            pool = [sum(1 << cells[i] for i in group)
                    for length in range(2, min(active, 4) + 1)
                    for group in combinations(range(active), length)]
            targets = rng.sample(pool, rng.randrange(0, min(len(pool), 20) + 1))
            if targets and rng.randrange(3) == 0:
                targets.extend([targets[0], (1 << size) - 1])
            cases.append((size, targets))
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    for nodes in (0, 1, 32, 128):
        for (size, targets), answer, safe in zip(
                cases, batch(binaries[1], cases, nodes=nodes), truth, strict=True):
            check(size, targets, answer, safe)


def test_exact_threshold_pairing_leaf_both_parities_and_bit63(binaries):
    full = (1 << 64) - 1
    cases = [(64, []), (64, [full]), (64, [1 << 63]),
             (64, [3 << (2 * i) for i in range(32)]),
             (64, [3 << 62, (1 << 61) | (1 << 63)]),
             (6, [3, 12, 48]), (64, [3, 12, 3 << 62]),
             (6, [14, 19, 35, 42, 51, 52]), (8, [3, 12, 48])]
    truths = [True, True, False, True, False, True, True, True, True]
    assert not potential_safe(6, [3, 12, 48])  # Phi+max == 1, strict failure.
    for binary in binaries:
        answers = batch(binary, cases, nodes=128)
        for (size, targets), answer, truth in zip(cases, answers, truths, strict=True):
            check(size, targets, answer, truth)
        assert answers[5]["visited"] == answers[5]["certificate_states"] == 1
        assert answers[5]["pairing_leaves"] == 1
        assert answers[5]["residual_choices"] == []
        # At one matching node the three-pair root cannot be discovered. Its
        # safe result must still be obtained, with all active and neutral moves.
        low = batch(binary, [(8, [3, 12, 48])], nodes=1)[0]
        check(8, [3, 12, 48], low, True)
        assert low["visited"] > 1
    # Verify explicit odd-parity leaves using the same labelled exact oracle.
    from connectplay.pairing_residual import find_pairing, verify_pairing

    for subset in range(1 << 7):
        targets = [edge for edge in range(1, 8) if subset >> (edge - 1) & 1]
        matching = find_pairing(targets)
        if matching is not None:
            assert verify_pairing(3, targets, matching)
            assert LocalGame(4, targets).safe(8, 0)


def test_matching_failure_and_every_finite_state_exhaustion_remain_unknown(binaries):
    # This safe family has no static covering matching. Bounded failure can
    # therefore neither set disproof=0 nor be treated as a negative oracle.
    targets = [14, 19, 35, 42, 51, 52]
    assert LocalGame(6, targets).safe()
    for nodes in (0, 1, 32, 128):
        complete = batch(binaries[1], [(6, targets)], nodes=nodes)[0]
        check(6, targets, complete, True)
        for budget in range(min(complete["visited"], 12)):
            limited = batch(binaries[1], [(6, targets)], nodes=nodes, budget=budget)[0]
            assert limited["status"] == "unknown"
            assert limited["reason"] == "state_limit"
            assert limited["visited"] == budget + 1
            assert "residual_choices" not in limited
            assert "residual_pairing_leaves" not in limited
    zero = batch(binaries[0], [(6, [3, 12, 48])], nodes=128, budget=0)[0]
    assert zero["status"] == "unknown" and zero["reason"] == "state_limit"


def test_pairing_proof_tampering_and_omitted_neutral_reply_are_rejected(binaries):
    targets = [3, 12, 48]
    certificate = proof(6, targets, batch(binaries[1], [(6, targets)])[0])
    for key, value in (("size", 8), ("targets", [3, 5]), ("defender", False),
                       ("format", "wrong")):
        changed = copy.deepcopy(certificate)
        changed[key] = value
        with pytest.raises(ValueError):
            replay_pairing_residual(6, targets, changed, True)
    for pairs in ([], [[0, 1], [2, 3]], [[0, 1], [1, 2], [4, 5]],
                  [[0, 0], [2, 3], [4, 5]], [[0, 1], [2, 3], [4, 6]]):
        changed = copy.deepcopy(certificate)
        changed["pairing_leaves"][0][2] = pairs
        with pytest.raises(ValueError):
            replay_pairing_residual(6, targets, changed, True)
    changed = copy.deepcopy(certificate)
    changed["pairing_leaves"][0][0] -= 1
    with pytest.raises(ValueError):
        replay_pairing_residual(6, targets, changed, True)
    attack_targets = [3, 5]
    answer = batch(binaries[1], [(6, attack_targets)])[0]
    attack = check(6, attack_targets, answer, False)
    neutral = next(row for row in attack["choices"] if row[0] == 4 and row[1] == [1, 2])
    attack["choices"].remove(neutral)
    with pytest.raises(ValueError, match="missing residual proof choice"):
        replay_pairing_residual(6, attack_targets, attack, False)
    safe_targets = [14, 19, 35, 42, 51, 52]
    safe = check(6, safe_targets, batch(binaries[1], [(6, safe_targets)])[0], True)
    assert safe["choices"]
    safe["choices"].pop()
    with pytest.raises(ValueError, match="missing residual proof choice"):
        replay_pairing_residual(6, safe_targets, safe, True)


@pytest.mark.parametrize("setting", ["", "-1", "100001", "no", "1.5", "+32", "32x"])
def test_invalid_pairing_budget_is_rejected(binaries, setting):
    run = subprocess.run([str(binaries[1])], input="6 1000 2 1 3\n", text=True,
                         capture_output=True, timeout=5,
                         env={**os.environ, "CONNECTPLAY_PAIRING_NODES": setting})
    assert run.returncode == 2
    assert not run.stdout and not run.stderr


@pytest.mark.parametrize("size,target", [(64, 0), (64, -1), (64, 1 << 64),
                                        (62, 1 << 62), (66, 3), (63, 3), (64, "3x")])
def test_invalid_full_width_masks_are_rejected_without_ubsan(binaries, size, target):
    run = subprocess.run([str(binaries[1])], input=f"{size} 1000 2 1 {target}\n", text=True,
                         capture_output=True, timeout=5)
    assert run.returncode == 2
    assert not run.stderr
