"""Short actual-runtime controls, without loading or solving any game proof."""

import gzip
import json
from copy import deepcopy
from pathlib import Path
from random import Random

from connectplay.block_grouped import audit_geometry, decode_tiling
from connectplay.profile_geometry import (
    digest,
    exact_two_kind,
    screen_profile,
    verify_finite,
    verify_profile,
)


def run(root):
    matrix = json.loads((root / "matrix.json").read_bytes())
    for entry in matrix["profiles"]:
        for case in entry["cases"]:
            checked = audit_geometry(decode_tiling(case["tiling"]))
            if checked["enumerated_joint_cells"] != 432 or checked["period"] != [8, 6]:
                raise ValueError("actual-runtime partition control failed")
    rng = Random(287113)
    for _ in range(64):
        masks = [[rng.randrange(1 << 12) for _ in range(16)] for _ in range(2)]
        result = exact_two_kind(masks)
        if verify_finite(masks, result) != max((a | b).bit_count()
                                              for a in masks[0] for b in masks[1]):
            raise ValueError("complete frontier control failed")
    bad = deepcopy(result)
    bad["frontiers"][0]["policy_to_superset_option"].pop()
    try:
        verify_finite(masks, bad)
    except ValueError:
        pass
    else:
        raise ValueError("missing original policy was accepted")
    positive = [[(1 << 100) - 1], [((1 << 77) - 1) << 100]]
    if verify_finite(positive, exact_two_kind(positive)) != 177:
        raise ValueError("positive coverage control failed")
    source = json.loads(gzip.decompress((root / matrix["policy_problem"]).read_bytes()))
    template = source["tiling"]
    entry = {"profile_id": -1, "cases": [{"case_id": -1, "profile_id": -1, "phase": 0,
             "grouping": 0, "tiling": template, "tiling_sha256": digest(template)}]}
    policies = [source["policy_targets"][index] for index in (280, 282, 6982, 6983)]
    result = json.loads(json.dumps(screen_profile(entry, policies, {"control": "old-g0"})))
    if result["cases"][0]["finite"] is None:
        raise ValueError("actual-runtime finite projection control did not exercise finite path")
    replay = verify_profile(entry, policies, {"control": "old-g0"}, result)
    return {"verified": True, "geometry_partitions": 192, "brute_force_assignments": 16384,
            "missing_policy_rejected": True, "synthetic_177_positive": True,
            "old_actual_geometry_global_point_ownership_replay": replay,
            "new_game_search_performed": False}


if __name__ == "__main__":
    print(json.dumps(run(Path.cwd())), flush=True)
