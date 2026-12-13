"""Differential tests for the native search and its independently checked proofs."""

import gzip
import json
import shutil
import subprocess
import sys
from dataclasses import asdict
from functools import partial
from itertools import combinations
from pathlib import Path
from random import Random

import pytest

pytest.importorskip("z3")

from connectplay.block_native import NativeLocalGame
from connectplay.block_search import (
    BandTiling,
    LocalGame,
    SearchLimit,
    replay_local,
    synthesize,
    verify_result,
)


@pytest.fixture(scope="module")
def binary(tmp_path_factory):
    compiler = shutil.which("g++")
    if not compiler:
        pytest.skip("native solver tests require g++")
    path = tmp_path_factory.mktemp("native") / "local-game"
    source = Path(__file__).resolve().parents[1] / "tools" / "local_game.cpp"
    subprocess.run(
        [
            compiler,
            "-O2",
            "-std=c++20",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-fsanitize=undefined",
            str(source),
            "-o",
            str(path),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
    return path


def test_exhaustive_four_cell_hypergraphs(binary):
    pool = [
        sum(1 << i for i in edge) for length in (2, 3) for edge in combinations(range(4), length)
    ]
    targets = [
        [t for i, t in enumerate(pool) if selection >> i & 1] for selection in range(1 << len(pool))
    ]
    records = [" ".join(map(str, [4, 100000, 1, len(ts), *ts])) for ts in targets]
    result = subprocess.run(
        [str(binary)],
        input="\n".join(records) + "\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    assert not result.stderr
    answers = [json.loads(row) for row in result.stdout.splitlines()]
    assert len(answers) == len(targets) == 1024
    for ts, answer in zip(targets, answers, strict=True):
        safe = LocalGame(4, ts).safe()
        assert answer["status"] == ("safe" if safe else "unsafe")
        replay_local(4, ts, answer["choices"], safe)


def test_larger_local_games_and_budget(binary):
    rng = Random(20260905)
    for size in (6, 8, 10):
        for _ in range(12):
            targets = rng.sample(range(1, 1 << size), 10)
            native = NativeLocalGame(size, targets, binary=binary)
            safe = native.safe()
            assert safe == LocalGame(size, targets).safe()
            replay_local(size, targets, native.certificate(safe), safe)
    with pytest.raises(SearchLimit):
        NativeLocalGame(4, [3], 0, binary=binary).safe()
    with pytest.raises(ValueError):
        NativeLocalGame(26, [3], binary=binary)


def test_native_synthesis_positive_and_negative_controls(binary):
    factory = partial(NativeLocalGame, binary=binary)
    positive = synthesize(BandTiling(4, (0, 1, 2), shared=True), 8, game_factory=factory)
    assert positive["status"] == "candidate"
    verify_result(positive)
    negative = synthesize(BandTiling(4, (0, 1, 2), signs=(1, 1)), game_factory=factory)
    assert negative["status"] == "excluded_local_games"
    verify_result(negative)


def test_certificate_reuses_the_winning_moves_within_budget(binary):
    edges = [(12, 13, 14), (11, 13, 15), (9, 13, 17), (9, 12, 15), (11, 14, 17)]
    targets = [sum(1 << i for i in edge) for edge in edges]
    game = NativeLocalGame(20, targets, 1000, binary=binary)
    assert not game.safe()
    rows = game.certificate(False)
    assert game.visited <= 1000
    assert replay_local(20, targets, rows, False) > 0


def test_native_deadline_interrupts_a_query(tmp_path):
    from time import monotonic

    from connectplay.block_search import TemplateLimit

    sleeper = tmp_path / "sleeper"
    sleeper.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(5)\n")
    sleeper.chmod(0o700)
    game = NativeLocalGame(4, [3], binary=sleeper, deadline=monotonic() + 0.1)
    with pytest.raises(TemplateLimit, match="template time"):
        game.safe()


def test_frontier_snapshot_and_parent_verification(binary, tmp_path):
    tools = Path(__file__).resolve().parents[1] / "tools"
    parent = tmp_path / "parent.json"
    parent.write_text(
        json.dumps(
            {
                "unknown_templates": [
                    {"area": 12, "k": 8, "tiling": asdict(BandTiling(4, (0, 1, 2), shared=True))}
                ]
            }
        )
    )
    output = tmp_path / "run"
    subprocess.run(
        [
            sys.executable,
            str(tools / "search_blocks.py"),
            "--frontier",
            str(parent),
            "--area",
            "12",
            "--native",
            str(binary),
            "--output",
            str(output),
            "--verify",
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    plain = output / "results.jsonl"
    with gzip.open(output / "results.jsonl.gz", "wb") as stream:
        stream.write(plain.read_bytes())
    plain.unlink()
    command = [
        sys.executable,
        str(tools / "verify_blocks.py"),
        str(output),
        "--parent",
        str(parent),
    ]
    subprocess.run(command, check=True, capture_output=True, timeout=30)
    parent.write_text("{}")
    assert subprocess.run(command, capture_output=True, timeout=30).returncode != 0
