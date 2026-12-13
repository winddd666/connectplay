"""Proof replay reuse requires complete, type-preserving payload equality."""

from copy import deepcopy

import pytest

from connectplay.block_proof_cache import ProofReplayCache


def test_full_payload_reuse_and_changed_identity():
    cache = ProofReplayCache()
    calls = []

    def verifier(*args):
        calls.append(args)
        return 17

    cert = {"format": "test", "choices": [[0, 0, 1]], "nested": {"b": 2, "a": 1}}
    assert cache.replay(4, [3], cert, True, verifier) == 17
    other = {"nested": {"a": 1, "b": 2}, "choices": [[0, 0, 1]], "format": "test"}
    assert cache.replay(4, [3], other, True, verifier) == 17
    assert len(calls) == 1
    changed = deepcopy(cert)
    changed["choices"][0][2] = 2
    for size, targets, proof, side in ((6, [3], cert, True), (4, [5], cert, True),
                                       (4, [3], cert, False), (4, [3], changed, True)):
        cache.replay(size, targets, proof, side, verifier)
    assert len(calls) == 5
    assert cache.stats["hits"] == 1


def test_cache_does_not_confuse_scalar_or_container_types():
    cache = ProofReplayCache()
    calls = []

    def verifier(*args):
        calls.append(args)
        return 3

    for size, targets, cert, defender in (
            (4, [3], [[0, 0, 1]], True), (4.0, [3], [[0, 0, 1]], True),
            (4, [3], [[0, 0, True]], True), (4, [3], ((0, 0, 1),), True),
            (4, (3,), [[0, 0, 1]], True), (4, [3], [[0, 0, 1]], 1)):
        cache.replay(size, targets, cert, defender, verifier)
    assert len(calls) == 6
    assert cache.stats["hits"] == 0


def test_failed_verifications_are_never_cached():
    cache = ProofReplayCache()
    calls = []

    def failing(*args):
        calls.append(args)
        raise ValueError("bad proof")

    for _ in range(2):
        with pytest.raises(ValueError, match="bad proof"):
            cache.replay(4, [3], [], True, failing)
    assert len(calls) == 2
    assert cache.stats["entries"] == 0


def test_lru_and_byte_budget_evict_or_bypass_without_skipping_verifier():
    cache = ProofReplayCache(max_entries=2, max_bytes=2048)
    calls = []

    def verifier(*args):
        calls.append(args)
        return 1

    for target in (3, 5, 3, 6):
        cache.replay(4, [target], [], True, verifier)
    assert cache.stats["evictions"] == 1
    assert len(calls) == 3
    cache.replay(4, [5], [], True, verifier)
    assert len(calls) == 4
    large = {"payload": "x" * 3000}
    for _ in range(2):
        cache.replay(4, [3], large, True, verifier)
    assert len(calls) == 6
    assert cache.stats["bypasses"] == 2
    assert cache.stats["charged_bytes"] <= 2048
    assert cache.stats["entries"] <= 2
