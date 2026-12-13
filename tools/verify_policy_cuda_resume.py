"""Repeat CUDA differential acceptance and test the new partition driver on two controls."""

import json
from pathlib import Path

from tools.run_policy_cuda_resume import digest, run_partition, write_new
from tools.verify_policy_cuda import main as original_acceptance


def main():
    # This is the unchanged 28-case differential plus 256-restart positive control.
    original_acceptance()
    root = Path.cwd()
    matrix = {"cases": [
        {"case_index": i, "geometry_index": 0, "name": "horizontal-phase0", "period": period,
         "parent": "inputs/old-parent.json.gz",
         "parent_sha256": digest(root / "inputs/old-parent.json.gz")}
        for i, period in enumerate(([1, 1], [2, 1]))]}
    checked = []
    for index, period in enumerate(([1, 1], [2, 1])):
        partition = {"part_index": index, "periods": [period], "geometry_indices": [0],
                     "original_case_ids": [index], "geometry_file": "inputs/geometries.json"}
        mapping = run_partition(root, partition, matrix, ["inputs/old-library.json.gz"],
                                output_name=f"partition-control-{index}", restarts=256,
                                batch_size=64, seconds=15, wall_seconds=60)
        if len(mapping) != 1 or mapping[0]["original_case_id"] != index:
            raise ValueError("partition driver lost the control's original case ID")
        expected = (176, 192) if index == 0 else (352, 384)
        if (mapping[0]["covered"], mapping[0]["total"]) != expected:
            raise ValueError("partition control did not retain its known certified baseline")
        checked.extend(mapping)
    write_new(root / "resume-driver-acceptance.json", {
        "verified": True, "differential_cases": 28, "partition_controls": checked,
        "optimality_claim": False})
    print(json.dumps({"resume_driver_verified": True,
                      "partition_controls": len(checked)}), flush=True)


if __name__ == "__main__":
    main()
