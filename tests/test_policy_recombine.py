"""Exact CPU reference checks for the optional tensor proposal engine."""

import copy
import json
import subprocess
import sys
from dataclasses import asdict
from itertools import product
from pathlib import Path
from random import Random

import pytest

pytest.importorskip("z3")

from connectplay.block_search import BandTiling
from connectplay.policy_recombine import (
    PythonCoordinates,
    TorchCoordinates,
    assignment_score,
    checked_partial,
    coverage_masks,
    repeat_geometry,
    search_assignments,
)


def policies():
    result = []
    for pairs in (((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2))):
        result.append({
            "targets": [sum(1 << i for i in pair) for pair in pairs], "checked_states": 6,
            "components": [{"cells": list(pair), "certificate": {
                "targets": [3], "defense": [[1, 0, 1], [2, 0, 0]], "checked_states": 3,
            }} for pair in pairs],
        })
    return result


def test_bitset_objective_equals_independent_physical_lines():
    tiling = BandTiling(2, (0, 1))
    library = policies()
    masks, total = coverage_masks(tiling, 4, [cert["targets"] for cert in library])
    for selection in product(range(3), repeat=2):
        score = assignment_score(masks, selection)
        result = checked_partial(tiling, 4, library, selection, score)
        assert result["coverage"]["total"] == total
    expanded, origins = repeat_geometry(tiling, 2, 2)
    assert len(origins) == 8
    lifted = checked_partial(expanded, 4, library, [0 for _ in origins])
    base = checked_partial(tiling, 4, library, [0, 0])
    assert lifted["coverage"]["covered"] == 4 * base["coverage"]["covered"]


def test_cpu_search_is_monotone_and_obeys_exact_bounds():
    rng = Random(137)
    masks = [[rng.getrandbits(37) for _ in range(5)] for _ in range(4)]
    initial = [0, 1, 2, 3]
    seen = []
    result = search_assignments(masks, 37, seed=8, restarts=32, batch_size=8,
                                sweeps=5, initial=initial, on_progress=seen.append)
    optimum = max(assignment_score(masks, selection) for selection in product(range(5), repeat=4))
    assert assignment_score(masks, initial) <= result["covered"] <= optimum
    assert [row["covered"] for row in seen] == sorted(row["covered"] for row in seen)
    assert result["optimality_claim"] is False
    assert result["environment"] == {"backend": "python", "device": "cpu"}


def test_physical_claim_and_certificate_tampering_are_rejected():
    tiling = BandTiling(2, (0, 1))
    library = policies()
    real = checked_partial(tiling, 4, library, [0, 0])
    with pytest.raises(ValueError, match="physical line"):
        checked_partial(tiling, 4, library, [0, 0], real["coverage"]["covered"] + 1)
    broken = copy.deepcopy(library)
    broken[0]["components"][0]["certificate"]["defense"] = []
    with pytest.raises(ValueError):
        checked_partial(tiling, 4, broken, [0, 0])
    with pytest.raises(ValueError, match="CPU-only"):
        search_assignments([[1]], 1, backend="python", device="cuda")


def test_torch_cpu_matches_integer_coordinate_reference():
    pytest.importorskip("torch")
    rng = Random(981)
    masks = [[rng.getrandbits(39) for _ in range(7)] for _ in range(5)]
    starts = [[rng.randrange(7) for _ in range(5)] for _ in range(16)]
    orders = []
    for _ in range(8):
        kinds, choices = list(range(5)), list(range(7))
        rng.shuffle(kinds)
        rng.shuffle(choices)
        orders.append((kinds, choices))
    expected = PythonCoordinates(masks, 39).run(starts, orders)
    actual = TorchCoordinates(masks, 39, device="cpu").run(starts, orders)
    assert actual == expected


def test_cli_checkpoint_bundle_and_separate_verifier(tmp_path):
    tool = Path(__file__).resolve().parents[1] / "tools" / "search_policy_recombine.py"
    geometries, library = tmp_path / "geometries.json", tmp_path / "library.json"
    geometries.write_text(json.dumps([{"name": "four-cell-control", "k": 4,
                                       "tiling": asdict(BandTiling(2, (0, 1)))}]))
    library.write_text(json.dumps({"size": 4, "certificates": policies()}))
    output = tmp_path / "run"
    subprocess.run(
        [sys.executable, str(tool), "--geometries", str(geometries), "--library", str(library),
         "--output", str(output), "--size", "4", "--backend", "python", "--device", "cpu",
         "--seconds", "2", "--wall-seconds", "30", "--restarts", "16", "--batch-size", "4"],
        capture_output=True, check=True, timeout=30,
    )
    assert list((output / "checkpoints").glob("*.json"))
    subprocess.run([sys.executable, str(tool), "--verify", str(output)],
                   capture_output=True, check=True, timeout=30)
    candidate = output / "case-0000.json"
    changed = json.loads(candidate.read_text())
    changed["search"]["covered"] += 1
    candidate.write_text(json.dumps(changed))
    rejected = subprocess.run([sys.executable, str(tool), "--verify", str(output)],
                              capture_output=True, timeout=30)
    assert rejected.returncode != 0
