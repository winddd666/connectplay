"""Freeze a new 192-case scope with the independently exported strengthened policy pool."""

import ast
import hashlib
import io
import json
import tarfile
from pathlib import Path

from connectplay.policy_campaign_resume import pending_partitions

BASE_SHA256 = "e09824c0140e526226672098f8d68dccad88ae8b1ce605fbc11f0a33874dd0b2"
EXPORT_SHA256 = "7460b2d2c000d6fd30dd7af52ce4dfd3c801184639020ee9f3ae893f6fac8a1e"
REMOTE = "/home/amax/xzq/connectplay-policy-cuda-strengthened-v1-20260906"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def main():
    project = Path(__file__).resolve().parents[1]
    base = project / "certificates/defense-policy-cuda-resume-amax77-v1/source.tar.gz"
    if digest(base.read_bytes()) != BASE_SHA256:
        raise ValueError("accepted complete-scope driver bundle changed")
    export = project / "certificates/defense-target-export-v1/downloaded"
    proof_bytes = (export / "export-result.json").read_bytes()
    proof = json.loads(proof_bytes)
    if (not proof["verified"] or not proof["all_safe_sources_replayed"]
            or not proof["scope_audit"]["all_declared_guided_scopes_closed"]):
        raise ValueError("the strengthening pool has not completed its independent export")
    library_bytes = (export / "defense-pool-maximal.json.gz").read_bytes()
    library_sha = digest(library_bytes)
    if library_sha != proof["libraries"]["defense-pool-maximal.json.gz"]["sha256"]:
        raise ValueError("the strengthened pool differs from the verified exported bytes")
    export_manifest = json.loads((export / "source-manifest.json").read_text())
    if export_manifest["base_archive_sha256"] != (
            "55764260b40a09c7592f6de4af6732afb91b4b355bbd17dbfc5726ca666007bd"):
        raise ValueError("the export has different strengthening provenance")
    if digest((project / "certificates/defense-target-export-v1/source.tar.gz").read_bytes()) != (
            EXPORT_SHA256):
        raise ValueError("the independently checked export runtime changed")
    files = {}
    with tarfile.open(base) as archive:
        for member in archive.getmembers():
            if member.isfile() and (member.name.startswith(("src/", "tools/", "inputs/"))
                                    or member.name == "guard.py"):
                files[member.name] = archive.extractfile(member).read()
    files["inputs/strengthened-library.json.gz"] = library_bytes
    files["inputs/strengthening-export-result.json"] = proof_bytes
    files["inputs/strengthening-policy-index.json"] = (export / "policy-index.json").read_bytes()
    files["inputs/strengthening-source-manifest.json"] = (
        export / "source-manifest.json").read_bytes()
    original_matrix_sha = digest(files["inputs/case-matrix.json"])
    matrix = json.loads(files["inputs/case-matrix.json"])
    geometries = json.loads(files["inputs/geometries.json"])
    for index, row in enumerate(geometries):
        path = f"inputs/geometries/parent-{index:03d}.json.gz"
        if row["parent_sha256"] != digest(files[path]):
            raise ValueError("a frozen geometry parent changed")
        row["parent"] = f"{REMOTE}/{path}"
    for row in matrix["cases"]:
        row["parent"] = geometries[row["geometry_index"]]["parent"]
    matrix["scope"] = {"name": "strengthened-policy-cuda-v1",
                       "strengthened_library_sha256": library_sha,
                       "strengthening_export_report_sha256": digest(proof_bytes),
                       "previous_scope_results_are_not_reused": True}
    partitions = pending_partitions(matrix, [])
    if len(partitions) != 1 or partitions[0]["original_case_ids"] != list(range(192)):
        raise ValueError("the new matrix is not one complete 192-case partition")
    partitions[0]["geometry_file"] = "inputs/geometries-strengthened.json"
    files["inputs/geometries-strengthened.json"] = encoded(geometries)
    files["inputs/geometries.json"] = encoded(geometries)
    files["inputs/case-matrix.json"] = encoded(matrix)
    # An empty prefix excludes zero cases. Its truth does not assert any prior search result.
    gate = {"schema": "connectplay-empty-completed-prefix-v1", "verified": True,
            "completed_original_ids": [], "remaining_original_ids": list(range(192)),
            "claim": "No case in this new library scope has been completed or excluded",
            "strengthened_library_sha256": library_sha,
            "strengthening_export_report_sha256": digest(proof_bytes)}
    files["inputs/empty-prefix.json"] = encoded(gate)
    files["inputs/continuation-plan.json"] = encoded({
        "schema": "connectplay-policy-cuda-continuation-v1", "scope_is_new": True,
        "base_archive_sha256": BASE_SHA256, "prior_geometry_matrix_sha256": original_matrix_sha,
        "completed_original_ids": [], "remaining_original_ids": list(range(192)),
        "partitions": partitions,
        "libraries": ["inputs/old-library.json.gz", "inputs/static-library.json.gz",
                      "inputs/cooperative-library.json.gz", "inputs/strengthened-library.json.gz"],
        "completed_verification": {"path": REMOTE + "/inputs/empty-prefix.json",
                                   "sha256": digest(files["inputs/empty-prefix.json"])},
        "strengthening_export_archive_sha256": EXPORT_SHA256,
        "strengthening_export_report_sha256": digest(proof_bytes), "optimality_claim": False})
    files["launch-config.json"] = encoded({
        "root": REMOTE, "name": "policy-cuda-strengthened-v1", "max_seconds": 5400,
        "cpu_count": 1, "allowed_cpu_pool": list(range(56, 64)),
        "gpu_uuid": "GPU-e0e646e4-056c-7895-96a3-2af4aeae34a1", "gpu_free_floor_gib": 16,
        "environment": {"PYTHONPATH": REMOTE + ":" + REMOTE + "/src:"
                        "/home/amax/xzq/connectplay-round10-20260905"},
        "command": ["/home/amax/xzq/time-series/.venv/bin/python",
                    REMOTE + "/tools/run_policy_cuda_resume.py"]})
    for name, data in files.items():
        if name.endswith(".py"):
            ast.parse(data, filename=name, feature_version=(3, 11))
    manifest = {"base_archive_sha256": BASE_SHA256, "remote_root": REMOTE,
                "strengthening_export_archive_sha256": EXPORT_SHA256,
                "strengthened_library_sha256": library_sha,
                "files": {name: {"sha256": digest(data), "bytes": len(data)}
                          for name, data in sorted(files.items())}}
    files["source-manifest.json"] = encoded(manifest)
    output = project / "certificates/defense-policy-cuda-strengthened-v1"
    output.mkdir(exist_ok=True)
    path = output / "source.tar.gz"
    with path.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, data in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = len(data), 0o644, 0
            archive.addfile(member, io.BytesIO(data))
    manifest["archive_sha256"] = digest(path.read_bytes())
    with (output / "manifest.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"archive": str(path), "sha256": manifest["archive_sha256"],
                      "files": len(files), "cases": 192,
                      "strengthened_policies": proof["maximal_policies"],
                      "strengthened_library_sha256": library_sha}))


if __name__ == "__main__":
    main()
