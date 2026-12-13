"""Exact-result and independent-proof checks for DFPN tie-order portfolios."""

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
    ubsan = tmp_path_factory.mktemp("pairing-dfpn-portfolio", numbered=False) / "ubsan"
    subprocess.run(
        [
            "g++", "-O2", "-std=c++20", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
            str(root / "tools/local_game_pairing_dfpn_v2.cpp"), "-o", str(ubsan),
        ],
        capture_output=True,
        check=True,
        timeout=60,
    )
    old = root / "certificates/defense-pairing-dfpn-v1/pairing-dfpn-static"
    static = root / (
        "certificates/defense-pairing-dfpn-portfolio-v2/"
        "pairing-dfpn-portfolio-static"
    )
    assert old.is_file() and static.is_file()
    return old, static, ubsan


def batch(binary, cases, *, seed=None, nodes=32, budget=1_000_000):
    commands = [
        " ".join(map(str, [size, budget, 2, len(targets), *targets]))
        for size, targets in cases
    ]
    environment = {**os.environ, "CONNECTPLAY_PAIRING_NODES": str(nodes)}
    if seed is not None:
        environment["CONNECTPLAY_ORDER_SEED"] = str(seed)
    run = subprocess.run(
        [str(binary)],
        input="\n".join(commands) + "\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=90,
        env=environment,
    )
    assert not run.stderr
    answers = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(answers) == len(cases)
    return answers


def check(size, targets, answer, truth, seed):
    assert answer["algorithm"] == "dfpn-pairing64-portfolio-v2"
    assert answer["order_seed"] == seed
    assert answer["status"] == ("safe" if truth else "unsafe")
    assert answer["certificate_format"] == FORMAT
    certificate = {
        "format": FORMAT,
        "size": size,
        "targets": targets,
        "defender": truth,
        "choices": answer["residual_choices"],
        "pairing_leaves": answer["residual_pairing_leaves"],
    }
    assert replay_pairing_residual(size, targets, certificate, truth) == answer[
        "certificate_states"
    ]


def test_seed_zero_is_byte_for_byte_v1_search_and_proof(binaries):
    old, static, _ = binaries
    rng = Random(202609062030)
    cases = [
        (size, rng.sample(range(1, 1 << size), rng.randrange(0, 20)))
        for size in (6, 8)
        for _ in range(96)
    ]
    before = batch(old, cases)
    after = batch(static, cases, seed=0)
    for prior, current in zip(before, after, strict=True):
        current = dict(current)
        assert current.pop("order_seed") == 0
        assert current.pop("algorithm") == "dfpn-pairing64-portfolio-v2"
        prior = dict(prior)
        assert prior.pop("algorithm") == "dfpn-pairing64-v1"
        assert current == prior


def test_seeded_orders_match_labelled_oracle_and_replay_full_proofs(binaries):
    _, static, ubsan = binaries
    rng = Random(202609062031)
    cases = []
    for size in (6, 8):
        for _ in range(128):
            active = rng.randrange(2, size + 1)
            cells = rng.sample(range(size), active)
            pool = [
                sum(1 << cells[index] for index in group)
                for length in range(1, min(active, 4) + 1)
                for group in combinations(range(active), length)
            ]
            targets = rng.sample(pool, rng.randrange(0, min(len(pool), 20) + 1))
            if targets and rng.randrange(3) == 0:
                targets.extend((targets[0], (1 << size) - 1))
            cases.append((size, targets))
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    for binary in (static, ubsan):
        for seed in (1, 8, 2**64 - 1):
            for (size, targets), answer, safe in zip(
                cases, batch(binary, cases, seed=seed), truth, strict=True
            ):
                check(size, targets, answer, safe, seed)


def test_order_changes_only_search_and_exhaustion_remains_unknown(binaries):
    _, static, _ = binaries
    cases = [
        (8, [3, 5]),
        (8, [14, 19, 35, 42, 51, 52]),
        (6, [13, 6, 34, 54, 12, 35, 29, 24]),
    ]
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    answers = {}
    for seed in (0, 8):
        complete = batch(static, cases, seed=seed)
        answers[seed] = complete
        for (size, targets), answer, safe in zip(cases, complete, truth, strict=True):
            check(size, targets, answer, safe, seed)
            limited = batch(
                static,
                [(size, targets)],
                seed=seed,
                budget=max(0, answer["visited"] - 2),
            )[0]
            assert limited["status"] == "unknown"
            assert limited["reason"] == "state_limit"
            assert "residual_choices" not in limited
    assert any(
        answers[0][index]["visited"] != answers[8][index]["visited"]
        for index in range(len(cases))
    )


@pytest.mark.parametrize("setting", ["", "-1", "+8", "8x", "1.5", str(2**64)])
def test_invalid_order_seed_is_rejected(binaries, setting):
    _, _, ubsan = binaries
    run = subprocess.run(
        [str(ubsan)],
        input="6 1000 2 1 3\n",
        text=True,
        capture_output=True,
        timeout=5,
        env={**os.environ, "CONNECTPLAY_ORDER_SEED": setting},
    )
    assert run.returncode == 2
    assert not run.stdout and not run.stderr
