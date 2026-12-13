"""Guarded scalar extraction and exact physical capacity audit of the combined library."""

import gzip
import hashlib
import json
import os
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling
from connectplay.policy_capacity import audit_grouped_geometry


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    with (gzip.open(path, "rt") if path.suffix == ".gz" else path.open()) as stream:
        return json.load(stream)


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    started, root = monotonic(), Path.cwd()
    if (not root.is_relative_to("/home/amax/xzq")
            or os.environ.get("CUDA_VISIBLE_DEVICES") != ""
            or not set(os.sched_getaffinity(0)).issubset(range(56, 64))):
        raise ValueError("capacity audit outside its authorized CPU-only scope")
    manifest = read(root / "source-manifest.json")
    for name, entry in manifest["files"].items():
        if digest(root / name) != entry["sha256"]:
            raise ValueError(f"capacity source/input changed: {name}")
    plan = read(root / "capacity-plan.json")
    previous = read(root / "inputs/previous-independent-verification.json")
    if not previous["verified"] or previous["library_sha256"] != plan["old_library_sha256"]:
        raise ValueError("old policy target extraction has no completed independent proof replay")
    old_path = Path(plan["old_library"])
    if not old_path.is_relative_to("/home/amax/xzq") or digest(old_path) != (
            plan["old_library_sha256"]):
        raise ValueError("old verified policy pool changed")
    old = read(old_path)
    if old["size"] != 24 or len(old["certificates"]) != 163:
        raise ValueError("unexpected old policy library")
    geometries = read(root / "inputs/geometries.json")
    expected_sources = plan["original_library_hashes"] + [r["parent_sha256"] for r in geometries]
    if [source["sha256"] for source in old["sources"]] != expected_sources:
        raise ValueError("the old pool does not include precisely all frozen geometry parents")
    policies, identities = [], {}

    def register(targets, source):
        identity = tuple(sorted(set(targets)))
        if identity not in identities:
            identities[identity] = len(policies)
            policies.append({"targets": list(identity), "sources": []})
        policies[identities[identity]]["sources"].append(source)

    for index, cert in enumerate(old["certificates"]):
        register(cert["targets"], {"old_library_policy_index": index,
                                   "library_sha256": plan["old_library_sha256"]})
    old = None  # Release this process's parsed proof objects; no filesystem operation.
    index = read(root / "inputs/strengthening-policy-index.json")
    export = read(root / "inputs/strengthening-export-result.json")
    if not export["verified"] or not export["all_safe_sources_replayed"]:
        raise ValueError("strengthening export is incomplete")
    if export["libraries"]["defense-pool-maximal.json.gz"]["sha256"] != (
            plan["strengthened_library_sha256"]):
        raise ValueError("strengthening target metadata has different library provenance")
    if digest(Path(plan["strengthened_library"])) != plan["strengthened_library_sha256"]:
        raise ValueError("verified strengthening pool bytes changed")
    retained = index["retained_policy_indices"]
    if len(index["policies"]) != 222 or len(retained) != 117:
        raise ValueError("unexpected strengthened policy scope")
    for pool_index, full_index in enumerate(retained):
        policy = index["policies"][full_index]
        for source_index in policy["source_indices"]:
            source = index["sources"][source_index]
            if (not source["verified"]
                    or sorted(set(source["targets"])) != policy["target_identity"]):
                raise ValueError("strengthening scalar identity does not match its replay report")
        register(policy["target_identity"], {"full_library_policy_index": full_index,
                                           "maximal_library_policy_index": pool_index,
                                           "library_sha256": plan["strengthened_library_sha256"],
                                           "source_indices": policy["source_indices"]})
    write_new(root / "policy-targets.json", {"size": 24, "policies": policies,
                                           "proof_replay_bindings": plan})
    (root / "results").mkdir()
    results = []
    for geometry_index, geometry in enumerate(geometries):
        path = root / f"inputs/geometries/parent-{geometry_index:03d}.json.gz"
        if digest(path) != geometry["parent_sha256"]:
            raise ValueError("physical geometry source changed")
        parent = read(path)
        tiling = decode_tiling(parent["tiling"])
        audit = audit_grouped_geometry(tiling, [p["targets"] for p in policies], parent["k"])
        record = {"geometry_index": geometry_index, "name": geometry["name"],
                  "parent_sha256": geometry["parent_sha256"], "tiling": parent["tiling"],
                  "policy_targets_sha256": digest(root / "policy-targets.json"), **audit}
        output = root / f"results/geometry-{geometry_index:03d}.json"
        write_new(output, record)
        summary = {key: record[key] for key in (
            "geometry_index", "name", "parent_sha256", "capacity_sum",
            "full_coverage_line_density", "union_bound", "beat_eleven_twelfths_excluded",
            "full_coverage_excluded", "directional_witness")}
        summary.update({"path": str(output.relative_to(root)), "sha256": digest(output)})
        results.append(summary)
        print(json.dumps(summary), flush=True)
    write_new(root / "capacity-summary.json", {
        "verified": True, "geometry_count": len(results), "policy_count": len(policies),
        "policy_targets_sha256": digest(root / "policy-targets.json"),
        "old_policy_count": 163, "strengthened_maximal_policy_count": 117,
        "all_geometries_cannot_beat_eleven_twelfths": all(
            row["beat_eleven_twelfths_excluded"] for row in results),
        "all_geometries_full_coverage_excluded": all(
            row["full_coverage_excluded"] for row in results),
        "geometries": results, "seconds": monotonic() - started,
        "no_gpu_search_performed": True, "heuristic_optimality_claim": False,
        "claim_scope": "Only complete declared target sets in the hash-bound library; "
                       "unproved latent responses are not assumed"})


if __name__ == "__main__":
    main()
