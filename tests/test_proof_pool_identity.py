import io
import json
import random

import pytest

from connectplay.proof_pool_identity import (
    JsonStream,
    containment_frontier,
    match_certificate_identity,
    match_completed_replay,
)


def test_stream_all_chunk_boundaries_and_exact_resumption():
    value = {
        "schema": "x",
        "size": 24,
        "certificates": [
            {"nested": [[], {}, [100002, -13, 1.25e12, True, None]], "escaped": 'a"b\\c\n'},
            {"targets": [3, 12], "proof": {"0,0": [3, 9]}},
            {"value": "\u2603", "empty": ""},
        ],
        "source": {"name": "\u00df", "values": [33, 11]},
    }
    encoded = json.dumps(value, ensure_ascii=True, separators=(",", ":"))
    for chunk in range(1, 45):
        metadata = {}
        rows = list(
            JsonStream(io.StringIO(encoded), chunk_size=chunk).object_array(metadata=metadata)
        )
        assert [r[1] for r in rows] == value["certificates"]
        assert metadata == {k: v for k, v in value.items() if k != "certificates"}
        for ordinal, (_, _, offset) in enumerate(rows):
            prefix = {k: value[k] for k in ("schema", "size")}
            scanner = JsonStream(io.StringIO(encoded[offset:]), offset=offset, chunk_size=chunk)
            resumed = list(scanner.object_array(resume_count=ordinal + 1, metadata=prefix))
            assert resumed == rows[ordinal + 1 :]
            assert prefix == metadata


@pytest.mark.parametrize(
    "text",
    [
        "{}",
        '{"certificates":[]}',
        '{"certificates":[],"a":1}',
        '{"a":[1,2],"certificates":[]}',
    ],
)
def test_empty_array_and_missing(text):
    scanner, metadata = JsonStream(io.StringIO(text), chunk_size=1), {}
    if text == "{}":
        with pytest.raises(ValueError):
            list(scanner.object_array(metadata=metadata))
    else:
        assert list(scanner.object_array(metadata=metadata)) == []
        assert metadata == {k: v for k, v in json.loads(text).items() if k != "certificates"}


@pytest.mark.parametrize(
    "text",
    [
        '{"certificates":[1,]}',
        '{"certificates":[1 2]}',
        '{"certificates":[1]}x',
        '{"certificates":[1],"certificates":[]}',
        '{"certificates":[NaN]}',
        '{"certificates":[Infinity]}',
        '{"certificates":[1x]}',
        '{"a":1,"a":2,"certificates":[]}',
        '{"certificates":["unterminated]}',
        '{"certificates":[{"x":1}',
        '{"certificates":[1],}',
    ],
)
def test_malformed_and_duplicate_sources_rejected(text):
    for chunk in (1, 7, 100):
        with pytest.raises(ValueError):
            list(JsonStream(io.StringIO(text), chunk_size=chunk).object_array())


def test_every_truncated_prefix_rejected():
    text = '{"header":[1,2],"certificates":[{"a":[1,2]},3],"tail":true}'
    for end in range(len(text)):
        with pytest.raises(ValueError):
            list(JsonStream(io.StringIO(text[:end]), chunk_size=3).object_array())


def test_resume_does_not_accept_trailing_comma():
    with pytest.raises(ValueError):
        list(JsonStream(io.StringIO(",]}")).object_array(resume_count=1))


def test_containment_uses_actual_sets_not_capacity_or_folded_support():
    # All three first sets have two actual lines. Neither equal capacities nor
    # the same periodically folded support can justify containment.
    signatures = [0b0011, 0b0101, 0b1010, 0b0011, 0b1110, 0]
    kept, witnesses = containment_frontier(signatures)
    assert set(kept) == {0, 1, 4}
    assert (
        next(r for r in witnesses if r["removed_policy_index"] == 3)["reason"]
        == "identical_true_line_set"
    )
    for row in witnesses:
        weak = signatures[row["removed_policy_index"]]
        strong = signatures[row["retained_policy_index"]]
        assert weak & strong == weak
        assert int(row["additional_true_line_signature"], 16) == strong ^ weak


def test_containment_random_against_direct_sets():
    rng = random.Random(991)
    for _ in range(300):
        signatures = [rng.randrange(1 << 14) for _ in range(rng.randrange(1, 120))]
        kept, witnesses = containment_frontier(signatures)
        expected = {
            i
            for i, s in enumerate(signatures)
            if not any(
                j != i and s & t == s and (s != t or j < i) for j, t in enumerate(signatures)
            )
        }
        assert set(kept) == expected
        assert {r["removed_policy_index"] for r in witnesses} == set(
            range(len(signatures))
        ) - expected
        for row in witnesses:
            assert row["retained_policy_index"] in kept
            weak = signatures[row["removed_policy_index"]]
            strong = signatures[row["retained_policy_index"]]
            assert weak & strong == weak


@pytest.mark.parametrize("values", [[True], [-1], [1.5]])
def test_invalid_physical_set(values):
    with pytest.raises(ValueError):
        containment_frontier(values)


def test_source_identity_and_complete_replay_matching_rejects_tampering():
    identity = {
        "ordinary_full_pool_sha256": "b" * 64,
        "pool_index": 7,
        "size": 24,
        "targets": [3, 12],
        "original_targets": [12, 3],
        "checked_states": 19,
        "certificate_semantic_sha256": "a" * 64,
    }
    report = {
        "verified": True,
        "status": "independently_replayed_safe",
        "targets": [12, 3],
        "checked_states": 19,
    }
    match_certificate_identity(identity, "b" * 64, 7, [12, 3])
    match_completed_replay(identity, report)
    for key, value in [
        ("ordinary_full_pool_sha256", "c" * 64),
        ("pool_index", 8),
        ("targets", [3, 24]),
        ("original_targets", [3]),
        ("certificate_semantic_sha256", "broken"),
        ("checked_states", True),
    ]:
        with pytest.raises(ValueError):
            match_certificate_identity({**identity, key: value}, "b" * 64, 7, [3, 12])
    for key, value in [
        ("verified", False),
        ("verified", 1),
        ("status", "unknown"),
        ("status", "unsafe"),
        ("targets", [3]),
        ("checked_states", 20),
    ]:
        with pytest.raises(ValueError):
            match_completed_replay(identity, {**report, key: value})
