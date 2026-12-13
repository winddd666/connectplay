"""Differential and adversarial checks for conversion of existing winning DAGs."""

import copy
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
from itertools import combinations
from pathlib import Path
from random import Random

import pytest

pytest.importorskip("z3")

from connectplay import potential_compression
from connectplay.block_residual import FORMAT as SOURCE_FORMAT
from connectplay.block_search import LocalGame
from connectplay.potential_compression import compress_residual_certificate, json_digest
from connectplay.wide_residual import replay_wide_residual


@pytest.fixture(scope="module")
def old_native(tmp_path_factory):
    compiler = shutil.which("g++")
    if not compiler:
        pytest.skip("old residual input generation requires g++")
    directory = tmp_path_factory.mktemp("old-residual-input", numbered=False)
    source = Path(__file__).resolve().parents[1] / "tools/local_game_residual.cpp"
    binary = directory / "old-residual"
    subprocess.run([compiler, "-O2", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                    str(source), "-o", str(binary)], check=True, capture_output=True, timeout=60)
    return binary


def proofs(binary, cases):
    request = "".join(" ".join(map(str, [size, 1_000_000, 2, len(targets), *targets])) + "\n"
                      for size, targets in cases)
    result = subprocess.run([str(binary)], input=request, text=True, capture_output=True,
                            check=True, timeout=60)
    assert not result.stderr
    answers = [json.loads(row) for row in result.stdout.splitlines()]
    assert len(answers) == len(cases)
    return [(answer, {"format": SOURCE_FORMAT, "size": size, "targets": targets,
                     "defender": answer["status"] == "safe",
                     "choices": answer["residual_choices"]})
            for (size, targets), answer in zip(cases, answers, strict=True)]


def one(binary, size, targets):
    return proofs(binary, [(size, targets)])[0]


def check_conversion(size, targets, answer, source):
    before = copy.deepcopy(source)
    output, report = compress_residual_certificate(
        size, targets, source, expected_states=answer["certificate_states"])
    assert source == before
    assert report["game_search_calls"] == 0
    assert report["source_certificate_sha256"] == json_digest(source)
    assert report["source_targets_sha256"] == json_digest(targets)
    assert report["output_certificate_sha256"] == json_digest(output)
    source_rows = {(row[0], tuple(row[1]), row[2]) for row in source["choices"]}
    assert {(row[0], tuple(row[1]), row[2]) for row in output["choices"]} <= source_rows
    assert replay_wide_residual(size, targets, output, True) == report["checked_states"]
    assert report["checked_states"] <= report["source_checked_states"]
    return output, report


def test_all_four_cell_families_convert_safe_dags_and_reject_attacks(old_native):
    cases = [(4, [edge for edge in range(1, 16) if subset >> (edge - 1) & 1])
             for subset in range(1 << 15)]
    for (size, targets), (answer, source) in zip(cases, proofs(old_native, cases), strict=True):
        expected = LocalGame(size, targets).safe()
        assert expected == source["defender"]
        if expected:
            check_conversion(size, targets, answer, source)
        else:
            with pytest.raises(ValueError, match="defense certificate"):
                compress_residual_certificate(size, targets, source)


def test_random_six_and_eight_cell_existing_proofs(old_native):
    rng = Random(202609061917)
    cases = []
    for size in (6, 8):
        pool = [sum(1 << vertex for vertex in edge)
                for length in (2, 3, 4) for edge in combinations(range(size), length)]
        for _ in range(48):
            cases.append((size, rng.sample(pool, rng.randint(1, 12))))
    for (size, targets), (answer, source) in zip(cases, proofs(old_native, cases), strict=True):
        expected = LocalGame(size, targets, max_states=1_000_000).safe()
        assert expected == source["defender"]
        if expected:
            check_conversion(size, targets, answer, source)


def test_root_potential_leaf_discards_only_after_full_source_validation(old_native):
    answer, source = one(old_native, 8, [255])
    output, report = check_conversion(8, [255], answer, source)
    assert output["choices"] == [] and report["checked_states"] == 1
    assert report["potential_leaves"] == 1 and report["source_checked_states"] > 1
    # Even a row beyond the new root cut must belong to a valid original DAG.
    missing = copy.deepcopy(source)
    missing["choices"].pop()
    with pytest.raises(ValueError, match="missing residual"):
        compress_residual_certificate(8, [255], missing)


def test_strict_equality_and_neutral_opponent_branches_are_preserved(old_native):
    answer, source = one(old_native, 6, [3, 12, 48])
    output, report = check_conversion(6, [3, 12, 48], answer, source)
    # Maker Phi+max incidence is exactly one, so the root cannot be pruned.
    assert output["choices"] and report["checked_states"] > 1
    targets = [3, 12, 48, 192]
    answer, source = one(old_native, 10, targets)
    output, report = check_conversion(10, targets, answer, source)
    neutral = next(row for row in output["choices"] if row[0] == 9 and row[1] == targets)
    assert report["enumerated_neutral_moves"] > 0
    # Breaker Phi is exactly one after Maker's neutral move; it needs a reply.
    missing = copy.deepcopy(output)
    missing["choices"].remove(neutral)
    with pytest.raises(ValueError, match="missing residual"):
        replay_wide_residual(10, targets, missing, True)


def test_high_source_bit_and_many_neutral_cells(old_native):
    for targets in ([3, 3 << 30], [(1 << 32) - 1], [5, 5 << 28, 10 << 28]):
        answer, source = one(old_native, 32, targets)
        assert source["defender"]
        check_conversion(32, targets, answer, source)


@pytest.mark.parametrize("field,value", [("defender", False), ("size", 8), ("targets", [1]),
                                         ("format", "different-format")])
def test_source_identity_tampering_rejected(old_native, field, value):
    _, source = one(old_native, 6, [3, 12, 48])
    source[field] = value
    with pytest.raises(ValueError):
        compress_residual_certificate(6, [3, 12, 48], source)


def test_source_choice_tampering_and_bound_state_count_rejected(old_native):
    answer, source = one(old_native, 6, [3, 12, 48])
    for change in ("missing", "duplicate", "bad_move", "bad_edges"):
        altered = copy.deepcopy(source)
        if change == "missing":
            altered["choices"].pop()
        elif change == "duplicate":
            altered["choices"].append(altered["choices"][0])
        elif change == "bad_move":
            altered["choices"][0][2] = 32
        else:
            altered["choices"][0][1].append(altered["choices"][0][1][0])
        with pytest.raises(ValueError):
            compress_residual_certificate(6, [3, 12, 48], altered)
    with pytest.raises(ValueError, match="count differs"):
        compress_residual_certificate(6, [3, 12, 48], source,
                                      expected_states=answer["certificate_states"] + 1)


def test_independent_output_checker_catches_converter_overpruning(old_native, monkeypatch):
    _, source = one(old_native, 6, [3, 12, 48])
    monkeypatch.setattr(potential_compression, "potential_safe", lambda *_: True)
    with pytest.raises(ValueError, match="missing residual"):
        compress_residual_certificate(6, [3, 12, 48], source)


def test_conversion_does_not_call_any_game_search(old_native, monkeypatch):
    _, source = one(old_native, 6, [3, 12, 48])

    def forbidden(*_args, **_kwargs):
        raise AssertionError("conversion attempted to solve a game")

    monkeypatch.setattr(LocalGame, "safe", forbidden)
    output, report = compress_residual_certificate(6, [3, 12, 48], source)
    assert output["choices"] and report["output_independently_replayed"]


def test_cli_binds_source_bytes_and_preserves_original(old_native, tmp_path):
    answer, source = one(old_native, 6, [3, 12, 48])
    original = tmp_path / "source.json.gz"
    with gzip.open(original, "wt") as stream:
        json.dump({"certificate": {"defense": source}}, stream)
    raw = original.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    script = Path(__file__).resolve().parents[1] / "tools/compress_residual_potential.py"
    output = tmp_path / "compressed"
    command = [sys.executable, str(script), str(original), str(output), "--input-sha256", sha,
               "--selector", '["certificate","defense"]',
               "--expected-states", str(answer["certificate_states"])]
    subprocess.run(command, capture_output=True, text=True, check=True, timeout=20)
    assert original.read_bytes() == raw
    report = json.loads((output / "result.json").read_text())
    assert report["verified"] and report["source_file_sha256"] == sha
    assert report["source_certificate_sha256"] == json_digest(source)
    raw_output = (output / "certificate.json.gz").read_bytes()
    assert hashlib.sha256(raw_output).hexdigest() == report["output_file_sha256"]
    proof = json.loads(gzip.decompress(raw_output))
    assert replay_wide_residual(6, [3, 12, 48], proof, True) == report["checked_states"]
    changed = command.copy()
    changed[3] = str(tmp_path / "rejected")
    changed[5] = "0" * 64
    result = subprocess.run(changed, capture_output=True, text=True, check=False, timeout=20)
    assert result.returncode and "SHA-256" in result.stderr
    assert not (tmp_path / "rejected").exists()
