"""Freeze a guarded CPU audit without copying or replaying multi-GB proof pools."""

import ast
import hashlib
import io
import json
import tarfile
from pathlib import Path

BASE_SHA256 = "e09824c0140e526226672098f8d68dccad88ae8b1ce605fbc11f0a33874dd0b2"
REMOTE = "/home/amax/xzq/connectplay-policy-capacity-v1-20260906"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def main():
    project = Path(__file__).resolve().parents[1]
    base = project / "certificates/defense-policy-cuda-resume-amax77-v1/source.tar.gz"
    if digest(base.read_bytes()) != BASE_SHA256:
        raise ValueError("accepted physical-geometry runtime changed")
    files = {}
    with tarfile.open(base) as archive:
        for member in archive.getmembers():
            if member.isfile() and (member.name.startswith(("src/", "inputs/geometries/"))
                                    or member.name in (
                                        "guard.py", "tools/run_guarded_research.py",
                                        "inputs/geometries.json")):
                files[member.name] = archive.extractfile(member).read()
    metadata = project / "certificates/defense-target-export-v1/capacity-inputs"
    for source, target in (("policy-index.json", "strengthening-policy-index.json"),
                           ("export-result.json", "strengthening-export-result.json")):
        files["inputs/" + target] = (metadata / source).read_bytes()
    files["inputs/previous-independent-verification.json"] = (
        project / "certificates/defense-policy-cuda-partial30-verify-v1/downloaded/"
                  "independent-verification.json").read_bytes()
    export = json.loads(files["inputs/strengthening-export-result.json"])
    if not export["verified"] or not export["all_safe_sources_replayed"]:
        raise ValueError("incomplete strengthening proof replay")
    geometries = json.loads(files["inputs/geometries.json"])
    for number, geometry in enumerate(geometries):
        name = f"inputs/geometries/parent-{number:03d}.json.gz"
        if digest(files[name]) != geometry["parent_sha256"]:
            raise ValueError("geometry parent input changed")
        geometry["parent"] = REMOTE + "/" + name
    files["inputs/geometries.json"] = encoded(geometries)
    for name in ("src/connectplay/policy_capacity.py", "tools/run_policy_capacity_audit.py",
                 "tools/build_policy_capacity_audit.py", "tests/test_policy_capacity.py"):
        files[name] = (project / name).read_bytes()
    files["capacity-plan.json"] = encoded({
        "old_library": "/home/amax/xzq/connectplay-policy-cuda-campaign-amax77-v1-20260906/"
                       "results/library.json.gz",
        "old_library_sha256": "2c72f650880925846d415e6f9637b872cb124e8c13792fc80e562e208c4cb166",
        "original_library_hashes": [
            "cc3fd30e50a15e53ea6c0c6dacc1e071bd02a79ca839e967ef438dc8feb26afd",
            "749de479b21bc8ffa39bbd4eede2e664f49d494c01e1f3b25d885392f33f18fa",
            "2f20258a822ab72d44140814472f9cc40ae52907996ec3b93aabb37fcc830b4a"],
        "strengthened_library": "/home/amax/xzq/connectplay-target-export-v1-20260906/"
                                "defense-pool-maximal.json.gz",
        "strengthened_library_sha256": export["libraries"]["defense-pool-maximal.json.gz"][
            "sha256"],
        "strengthening_export_source_sha256":
            "7460b2d2c000d6fd30dd7af52ce4dfd3c801184639020ee9f3ae893f6fac8a1e",
        "strengthening_export_result_sha256": digest(
            files["inputs/strengthening-export-result.json"]),
        "strengthening_policy_index_sha256": digest(
            files["inputs/strengthening-policy-index.json"]),
        "large_proofs_replayed_in_this_audit": False,
        "declared_proof_basis": "Completed independent old-163 and new-226 guarded proof replays"})
    python = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
    files["launch-config.json"] = encoded({
        "root": REMOTE, "name": "policy-capacity-v1", "max_seconds": 600,
        "cpu_count": 1, "allowed_cpu_pool": list(range(56, 64)), "virtual_memory_gib": 32,
        "environment": {"PYTHONPATH": REMOTE + ":" + REMOTE + "/src:"
                        "/home/amax/xzq/connectplay-round10-20260905"},
        "command": [python, REMOTE + "/tools/run_policy_capacity_audit.py"]})
    for name, data in files.items():
        if name.endswith(".py"):
            ast.parse(data, filename=name, feature_version=(3, 12))
    manifest = {"base_archive_sha256": BASE_SHA256, "remote_root": REMOTE,
                "files": {name: {"sha256": digest(data), "bytes": len(data)}
                          for name, data in sorted(files.items())}}
    files["source-manifest.json"] = encoded(manifest)
    output = project / "certificates/defense-policy-capacity-v1"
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
                      "files": len(files), "bytes": path.stat().st_size}))


if __name__ == "__main__":
    main()
