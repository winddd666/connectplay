"""Freeze the exact unfinished 162 cases using the accepted CUDA implementation."""

import ast
import hashlib
import io
import json
import tarfile
from pathlib import Path

from connectplay.policy_campaign_resume import pending_partitions

BASE_SHA256 = "6473d9acf73d4927f349a0f4507f6932880b5d26fc62e03e3fda041d059c3356"
ACCEPTANCE_SHA256 = "b623ab74e2a77cfe1db89e41fdfe12a5872951905f70efffb61ff21ef91c9eb5"
REMOTE = "/home/amax/xzq/connectplay-policy-cuda-resume-amax77-v1-20260906"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def main():
    root = Path(__file__).resolve().parents[1]
    base = root / "certificates/defense-policy-cuda-campaign-amax77-v1/source-v2.tar.gz"
    if digest(base.read_bytes()) != BASE_SHA256:
        raise ValueError("original accepted campaign source changed")
    files = {}
    with tarfile.open(base) as archive:
        for member in archive.getmembers():
            if member.isfile() and (member.name.startswith(("src/", "inputs/"))
                                    or member.name in (
                                        "tools/search_policy_recombine.py",
                                        "tools/run_guarded_research.py", "guard.py")):
                files[member.name] = archive.extractfile(member).read()
    acceptance = root / "certificates/defense-policy-cuda-resume-acceptance-v1"
    if digest((acceptance / "source.tar.gz").read_bytes()) != ACCEPTANCE_SHA256:
        raise ValueError("accepted resume driver bundle changed")
    with tarfile.open(acceptance / "source.tar.gz") as archive:
        for name in ("src/connectplay/policy_campaign_resume.py",
                     "tools/run_policy_cuda_resume.py"):
            data = archive.extractfile(name).read()
            if data != (root / name).read_bytes():
                raise ValueError("resume driver differs from the tested short batch")
            files[name] = data
    acceptance_proof = (acceptance / "downloaded/resume-driver-acceptance.json").read_bytes()
    accepted = json.loads(acceptance_proof)
    if (not accepted["verified"] or accepted["differential_cases"] != 28
            or len(accepted["partition_controls"]) != 2):
        raise ValueError("3090 differential and driver controls did not pass")
    gate_source = root / ("certificates/defense-policy-cuda-partial30-verify-v1/"
                          "downloaded/independent-verification.json")
    gate_bytes = gate_source.read_bytes()
    gate = json.loads(gate_bytes)
    if (not gate["verified"] or gate["completed_original_ids"] != list(range(30))
            or gate["remaining_original_ids"] != list(range(30, 192))):
        raise ValueError("the expected 30-case prefix has not passed independent replay")
    files["inputs/completed-prefix-verification.json"] = gate_bytes
    files["inputs/resume-driver-acceptance.json"] = acceptance_proof
    original_matrix_sha = digest(files["inputs/case-matrix.json"])
    matrix = json.loads(files["inputs/case-matrix.json"])
    geometries = json.loads(files["inputs/geometries.json"])
    for index, row in enumerate(geometries):
        row["parent"] = f"{REMOTE}/inputs/geometries/parent-{index:03d}.json.gz"
        if row["parent_sha256"] != digest(files[f"inputs/geometries/parent-{index:03d}.json.gz"]):
            raise ValueError("a frozen physical parent changed")
    for row in matrix["cases"]:
        row["parent"] = geometries[row["geometry_index"]]["parent"]
    partitions = pending_partitions(matrix, gate["completed_original_ids"])
    if [p["original_case_ids"] for p in partitions] != [[30, 31], list(range(32, 192))]:
        raise ValueError("the remaining scope differs from the declared 162 cases")
    for partition in partitions:
        path = f"inputs/geometries-part-{partition['part_index']:02d}.json"
        files[path] = encoded([geometries[i] for i in partition["geometry_indices"]])
        partition["geometry_file"] = path
    files["inputs/geometries.json"] = encoded(geometries)
    files["inputs/case-matrix.json"] = encoded(matrix)
    files["inputs/continuation-plan.json"] = encoded({
        "schema": "connectplay-policy-cuda-continuation-v1",
        "original_source_archive_sha256": BASE_SHA256,
        "original_case_matrix_sha256": original_matrix_sha,
        "completed_original_ids": gate["completed_original_ids"],
        "remaining_original_ids": gate["remaining_original_ids"],
        "partitions": partitions,
        "libraries": ["inputs/old-library.json.gz", "inputs/static-library.json.gz",
                      "inputs/cooperative-library.json.gz"],
        "completed_verification": {
            "path": REMOTE + "/inputs/completed-prefix-verification.json",
            "sha256": digest(gate_bytes), "source_local": str(gate_source.relative_to(root)),
            "source_remote": "/home/amax/xzq/connectplay-policy-cuda-partial30-verify-v1-20260906/"
                             "independent-verification.json"},
        "acceptance_archive_sha256": ACCEPTANCE_SHA256,
        "acceptance_proof_sha256": digest(acceptance_proof),
        "optimality_claim": False})
    files["launch-config.json"] = encoded({
        "root": REMOTE, "name": "policy-cuda-resume-amax77-v1", "max_seconds": 5400,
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
                "acceptance_archive_sha256": ACCEPTANCE_SHA256,
                "files": {name: {"sha256": digest(data), "bytes": len(data)}
                          for name, data in sorted(files.items())}}
    files["source-manifest.json"] = encoded(manifest)
    output = root / "certificates/defense-policy-cuda-resume-amax77-v1"
    output.mkdir(exist_ok=True)
    archive_path = output / "source.tar.gz"
    with archive_path.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, data in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = len(data), 0o644, 0
            archive.addfile(member, io.BytesIO(data))
    manifest["archive_sha256"] = digest(archive_path.read_bytes())
    with (output / "manifest.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"archive": str(archive_path), "sha256": manifest["archive_sha256"],
                      "files": len(files), "remaining_cases": 162,
                      "original_case_ids": [30, 191]}))


if __name__ == "__main__":
    main()
