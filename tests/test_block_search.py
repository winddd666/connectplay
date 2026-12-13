"""Cross-check synthesis, local pruning, certificates, and infinite geometry."""

import gzip
import hashlib
import json
import subprocess
import sys
from dataclasses import asdict
from functools import cache
from itertools import combinations, permutations, product
from pathlib import Path
from random import Random

import pytest

pytest.importorskip("z3", reason="install connectplay[research] for structure-search tests")

from connectplay.block_search import (
    BandTiling,
    LocalGame,
    centered_fork_cores,
    forcing_fork_cores,
    intersections,
    replay_local,
    synthesize,
    verify_result,
)
from connectplay.zetters import TARGETS, locate


def reference(size, targets):
    edges = [{i for i in range(size) if t >> i & 1} for t in targets]

    @cache
    def safe(black, white):
        if any(e <= black for e in edges):
            return False
        empty = set(range(size)) - black - white
        if not empty:
            return True
        if len(black) == len(white):
            return all(safe(black | {b}, white) for b in empty)
        return any(safe(black, white | {w}) for w in empty)

    return safe(frozenset(), frozenset())


def test_local_search_against_unpruned_reference():
    pool = [
        sum(1 << i for i in edge) for length in (2, 3) for edge in combinations(range(4), length)
    ]
    for selection in range(1 << len(pool)):
        targets = [t for i, t in enumerate(pool) if selection >> i & 1]
        assert LocalGame(4, targets).safe() == reference(4, targets)
    rng = Random(20260904)
    for _ in range(40):
        targets = rng.sample(range(1, 64), rng.randrange(1, 10))
        game = LocalGame(6, targets)
        safe = game.safe()
        assert safe == reference(6, targets)
        rows = game.certificate(safe)
        assert replay_local(6, targets, rows, safe) > 0


def test_general_partition_matches_original_and_negative_periods():
    original = BandTiling(4, (0, 1, 2), shared=True)
    tilings = [original, BandTiling(3, (0, -1, 0, 1), (1, -1, 1, 1), (0, 2, 1, 0), 3)]
    for tiling in tilings:
        px, py = tiling.period
        for x, y in product(range(-13, 14), repeat=2):
            tile, kind, cell = tiling.locate((x, y))
            assert tiling.unlocate(tile, cell) == (x, y)
            tx, kx, ix = tiling.locate((x + px, y))
            ty, ky, iy = tiling.locate((x, y + py))
            assert (kx, ix) == (kind, cell) == (ky, iy)
            assert tx == (tile[0] + tiling.column_period, tile[1])
            assert ty == (tile[0], tile[1] + len(tiling.signs))
            if tiling is original:
                assert (tile, cell) == locate((x, y))


def test_g8_positive_control_and_g7_exclusion():
    tiling = BandTiling(4, (0, 1, 2), shared=True)
    lines = intersections(tiling, 8)
    assert len(lines) == 96
    assert all(any(m & t == t for _, m in line for t in TARGETS) for line in lines)
    positive = synthesize(tiling, 8)
    assert positive["status"] == "candidate"
    verify_result(positive)
    for shared in (True, False):
        negative = synthesize(BandTiling(4, (0, 1, 2), shared=shared), 7)
        assert negative["status"] == "excluded_pair_constraints"
        verify_result(negative)


def test_budget_is_unknown_and_never_exclusion():
    tiling = BandTiling(4, (0, 1, 2), shared=True)
    assert synthesize(tiling, 8, max_states=0)["status"] == "unknown_local_budget"
    assert synthesize(tiling, 8, max_rounds=0)["status"] == "unknown_round_budget"
    timed = synthesize(tiling, 8, max_seconds=0)
    assert timed["status"] == "unknown_template_time"
    verify_result(timed)


def test_pair_triple_forks_and_eight_control():
    for a, b, c, x, y in permutations(range(6), 5):
        targets = [(1 << a) | (1 << x), (1 << b) | (1 << y), (1 << a) | (1 << b) | (1 << c)]
        assert not reference(6, targets)
    tiling = BandTiling(4, (0, 0, 1, 1))
    assert synthesize(tiling, max_rounds=0)["status"] == "unknown_round_budget"
    excluded = synthesize(tiling, max_rounds=0, triple_forks=True)
    assert excluded["status"] == "excluded_pair_constraints"
    verify_result(excluded)
    positive = synthesize(BandTiling(4, (0, 1, 2), shared=True), 8, triple_forks=True)
    assert positive["status"] == "candidate"
    verify_result(positive)


def test_local_counterexamples_refine_cover_constraints():
    result = synthesize(BandTiling(4, (0, 1, 2), signs=(1, 1)))
    assert result["status"] == "excluded_local_games"
    assert result["cores"]
    verify_result(result)
    result["cores"][0]["attack"] = []
    with pytest.raises(ValueError, match="missing or occupied"):
        verify_result(result)


def test_minimization_budget_preserves_verified_unreduced_core():
    tiling = BandTiling(4, (0, 1, 2), signs=(1, 1))
    result = synthesize(tiling, max_rounds=1, minimize_states=0)
    assert result["cores"]
    assert result["minimize_calls"] == result["minimize_limits"] > 0
    assert result["local_calls"] == result["minimize_calls"] + 1
    assert result["status"] in ("unknown_round_budget", "excluded_local_games")
    verify_result(result)
    warm = synthesize(tiling, seed_result=result, max_rounds=0, minimize_states=1000)
    assert warm["seed_cores"] == len(result["cores"])
    assert warm["local_calls"] == 0
    verify_result(warm)
    positive = synthesize(BandTiling(4, (0, 1, 2), shared=True), 8, minimize_states=0)
    assert positive["status"] == "candidate"
    verify_result(positive)
    limited = synthesize(tiling, max_states=0, minimize_states=1000)
    assert limited["status"] == "unknown_local_budget"
    with pytest.raises(ValueError, match="minimization state budget"):
        synthesize(tiling, minimize_states=-1)


def test_centered_fork_motifs_under_relabeling():
    examples = [
        (8, [(0, 1, 2), (0, 3, 4), (0, 5, 6), (1, 3, 5), (2, 4, 6)]),
        (12, [(0, 1, 2), (0, 3, 4), (1, 3, 5), (0, 6, 7), (0, 8, 9), (6, 8, 10)]),
    ]
    rng = Random(20260905)
    for size, edges in examples:
        for trial in range(16):
            labels = list(range(size))
            rng.shuffle(labels)
            targets = [sum(1 << labels[v] for v in edge) for edge in edges]
            cores = centered_fork_cores(targets)
            assert cores == [tuple(sorted(targets))]
            game = LocalGame(size, targets, 5_000_000)
            assert not game.safe()
            assert replay_local(size, targets, game.certificate(False), False) > 0
            if size == 8 and trial < 4:
                assert not reference(size, targets)
            for target in targets:
                assert not centered_fork_cores(t for t in targets if t != target)


def test_centered_forks_preserve_controls_and_budget_semantics():
    tiling = BandTiling(4, (0, 1, 2), shared=True)
    result = synthesize(tiling, 8, triple_forks=True, centered_forks=True)
    assert result["status"] == "candidate"
    verify_result(result)
    assert (
        synthesize(tiling, 8, max_states=0, centered_forks=True)["status"] == "unknown_local_budget"
    )
    # This round-4 template survives the old analytic filter.
    tiling = BandTiling(3, (0, 1, 1, 1, 1, 1), phases=(0, 0))
    result = synthesize(tiling, max_rounds=0, triple_forks=True, centered_forks=True)
    verify_result(result)


def test_forcing_rules_against_exact_games():
    examples = [
        [(0, 1), (0, 2, 3), (0, 2, 4)],
        [(0, 1), (2, 3), (4, 5), (0, 2, 4, 6)],
        [(0, 1, 2), (0, 2, 3), (0, 4, 5), (0, 5, 6)],
    ]
    rng = Random(20260906)
    for edges in examples:
        for _ in range(8):
            labels = list(range(8))
            rng.shuffle(labels)
            targets = [sum(1 << labels[v] for v in edge) for edge in edges]
            assert forcing_fork_cores(targets) == [tuple(sorted(targets))]
            assert not reference(8, targets)
    for _ in range(100):
        targets = rng.sample(range(1, 64), rng.randrange(1, 12))
        for core in forcing_fork_cores(targets):
            assert not reference(6, core)
    positive = synthesize(BandTiling(4, (0, 1, 2), shared=True), 8, forcing_forks=True)
    assert positive["status"] == "candidate"
    verify_result(positive)


def test_warm_start_replays_and_preserves_constraints():
    tiling = BandTiling(4, (0, 1, 2), signs=(1, 1))
    seed = synthesize(tiling)
    warm = synthesize(tiling, max_states=0, max_rounds=0, seed_result=seed)
    assert warm["status"] == "excluded_local_games"
    assert warm["seed_cores"] == len(seed["cores"]) > 0
    assert warm["local_calls"] == 0
    verify_result(warm)
    with pytest.raises(ValueError, match="seed template mismatch"):
        synthesize(tiling, k=8, seed_result=seed)
    seed["cores"][0]["attack"] = []
    with pytest.raises(ValueError, match="missing or occupied"):
        synthesize(tiling, seed_result=seed)


def test_structural_explanations_against_unpruned_games():
    from tools.audit_small_cores import explain

    rng = Random(20260907)
    for _ in range(300):
        targets = rng.sample(range(1, 64), rng.randrange(1, 12))
        if explain(targets):
            assert not reference(6, targets)
        for core in forcing_fork_cores(targets, depth=3):
            assert not reference(6, core)


def test_cli_seed_reuse_and_digest_check(tmp_path):
    tiling = BandTiling(4, (0, 1, 2), signs=(1, 1))
    seed = synthesize(tiling)
    parent = tmp_path / "parent.json"
    parent.write_text(json.dumps({"unknown_templates": [
        {"area": 12, "k": 7, "tiling": asdict(tiling)}
    ]}))
    seeds = tmp_path / "seeds"
    seeds.mkdir()
    raw = gzip.compress(json.dumps(seed).encode())
    (seeds / "seed.json.gz").write_bytes(raw)
    key = json.dumps([7, asdict(tiling)], sort_keys=True)
    (seeds / "index.json").write_text(json.dumps({
        key: {"file": "seed.json.gz", "sha256": hashlib.sha256(raw).hexdigest()}
    }))
    script = Path(__file__).resolve().parents[1] / "tools" / "search_blocks.py"
    command = [sys.executable, str(script), "--frontier", str(parent), "--area", "12",
               "--seed-directory", str(seeds), "--max-rounds", "0", "--max-states", "0",
               "--verify", "--forcing-forks"]
    subprocess.run([*command, "--output", str(tmp_path / "ok")],
                   check=True, capture_output=True, timeout=30)
    result = json.loads((tmp_path / "ok" / "results.jsonl").read_text())
    assert result["status"] == "excluded_local_games"
    assert result["seed_cores"] == len(seed["cores"]) > 0
    assert result["local_calls"] == 0
    (seeds / "seed.json.gz").write_bytes(raw + b"corrupted")
    rejected = subprocess.run([*command, "--output", str(tmp_path / "bad")],
                              capture_output=True, timeout=30)
    assert rejected.returncode != 0
    assert b"seed archive digest mismatch" in rejected.stderr


def test_corrupt_certificates_and_claims_are_rejected():
    targets = [3, 5]
    game = LocalGame(4, targets)
    attack = game.certificate(False)
    replay_local(4, targets, attack, False)
    with pytest.raises(ValueError):
        replay_local(4, targets, attack[1:], False)
    with pytest.raises(ValueError):
        replay_local(4, targets, [*attack, attack[0]], False)
    positive = synthesize(BandTiling(4, (0, 1, 2), shared=True), 8)
    positive["status"] = "excluded_pair_constraints"
    with pytest.raises(ValueError, match="not unsatisfiable"):
        verify_result(positive)


def test_batch_resume_preserves_case_indices(tmp_path):
    script = Path(__file__).resolve().parents[1] / "tools" / "search_blocks.py"
    command = [sys.executable, str(script), "--preset", "control", "--output", str(tmp_path)]
    subprocess.run([*command, "--seconds", "0"], check=True, capture_output=True, timeout=30)
    first = json.loads((tmp_path / "summary.json").read_text())
    assert first["processed"] == 0 and not first["completed"]
    subprocess.run(
        [*command, "--seconds", "20", "--resume"], check=True, capture_output=True, timeout=30
    )
    final = json.loads((tmp_path / "summary.json").read_text())
    rows = [json.loads(line) for line in (tmp_path / "results.jsonl").read_text().splitlines()]
    assert final["completed"] and [r["case_index"] for r in rows] == [0, 1, 2]
    assert len(final["segments"]) == 2
    mismatch = subprocess.run(
        [*command, "--resume", "--centered-forks"], capture_output=True, timeout=30
    )
    assert mismatch.returncode != 0
    assert b"same family" in mismatch.stderr


def test_verifier_rejects_changed_rule_flags(tmp_path):
    tools = Path(__file__).resolve().parents[1] / "tools"
    subprocess.run(
        [
            sys.executable,
            str(tools / "search_blocks.py"),
            "--preset",
            "control",
            "--output",
            str(tmp_path),
            "--centered-forks",
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    summary_path = tmp_path / "summary.json"
    summary = json.loads(summary_path.read_text())
    summary["centered_forks"] = False
    summary_path.write_text(json.dumps(summary))
    checked = subprocess.run(
        [sys.executable, str(tools / "verify_blocks.py"), str(tmp_path)],
        capture_output=True,
        timeout=30,
    )
    assert checked.returncode != 0
    assert b"rule flags" in checked.stderr


def test_frontier_shards_are_disjoint_complete_and_checked(tmp_path):
    tools = Path(__file__).resolve().parents[1] / "tools"
    cases = [
        {"area": 12, "k": 7, "tiling": asdict(BandTiling(4, (0, 1, 2), phases=(0, p)))}
        for p in range(4)
    ]
    parent = tmp_path / "parent.json"
    parent.write_text(json.dumps({"unknown_templates": cases}))
    cases = json.loads(parent.read_text())["unknown_templates"]
    observed = []
    for index in range(2):
        output = tmp_path / str(index)
        subprocess.run(
            [
                sys.executable,
                str(tools / "search_blocks.py"),
                "--frontier",
                str(parent),
                "--area",
                "12",
                "--shard-index",
                str(index),
                "--shard-count",
                "2",
                "--output",
                str(output),
                "--max-rounds",
                "0",
                "--centered-forks",
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
        summary = json.loads((output / "summary.json").read_text())
        assert summary["frontier"]["cases"] == cases[index::2]
        observed.extend(summary["frontier"]["cases"])
        checked = [
            sys.executable,
            str(tools / "verify_blocks.py"),
            str(output),
            "--parent",
            str(parent),
        ]
        subprocess.run(checked, check=True, capture_output=True, timeout=30)
        summary["frontier"]["partition"]["index"] = 1 - index
        (output / "summary.json").write_text(json.dumps(summary))
        assert subprocess.run(checked, capture_output=True, timeout=30).returncode != 0
    assert sorted(json.dumps(c, sort_keys=True) for c in observed) == sorted(
        json.dumps(c, sort_keys=True) for c in cases
    )
