"""Cache-specific proof and native controls; no exhaustive solver retesting."""

import copy
import gzip
import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

from connectplay.positive_cache import (
    build_positive_cache,
    check_native_cache,
    validate_entries,
    write_native_cache,
)
from connectplay.wide_residual import FORMAT, replay_wide_residual
from tools import prepare_positive_cache

PROJECT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def native(tmp_path_factory):
    root = tmp_path_factory.mktemp("positive-cache-native")
    paths = {}
    for label, name in (("base", "local_game_wide_residual.cpp"),
                        ("cache", "local_game_positive_cache.cpp")):
        path = root / label
        subprocess.run(["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(PROJECT / "tools" / name), "-o", str(path)],
                       timeout=60, check=True, capture_output=True)
        paths[label] = path
    return paths


def run(binary, size, targets, cache=None, budget=10_000, flag=2):
    env = {k: v for k, v in os.environ.items() if k != "CONNECTPLAY_POSITIVE_CACHE_PATH"}
    if cache is not None:
        env["CONNECTPLAY_POSITIVE_CACHE_PATH"] = str(cache)
    request = " ".join(map(str, (size, budget, flag, len(targets), *targets))) + "\n"
    return subprocess.run([str(binary)], input=request, text=True, capture_output=True,
                          env=env, timeout=15)


def proof_of(result, size, targets):
    assert result.returncode == 0, result.stderr
    raw = json.loads(result.stdout)
    assert raw["status"] in ("safe", "unsafe")
    proof = {"format": FORMAT, "size": size, "targets": list(targets),
             "defender": raw["status"] == "safe", "choices": raw["residual_choices"]}
    replay_wide_residual(size, targets, proof, proof["defender"])
    return raw, proof


@pytest.fixture(scope="module")
def source(native):
    # Four fixed disjoint pairs plus two neutral cells. It is safe by the
    # pairing strategy, but several states fail the strict potential bound.
    targets = [3, 12, 48, 192]
    raw, proof = proof_of(run(native["base"], 10, targets), 10, targets)
    assert raw["status"] == "safe" and proof["choices"]
    return targets, proof


def test_cache_is_full_source_proof_backed(source, tmp_path):
    _, proof = source
    cache = build_positive_cache([proof])
    assert cache["statistics"]["rows"] == len(proof["choices"])
    assert all(row[0] % 2 == 1 for row in cache["entries"])
    path = tmp_path / "cache.txt"
    write_native_cache(path, cache["entries"])
    assert check_native_cache(path, cache["entries"])
    corrupted = copy.deepcopy(proof)
    forced = next(row for row in corrupted["choices"] if row[1][0] == 1)
    forced[2] = 1  # legal, but ignores the single-cell Maker threat
    with pytest.raises(ValueError):
        build_positive_cache([corrupted])


def test_alternative_proven_replies_keep_their_sources(source):
    _, first = source
    second = copy.deepcopy(first)
    row = next(row for row in second["choices"] if row[:2] == [9, [3, 12, 48, 192]])
    assert row[2] in (0, 1)
    row[2] = 1 - row[2]  # exact incidence twins, with identical successor
    cache = build_positive_cache([first, second])
    assert cache["statistics"]["states_with_alternative_proven_replies"] == 1
    index = next(i for i, item in enumerate(cache["entries"])
                 if item[:2] == [9, [3, 12, 48, 192]])
    assert cache["entries"][index][2] == 0
    assert cache["origins"][index] == [[0, [0]], [1, [1]]]


@pytest.mark.parametrize("entries", [
    [[8, [3, 12], 0]],       # wrong player
    [[7, [6, 24], 1]],       # labels are not dense
    [[7, [3, 7], 0]],        # non-minimal family
    [[3, [3, 5], -1]],       # no neutral cell
    [[3, [3, 5], 2], [3, [3, 5], 2]],  # duplicate identity
])
def test_invalid_cache_rows_rejected_in_python_and_native(entries, native, tmp_path):
    with pytest.raises(ValueError):
        validate_entries(entries)
    path = tmp_path / "bad.txt"
    path.write_text("CONNECTPLAY_POSITIVE_CACHE_V1\n" + str(len(entries)) + "\n" + "".join(
        " ".join(map(str, (count, len(edges), move, *edges))) + "\n"
        for count, edges, move in entries))
    result = run(native["cache"], 4, [3], path)
    assert result.returncode != 0 and not result.stdout


def test_native_hit_expands_an_ordinary_independently_replayed_proof(source, native, tmp_path):
    targets, proof = source
    path = tmp_path / "safe.txt"
    write_native_cache(path, build_positive_cache([proof])["entries"])
    raw, rebuilt = proof_of(run(native["cache"], 10, targets, path), 10, targets)
    baseline, _ = proof_of(run(native["base"], 10, targets), 10, targets)
    assert raw["status"] == "safe" and raw["positive_cache_hits"] > 0
    assert raw["visited"] < baseline["visited"]
    assert rebuilt["choices"] and "cache" not in json.dumps(rebuilt)
    # Hints cannot obtain even a native unexpanded safe-only result.
    assert run(native["cache"], 10, targets, path, flag=0).returncode != 0


def test_exact_empty_count_is_not_dropped(source, native, tmp_path):
    targets, proof = source
    count, edges, move = next(row for row in proof["choices"] if row[0] == 9)
    path = tmp_path / "different-neutral-count.txt"
    # Same dense edges and same parity, but two extra neutral cells. This row
    # cannot be encountered anywhere in the ten-cell test game.
    write_native_cache(path, [[count + 2, edges, move]])
    raw, _ = proof_of(run(native["cache"], 10, targets, path), 10, targets)
    assert raw["positive_cache_hits"] == 0


def test_syntactically_valid_fake_safe_hint_never_passes_proof(source, native, tmp_path):
    targets, proof = source
    count, edges, _ = next(row for row in proof["choices"] if row[1][0] == 1)
    path = tmp_path / "fake-safe.txt"
    write_native_cache(path, [[count, edges, 1]])
    result = run(native["cache"], 10, targets, path)
    if result.returncode == 0:
        raw = json.loads(result.stdout)
        if raw["status"] == "safe":
            fake = {"format": FORMAT, "size": 10, "targets": targets,
                    "defender": True, "choices": raw["residual_choices"]}
            with pytest.raises(ValueError):
                replay_wide_residual(10, targets, fake, True)
        else:
            assert raw["status"] == "unknown"
    else:
        assert not result.stdout  # failed before any safe/unsafe claim


def test_no_cache_agrees_with_original_and_budget_failure_stays_unknown(native):
    for size, targets in ((4, [3, 5, 6]), (6, [3, 12, 48]),
                          (8, [3, 5, 9, 17, 33, 65, 129])):
        base, _ = proof_of(run(native["base"], size, targets), size, targets)
        cached, _ = proof_of(run(native["cache"], size, targets), size, targets)
        for key, value in base.items():
            assert cached[key] == value
    raw = json.loads(run(native["cache"], 10, [3, 12, 48, 192], budget=0).stdout)
    assert raw["status"] == "unknown"
    assert not raw["search_completed"] and raw["search_visited_before_certificate"] == 1


@pytest.mark.parametrize("changed", ["certificate", "verification"])
def test_source_or_verification_change_prevents_cache_release(
    source, tmp_path, monkeypatch, changed,
):
    _, proof = source
    certificate = tmp_path / "source.json.gz"
    certificate.write_bytes(gzip.compress(json.dumps(proof).encode(), mtime=0))
    sha = hashlib.sha256(certificate.read_bytes()).hexdigest()
    verification = tmp_path / "verified.json"
    verification.write_text(json.dumps({"verified": True, "output_file_sha256": sha}))
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"sources": [{
        "id": "small-real-proof", "certificate": certificate.name,
        "certificate_sha256": sha, "verification": verification.name,
        "verification_sha256": hashlib.sha256(verification.read_bytes()).hexdigest(),
    }]}))
    output = tmp_path / "output"
    original_builder = prepare_positive_cache.build_positive_cache

    def mutate_after_source_replay(*args, **kwargs):
        result = original_builder(*args, **kwargs)
        path = certificate if changed == "certificate" else verification
        with path.open("ab") as stream:
            stream.write(b"\n")
        return result

    monkeypatch.setattr(prepare_positive_cache, "build_positive_cache", mutate_after_source_replay)
    monkeypatch.setattr(prepare_positive_cache.resource, "setrlimit", lambda *_: None)
    monkeypatch.setattr("sys.argv", ["prepare_positive_cache", str(manifest), str(output)])
    with pytest.raises(ValueError, match="positive source changed"):
        prepare_positive_cache.main()
    assert not (output / "result.json").exists()
    assert json.loads((output / "failure.json").read_text())["verified"] is False
