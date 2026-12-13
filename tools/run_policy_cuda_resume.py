"""Run explicit unfinished case partitions with the unchanged certified-policy CLI."""

import hashlib
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

import torch

from connectplay.policy_campaign_resume import bind_original_case, pending_partitions
from tools.search_policy_recombine import main as search_main
from tools.search_policy_recombine import read, verify_run


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def run_partition(root, partition, matrix, libraries, *, output_name,
                  restarts=65536, batch_size=1024, seconds=12, wall_seconds=4400):
    """Invoke the unchanged CLI and bind all saved local indices to original cases."""
    output = root / output_name
    seed = 20260905 + partition["original_case_ids"][0]
    sys.argv = ["search_policy_recombine.py", "--geometries",
                str(root / partition["geometry_file"]), "--output", str(output),
                "--periods", *[f"{x}x{y}" for x, y in partition["periods"]],
                "--restarts", str(restarts), "--batch-size", str(batch_size),
                "--sweeps", "4", "--seconds", str(seconds), "--wall-seconds", str(wall_seconds),
                "--cpu-threads", "1", "--backend", "torch", "--device", "cuda:0",
                "--seed", str(seed)]
    for library in libraries:
        sys.argv.extend(["--library", str(root / library)])
    search_main()
    verification = verify_run(output)
    parents = {}
    mapping = []
    checked = {row["file"]: row for row in verification["cases"]}
    for path in sorted(output.glob("case-*.json")):
        local_index = int(path.stem.removeprefix("case-"))
        expected = matrix["cases"][partition["original_case_ids"][local_index]]
        parent_path = Path(expected["parent"])
        if not parent_path.is_absolute():
            parent_path = root / parent_path
        if parent_path not in parents:
            if digest(parent_path) != expected["parent_sha256"]:
                raise ValueError("physical parent hash changed")
            parents[parent_path] = read(parent_path)
        item = bind_original_case(read(path), local_index, partition, matrix, parents[parent_path])
        if digest(path) != checked[path.name]["sha256"]:
            raise ValueError("case changed during independent verification")
        mapping.append({**item, "path": str(path.relative_to(root)), **checked[path.name]})
    write_new(output / "original-case-map.json", {
        "partition": partition, "verified": True, "cases": mapping,
        "library_sha256": verification["library_sha256"], "optimality_claim": False})
    return mapping


def main():
    root = Path.cwd().resolve()
    launch = read(root / "launch-config.json")
    if str(root) != launch["root"] or not root.is_relative_to("/home/amax/xzq"):
        raise ValueError("wrong xzq driver directory")
    if os.environ.get("CUDA_VISIBLE_DEVICES") != launch["gpu_uuid"]:
        raise ValueError("wrong visible GPU identity")
    if not set(os.sched_getaffinity(0)).issubset(range(56, 64)):
        raise ValueError("GPU driver is outside CPU pool 56-63")
    for name, entry in read(root / "source-manifest.json")["files"].items():
        if digest(root / name) != entry["sha256"]:
            raise ValueError(f"frozen source or input changed: {name}")
    plan = read(root / "inputs/continuation-plan.json")
    matrix = read(root / "inputs/case-matrix.json")
    if plan["partitions"] != pending_partitions(matrix, plan["completed_original_ids"]):
        # Geometry input paths are deployment metadata, not part of pure partitioning.
        clean = [{k: v for k, v in p.items() if k != "geometry_file"} for p in plan["partitions"]]
        if clean != pending_partitions(matrix, plan["completed_original_ids"]):
            raise ValueError("unfinished matrix scope changed")
    gate_path = Path(plan["completed_verification"]["path"])
    if digest(gate_path) != plan["completed_verification"]["sha256"]:
        raise ValueError("completed prefix verification changed")
    gate = read(gate_path)
    if (not gate["verified"] or gate["completed_original_ids"] != plan["completed_original_ids"]
            or gate["remaining_original_ids"] != plan["remaining_original_ids"]):
        raise ValueError("prefix verification does not authorize this continuation scope")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if torch.cuda.device_count() != 1:
        raise ValueError("expected one visible GPU")
    torch.cuda.set_per_process_memory_fraction(0.15, 0)
    started = monotonic()

    def event(name, **fields):
        with (root / "driver-lifecycle.jsonl").open("a") as stream:
            stream.write(json.dumps({"event": name, "utc": datetime.now(UTC).isoformat(),
                                     "elapsed_seconds": monotonic() - started, **fields}) + "\n")

    event("driver_started", pid=os.getpid(), gpu_uuid=launch["gpu_uuid"],
          allocation_fraction=0.15, planned_original_ids=plan["remaining_original_ids"])
    mappings = []
    try:
        for partition in plan["partitions"]:
            remaining = 4400 - (monotonic() - started)
            if remaining <= 1:
                break
            event("partition_started", partition=partition)
            current = run_partition(root, partition, matrix, plan["libraries"],
                                    output_name=f"results-part-{partition['part_index']:02d}",
                                    wall_seconds=remaining)
            mappings.extend(current)
            event("partition_verified", part_index=partition["part_index"],
                  original_ids=[row["original_case_id"] for row in current])
        completed = sorted(row["original_case_id"] for row in mappings)
        if (len(completed) != len(set(completed))
                or set(completed) & set(plan["completed_original_ids"])):
            raise ValueError("a completed original case was duplicated")
        write_new(root / "campaign-result.json", {
            "verified": True, "cases": mappings, "completed_original_ids": completed,
            "remaining_original_ids": sorted(set(plan["remaining_original_ids"]) - set(completed)),
            "complete_declared_scope": completed == plan["remaining_original_ids"],
            "seconds": monotonic() - started, "optimality_claim": False})
        event("driver_completed", completed_cases=len(completed), optimality_claim=False)
    except BaseException as error:
        event("driver_failed", error_type=type(error).__name__, error=str(error),
              mathematical_conclusion=False)
        raise
    finally:
        event("driver_finished", peak_allocated_bytes=torch.cuda.max_memory_allocated(0))


if __name__ == "__main__":
    main()
