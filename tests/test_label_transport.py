"""Independent game truth, complete move transport and physical-score controls."""

import copy
import gzip
import json
import subprocess
import sys
from itertools import combinations
from pathlib import Path
from random import Random

import pytest

from connectplay.block_search import LocalGame, replay_local
from connectplay.label_transport import (
    D4,
    compose,
    d4_mapping,
    inverse,
    line_catalog,
    make_transport,
    map_targets,
    permutation,
    protected_lines,
    score,
    semantic_sha256,
    verify_transport,
    verify_transport_identity,
)


def source_proof(size, targets):
    game = LocalGame(size, targets)
    assert game.safe()
    rows = game.certificate(True)
    states = replay_local(size, targets, rows, True)
    return {"targets": targets, "defense": rows, "checked_states": states}


def permute_labelled_proof(size, rows, mapping):
    def image(mask):
        return sum(1 << mapping[i] for i in range(size) if mask & (1 << i))

    return [[image(black), image(white), mapping[move]] for black, white, move in rows]


def test_all_four_cell_target_families_preserve_exact_game_truth_and_safe_proofs():
    maps = ((1, 2, 3, 0), (3, 2, 1, 0), (1, 0, 2, 3))
    for subset in range(1 << 15):
        targets = [t for t in range(1, 16) if subset >> (t - 1) & 1]
        game = LocalGame(4, targets)
        safe = game.safe()
        source = source_proof(4, targets) if safe else None
        for mapping in maps:
            transported = list(map_targets(4, targets, mapping))
            assert LocalGame(4, transported).safe() is safe
            if safe:
                record = make_transport(4, source, mapping)
                assert verify_transport(4, transported, record, source)["verified"]
                explicit = permute_labelled_proof(4, source["defense"], mapping)
                assert replay_local(4, transported, explicit, True) == source["checked_states"]


def test_random_six_eight_full_reply_transport_and_real_neutral_labels():
    rng = Random(202609062119)
    for size in (6, 8):
        pool = [
            sum(1 << i for i in cells)
            for length in (2, 3, 4)
            for cells in combinations(range(size), length)
        ]
        for _ in range(48):
            targets = rng.sample(pool, rng.randint(1, 12))
            mapping = list(range(size))
            rng.shuffle(mapping)
            moved = list(map_targets(size, targets, mapping))
            safe = LocalGame(size, targets).safe()
            assert LocalGame(size, moved).safe() is safe
            if safe:
                source = source_proof(size, targets)
                record = make_transport(size, source, mapping)
                assert verify_transport(size, moved, record, source)["verified"]
                assert (
                    replay_local(
                        size, moved, permute_labelled_proof(size, source["defense"], mapping), True
                    )
                    == source["checked_states"]
                )
    # A nonpairing six-cell game plus two actual neutral cells: move an active
    # old label onto a previously neutral new label and transport every reply.
    targets = [14, 19, 35, 42, 51, 52]
    source = source_proof(8, targets)
    mapping = (7, 6, 2, 3, 4, 5, 1, 0)
    moved = list(map_targets(8, targets, mapping))
    record = make_transport(8, source, mapping)
    assert verify_transport(8, moved, record, source)["verified"]
    assert (
        replay_local(8, moved, permute_labelled_proof(8, source["defense"], mapping), True)
        == source["checked_states"]
    )


def test_bijection_and_exact_inverse_composition_include_high_bit_63():
    mapping = tuple((i + 17) % 64 for i in range(64))
    targets = [1 | (1 << 63), (1 << 62) | (1 << 5)]
    image = map_targets(64, targets, mapping)
    assert set(map_targets(64, image, inverse(mapping))) == set(targets)
    assert compose(mapping, inverse(mapping)) == tuple(range(64))
    for size, values in (
        (4, [0, 1, 2]),
        (4, [0, 1, 1, 3]),
        (4, [0, 1, 2, True]),
        (4, [-1, 1, 2, 3]),
        (4, [0, 1, 2, 4]),
        (True, [0, 1]),
        (3, [0, 1, 2]),
        (66, list(range(66))),
    ):
        with pytest.raises(ValueError):
            permutation(size, values)


def test_identity_validation_is_not_safety_and_forged_unsafe_source_rejected():
    source = {"targets": [3, 5, 6], "defense": [], "checked_states": 1}
    assert not LocalGame(4, source["targets"]).safe()
    record = make_transport(4, source, [1, 2, 3, 0])
    identity = verify_transport_identity(4, record["targets"], record, source)
    assert identity["source_safety_replay_required"] and "verified" not in identity
    with pytest.raises(ValueError):
        verify_transport(4, record["targets"], record, source)


def test_reject_changed_source_targets_choices_count_mapping_side_and_omissions():
    source = source_proof(4, [3, 12])
    record = make_transport(4, source, [2, 1, 3, 0])
    assert verify_transport(4, record["targets"], record, source)["verified"]
    for key, value in (
        ("size", True),
        ("size", 6),
        ("defender", False),
        ("source_certificate_sha256", "0" * 64),
        ("source_targets", [3]),
        ("targets", record["targets"][:-1]),
        ("permutation", [2, 1, 3, 3]),
        ("permutation", [0, 1, 2, 3]),
    ):
        bad = {**record, key: value}
        with pytest.raises(ValueError):
            verify_transport(4, record["targets"], bad, source)
    with pytest.raises(ValueError):
        verify_transport(4, record["targets"] + [1], record, source)
    for field in ("targets", "defense", "checked_states"):
        bad = copy.deepcopy(source)
        bad[field] = 0 if field == "checked_states" else bad[field][:-1]
        with pytest.raises(ValueError):
            verify_transport(4, record["targets"], record, bad)
    bad = copy.deepcopy(source)
    bad["defense"] = bad["defense"][:-1]
    # Even rebinding the changed complete certificate does not hide a missing
    # opponent branch from the full source replay.
    forged = make_transport(4, bad, record["permutation"])
    with pytest.raises(ValueError):
        verify_transport(4, forged["targets"], forged, bad)
    assert semantic_sha256(source) == record["source_certificate_sha256"]


def test_d4_maps_check_actual_coordinates_and_capacity_preserving_motion():
    cells = [(x + y, y) for y in range(3) for x in range(4)]
    cells += [(x + 4, y) for x, y in cells]
    targets = [3, 273, 61440, 65776]
    original = protected_lines(cells, targets)
    for matrix in D4:
        a, b, c, d = matrix
        moved = [(a * x + b * y - 13, c * x + d * y + 17) for x, y in cells]
        moved.reverse()  # Different destination labels must be recovered.
        witness = d4_mapping(cells, moved, matrix)
        assert witness is not None
        assert witness["permutation"] == list(reversed(range(24)))
        transported = map_targets(24, targets, witness["permutation"])
        assert len(protected_lines(moved, transported)) == len(original)
        broken = list(moved)
        broken[0] = (123, 456)
        assert d4_mapping(cells, broken, matrix) is None
    with pytest.raises(ValueError):
        d4_mapping(cells, cells, (1, 1, 0, 1))


def test_real_lines_interval_scoring_matches_independent_full_coordinate_box():
    rng = Random(202609062120)
    for _ in range(48):
        cells = rng.sample([(x, y) for x in range(-2, 5) for y in range(-3, 4)], 8)
        targets = rng.sample([sum(1 << i for i in pair) for pair in combinations(range(8), 2)], 6)
        targets += [7, 15]
        actual = protected_lines(cells, targets)
        box = {
            (x, y, direction)
            for x, y, direction, mask in line_catalog(cells)
            if any(t & mask == t for t in targets)
        }
        assert actual == box
        weights = [rng.randrange(2) for _ in range(24)]
        result = score(cells, targets, (3, 2), weights)
        assert result["weighted_score"] == sum(
            weights[4 * ((y % 2) * 3 + x % 3) + d] for x, y, d in box
        )
    # Six distinct starts fold onto the same periodic line. They still count 6.
    result = score([(0, 0), (1, 0)], [3], (1, 1), [1, 0, 0, 0])
    assert result["capacity"] == result["weighted_score"] == 6
    assert not protected_lines([(0, 0), (7, 0)], [3])
    assert not protected_lines([(0, 0), (1, 2)], [3])
    with pytest.raises(ValueError):
        score([(0, 0), (1, 0)], [3], (1, 1), [True, 0, 0, 0])


def test_actual_three_releases_against_frozen_g0_weight_control():
    root = Path(__file__).resolve().parents[1]
    prepared = json.loads(
        (root / "certificates/defense-label-transport-v1/prepared/prepared.json").read_text()
    )
    expected = ([14, 15, 14], [24, 22, 23])
    for kind, occurrence in enumerate(prepared["g0_occurrence_indices"]):
        block = prepared["blocks"][occurrence]
        assert [
            score(block["cells"], p["targets"], prepared["period"], prepared["weights"])[
                "weighted_score"
            ]
            for p in prepared["policies"]
        ] == expected[kind]


def test_physical_transport_cli_full_composed_proof_and_tampered_geometry(tmp_path):
    import hashlib

    project = Path(__file__).resolve().parents[1]
    prepared = json.loads(
        (project / "certificates/defense-label-transport-v1/prepared/prepared.json").read_text()
    )
    catalog = json.loads(
        (
            project / "certificates/defense-label-transport-v1/prepared/inputs/catalog.json"
        ).read_text()
    )
    original_block = catalog["physical_occurrences"][0]
    child = source_proof(2, [3])
    source = {
        "targets": [3 << (2 * i) for i in range(12)],
        "components": [{"cells": [2 * i, 2 * i + 1], "certificate": child} for i in range(12)],
        "checked_states": 12 * child["checked_states"],
    }
    pool = {
        "size": 24,
        "certificates": [source],
        "source_result_sha256": "1" * 64,
        "source_verification_sha256": "2" * 64,
    }
    pool_path = tmp_path / "source.json.gz"
    pool_path.write_bytes(gzip.compress(json.dumps(pool).encode()))
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    release = {
        "policy_file": {"sha256": sha(pool_path)},
        "targets": source["targets"],
        "certificate_semantic_sha256": semantic_sha256(source),
        "certificate_checked_states": source["checked_states"],
        "source_result": {"sha256": "1" * 64},
        "source_verification": {"sha256": "2" * 64},
    }
    release_path = tmp_path / "release.json"
    release_path.write_text(json.dumps(release))
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(json.dumps({"physical_occurrences": [original_block]}))
    weight_path = tmp_path / "weights.json"
    weight_path.write_text(
        json.dumps(
            {
                "period": prepared["period"],
                "result": {"certificate": {"weights": [[v, 1] for v in prepared["weights"]]}},
            }
        )
    )
    transport = make_transport(24, source, list(reversed(range(24))))
    actual = score(
        original_block["cells"], transport["targets"], prepared["period"], prepared["weights"]
    )
    record = {
        "schema": "connectplay-physical-label-transport-v1",
        "transport": transport,
        "source_policy_file": str(pool_path),
        "source_policy_file_sha256": sha(pool_path),
        "source_release_file": str(release_path),
        "source_release_sha256": sha(release_path),
        "catalog_sha256": sha(catalog_path),
        "weight_witness_sha256": sha(weight_path),
        "occurrence_index": 0,
        "geometry_index": 0,
        "kind": 0,
        "block": {"cells": original_block["cells"]},
        "period": prepared["period"],
        "weights": prepared["weights"],
        "targets": transport["targets"],
        "score": actual,
        "capacity": actual["capacity"],
        "weighted_score": actual["weighted_score"],
    }

    def run(value, name):
        path, output = tmp_path / f"{name}.json", tmp_path / f"{name}-verification.json"
        path.write_text(json.dumps(value))
        result = subprocess.run(
            [
                sys.executable,
                str(project / "tools/verify_label_transport.py"),
                str(path),
                "--catalog",
                str(catalog_path),
                "--weight-witness",
                str(weight_path),
                "--output",
                str(output),
            ],
            capture_output=True,
            timeout=10,
        )
        return result.returncode, output

    code, output = run(record, "positive")
    assert code == 0
    verified = json.loads(output.read_text())
    assert verified["verified"] and verified["full_source_proof_replayed"]
    assert verified["proof"]["source_proof_replayed_states"] == source["checked_states"]
    for number, field in enumerate(("cells", "weights", "capacity", "source", "permutation")):
        bad = copy.deepcopy(record)
        if field == "cells":
            bad["block"]["cells"][0][0] += 1
        elif field == "weights":
            bad["weights"][0] ^= 1
        elif field == "capacity":
            bad["capacity"] += 1
        elif field == "source":
            bad["source_policy_file_sha256"] = "0" * 64
        else:
            bad["transport"]["permutation"] = [*range(1, 24), 0]
        code, output = run(bad, f"negative-{number}")
        assert code != 0 and not output.exists()
