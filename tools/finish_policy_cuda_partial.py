"""CPU-only replay and original-matrix binding of the stopped 30-case GPU prefix."""

import hashlib
import json
import os
from pathlib import Path
from time import monotonic

from tools.search_policy_recombine import verify_run

SOURCE = Path("/home/amax/xzq/connectplay-policy-cuda-campaign-amax77-v1-20260906")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, record):
    with path.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")


def main():
    started = monotonic()
    root = Path.cwd()
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "":
        raise ValueError("independent verification must have no visible GPU")
    if not set(os.sched_getaffinity(0)).issubset(range(56, 64)):
        raise ValueError("verification is outside its authorized CPU pool")
    manifest = json.loads((SOURCE / "source-manifest.json").read_text())
    for name, entry in manifest["files"].items():
        if digest(SOURCE / name) != entry["sha256"]:
            raise ValueError(f"source or input changed: {name}")
    matrix = json.loads((SOURCE / "inputs/case-matrix.json").read_text())
    paths = sorted((SOURCE / "results").glob("case-*.json"))
    if len(paths) != 30:
        raise ValueError("the stopped prefix is not the expected 30 cases")
    mapping = []
    periods = [[1, 1], [2, 1], [1, 2], [2, 2]]
    for original_id, path in enumerate(paths):
        row = json.loads(path.read_text())
        expected = matrix["cases"][original_id]
        if (path.name != f"case-{original_id:04d}.json"
                or row["geometry_index"] != expected["geometry_index"]
                or row["name"] != expected["name"] or row["period"] != expected["period"]
                or 4 * row["geometry_index"] + periods.index(row["period"]) != original_id):
            raise ValueError("saved case does not match the original 192-case matrix")
        mapping.append({"original_case_id": original_id, "path": str(path),
                        "sha256": digest(path), "geometry_index": row["geometry_index"],
                        "name": row["name"], "period": row["period"]})
    write_new(root / "bound-inputs.json", {
        "source_manifest_sha256": digest(SOURCE / "source-manifest.json"),
        "matrix_sha256": digest(SOURCE / "inputs/case-matrix.json"),
        "source_library_sha256": digest(SOURCE / "results/library.json.gz"), "cases": mapping})
    verification = verify_run(SOURCE / "results")
    checked = {row["file"]: row for row in verification["cases"]}
    if any(checked[Path(row["path"]).name]["sha256"] != row["sha256"] for row in mapping):
        raise ValueError("case changed during independent replay")
    write_new(root / "independent-verification.json", {
        **verification, "original_case_mapping": mapping, "seconds": monotonic() - started,
        "completed_original_ids": list(range(30)), "remaining_original_ids": list(range(30, 192)),
        "optimality_claim": False})
    print(json.dumps({"verified": True, "original_cases": 30,
                      "remaining_cases": 162, "seconds": monotonic() - started}), flush=True)


if __name__ == "__main__":
    main()
