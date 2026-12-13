"""Cross-check native pairing leaves against labelled game truth and a set replay."""

import json
import os
import subprocess
from itertools import combinations
from pathlib import Path
from random import Random

import pytest

from connectplay.block_search import LocalGame
from connectplay.pairing_residual import FORMAT, replay_pairing_residual


@pytest.fixture(scope="module")
def binaries(tmp_path_factory):
    root = Path(__file__).resolve().parents[1]
    destination = tmp_path_factory.mktemp("pairing-native", numbered=False) / "ubsan"
    subprocess.run(["g++", "-O2", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                    str(root / "tools/local_game_pairing_residual.cpp"), "-o", str(destination)],
                   capture_output=True, check=True, timeout=60)
    return root / "certificates/defense-pairing-residual-v1/pairing-control", destination


def batch(binary, cases, *, nodes=128, budget=1_000_000):
    commands = [" ".join(map(str, [size, budget, 2, len(targets), *targets]))
                for size, targets in cases]
    env = {**os.environ, "CONNECTPLAY_PAIRING_NODES": str(nodes)}
    run = subprocess.run([str(binary)], input="\n".join(commands) + "\n", text=True,
                         capture_output=True, check=True, env=env, timeout=90)
    assert not run.stderr
    answers = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(answers) == len(cases)
    return answers


def check(size, targets, answer, truth):
    assert answer["status"] == ("safe" if truth else "unsafe")
    assert answer["certificate_format"] == FORMAT
    certificate = {"format": FORMAT, "size": size, "targets": targets, "defender": truth,
                   "choices": answer["residual_choices"],
                   "pairing_leaves": answer["residual_pairing_leaves"]}
    checked = replay_pairing_residual(size, targets, certificate, truth)
    assert checked == answer["certificate_states"]


def test_all_four_cell_families_static_and_ubsan_with_full_proofs(binaries):
    cases = [(4, [edge for edge in range(1, 16) if subset >> (edge - 1) & 1])
             for subset in range(1 << 15)]
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    for binary in binaries:
        for (size, targets), answer, safe in zip(cases, batch(binary, cases), truth, strict=True):
            check(size, targets, answer, safe)


def test_random_larger_games_and_budget_ablation_have_the_same_complete_truth(binaries):
    rng = Random(202609061930)
    cases = []
    for size in (6, 8):
        pool = [sum(1 << v for v in group) for length in (2, 3, 4)
                for group in combinations(range(size), length)]
        cases.extend((size, rng.sample(pool, rng.randint(3, 16))) for _ in range(128))
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    for nodes in (0, 1, 32, 128):
        for (size, targets), answer, safe in zip(
            cases, batch(binaries[1], cases, nodes=nodes), truth, strict=True
        ):
            check(size, targets, answer, safe)


def test_full_width_and_bit63_pairing_leaves_are_replayed(binaries):
    full = (1 << 64) - 1
    cases = [(64, [full]), (64, [1 << 63]),
             (64, [3 << (2 * i) for i in range(32)]),
             (64, [3 << 62, (1 << 61) | (1 << 63)]),
             (6, [3, 12, 48]), (6, [14, 19, 35, 42, 51, 52])]
    for binary in binaries:
        answers = batch(binary, cases)
        for (size, targets), answer, truth in zip(
            cases, answers, (True, False, True, False, True, True), strict=True
        ):
            check(size, targets, answer, truth)
        assert answers[4]["visited"] == 1
        assert answers[4]["pairing_leaves"] == 1
        assert answers[4]["certificate_states"] == 1


def test_zero_budget_is_unknown_and_invalid_pairing_budget_is_rejected(binaries):
    answer = batch(binaries[0], [(6, [3, 12, 48])], budget=0)[0]
    assert answer["status"] == "unknown"
    assert "residual_choices" not in answer
    for value in ("-1", "100001", "no", "1.5"):
        run = subprocess.run([str(binaries[0])], input="6 10000 2 1 3\n", text=True,
                             capture_output=True, env={**os.environ,
                             "CONNECTPLAY_PAIRING_NODES": value}, timeout=5)
        assert run.returncode == 2
        assert not run.stdout
