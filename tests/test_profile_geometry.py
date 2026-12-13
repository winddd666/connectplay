import gzip
import json
from copy import deepcopy
from pathlib import Path
from random import Random

import pytest

from connectplay.block_grouped import audit_geometry, decode_tiling
from connectplay.profile_geometry import (
    digest,
    exact_two_kind,
    profile_matrix,
    screen_profile,
    verify_finite,
    verify_profile,
)


def inputs():
    root = Path(__file__).resolve().parents[1]
    prefix = root / "certificates/defense-static-pairing-lp-v1/round11017-v1"
    problems = [json.loads(gzip.decompress((prefix / f"geometry-{number:03d}/problem.json.gz")
                                         .read_bytes())) for number in (0, 1)]
    return problems


def test_exact_declared_192_geometry_matrix_and_partition_controls():
    matrix = profile_matrix([problem["tiling"] for problem in inputs()])
    assert len(matrix) == 24 and sum(len(row["cases"]) for row in matrix) == 192
    assert {case["case_id"] for row in matrix for case in row["cases"]} == set(range(192))
    assert all(row["profile"] != [0, 1, 2] for row in matrix)
    for row in matrix:
        for case in row["cases"]:
            tiling = decode_tiling(case["tiling"])
            checked = audit_geometry(tiling)
            assert checked["enumerated_joint_cells"] == 432
            assert checked["period"] == [8, 6] and checked["kinds"] == 2


def test_complete_frontiers_match_original_assignments_and_reject_lost_policy():
    rng = Random(287113)
    for _ in range(64):
        masks = [[rng.randrange(1 << 12) for _ in range(16)] for _ in range(2)]
        result = exact_two_kind(masks)
        assert verify_finite(masks, result) == max((a | b).bit_count()
                                                  for a in masks[0] for b in masks[1])
    bad = deepcopy(result)
    bad["frontiers"][0]["policy_to_superset_option"].pop()
    with pytest.raises(ValueError, match="omitted"):
        verify_finite(masks, bad)
    bad = deepcopy(result)
    bad["frontiers"][0]["options"][0]["mask"] = hex(1 << 13)
    with pytest.raises(ValueError, match="false physical"):
        verify_finite(masks, bad)
    positive = [[(1 << 100) - 1], [((1 << 77) - 1) << 100]]
    assert verify_finite(positive, exact_two_kind(positive)) == 177


def test_serialized_source_geometry_capacity_gate_and_wrong_cell_rejection():
    problems = inputs()
    matrix = profile_matrix([problem["tiling"] for problem in problems])
    policies = problems[0]["policy_targets"][:8]
    identities = {"source": "small-control"}
    for entry in (matrix[0], matrix[-1]):
        result = json.loads(json.dumps(screen_profile(entry, policies, identities)))
        assert verify_profile(entry, policies, identities, result)["verified"]
        bad = deepcopy(result)
        bad["cases"][0]["positions"][0]["origin"][0] += 1
        with pytest.raises(ValueError, match="physical label"):
            verify_profile(entry, policies, identities, bad)
        bad = deepcopy(result)
        bad["cases"][0]["raw_capacity_sum"] -= 1
        with pytest.raises(ValueError, match="raw capacity"):
            verify_profile(entry, policies, identities, bad)


def test_real_old_geometry_finite_path_against_actual_global_point_ownership():
    problem = inputs()[0]
    template = problem["tiling"]
    entry = {"profile_id": -1, "cases": [{"case_id": -1, "profile_id": -1, "phase": 0,
             "grouping": 0, "tiling": template, "tiling_sha256": digest(template)}]}
    policies = [problem["policy_targets"][index] for index in (280, 282, 6982, 6983)]
    result = json.loads(json.dumps(screen_profile(entry, policies, {"control": "old-g0"})))
    assert result["cases"][0]["finite"] is not None
    assert verify_profile(entry, policies, {"control": "old-g0"}, result)["verified"]
