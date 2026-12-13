"""Package the approved CUDA snapshot and bound library/geometry inputs without deletion."""

import ast
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

BASE_SHA256 = "6445b40c88b642809970bbf1093ccb1c6db411080c2a9bceef41a1226f1128ec"
REMOTE_ROOT = "/home/amax/xzq/connectplay-policy-cuda-campaign-amax77-v1-20260906"
LIBRARIES = {
    "old-library.json.gz": "certificates/defense-joint-v2/recombined/new-library.json.gz",
    "static-library.json.gz": "certificates/defense-joint-v2/structure/"
                              "double-gap-static-library.json.gz",
    "cooperative-library.json.gz": "certificates/defense-joint-v2/structure/"
                                   "cooperative-library.json.gz",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(data):
    return (json.dumps(data, indent=2) + "\n").encode()


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / "certificates/defense-policy-cuda-campaign-amax77-v1"
    output.mkdir(exist_ok=True)
    base_path = root / "certificates/defense-policy-cuda-v1/source.tar.gz"
    if digest(base_path.read_bytes()) != BASE_SHA256:
        raise ValueError("the accepted CUDA base archive changed")
    files, source_bindings = {}, {}
    with tarfile.open(base_path) as archive:
        for member in archive.getmembers():
            allowed_tools = ("tools/search_policy_recombine.py",
                             "tools/run_guarded_research.py", "guard.py")
            if member.isfile() and (member.name.startswith("src/") or member.name in allowed_tools):
                files[member.name] = archive.extractfile(member).read()
                source_bindings[member.name] = {"base_archive_sha256": BASE_SHA256,
                                               "sha256": digest(files[member.name])}
    if not all(name in files for name in (
            "tools/search_policy_recombine.py", "tools/run_guarded_research.py", "guard.py")):
        raise ValueError("accepted archive lacks the required immutable tools")
    game_source = files["src/connectplay/game.py"].decode()
    for alias in ("Point", "Direction"):
        statement = f"type {alias} = tuple[int, int]"
        if game_source.count(statement) != 1:
            raise ValueError("expected simple game coordinate type alias exactly once")
        game_source = game_source.replace(statement, statement.removeprefix("type "))
    files["src/connectplay/game.py"] = game_source.encode()
    files["tools/run_policy_cuda_campaign.py"] = (
        root / "tools/run_policy_cuda_campaign.py").read_bytes()
    for name, data in files.items():
        if name.endswith(".py"):
            ast.parse(data, filename=name, feature_version=(3, 11))
    parents_path = root / "certificates/defense-joint-v2/geometries/parents.json"
    parents = json.loads(parents_path.read_text())
    if len(parents) != 48 or len({row["name"] for row in parents}) != 48:
        raise ValueError("expected exactly 48 distinct named geometries")
    input_bindings = {"parents_list": {"source": str(parents_path.relative_to(root)),
                                       "sha256": digest(parents_path.read_bytes())}}
    geometry_rows, cases = [], []
    for index, row in enumerate(parents):
        data = (root / row["parent"]).read_bytes()
        parent = json.loads(gzip.decompress(data))
        if parent["k"] != 7 or "certificates" not in parent or "tiling" not in parent:
            raise ValueError("geometry parent must be a seven-line certified partial defense")
        relative = f"inputs/geometries/parent-{index:03d}.json.gz"
        files[relative] = data
        input_bindings[relative] = {"source": row["parent"], "sha256": digest(data)}
        geometry_rows.append({"name": row["name"], "parent": REMOTE_ROOT + "/" + relative,
                              "parent_sha256": digest(data)})
        for period in ((1, 1), (2, 1), (1, 2), (2, 2)):
            cases.append({"case_index": len(cases), "geometry_index": index, "name": row["name"],
                          "period": period, "parent": REMOTE_ROOT + "/" + relative,
                          "parent_sha256": digest(data),
                          "baseline_coverage": parent["coverage"]})
    for name, source in LIBRARIES.items():
        files["inputs/" + name] = (root / source).read_bytes()
        input_bindings["inputs/" + name] = {"source": source,
                                           "sha256": digest(files["inputs/" + name])}
    files["inputs/geometries.json"] = json_bytes(geometry_rows)
    files["inputs/case-matrix.json"] = json_bytes({
        "schema": "connectplay-policy-cuda-case-matrix-v1", "cases": cases,
        "expected_cases": 192, "seconds_per_case": 12, "restarts": 65536,
        "batch_size": 1024, "sweeps": 4, "optimality_claim": False})
    config = {"root": REMOTE_ROOT, "name": "policy-cuda-campaign-v1", "max_seconds": 5400,
              "cpu_count": 1, "gpu_uuid": "GPU-0436467a-72c8-252a-1471-841deb75d0c8",
              "gpu_free_floor_gib": 16,
              "environment": {"PYTHONPATH": REMOTE_ROOT + ":" + REMOTE_ROOT + "/src:" +
                              "/home/amax/xzq/connectplay-round10-20260905"},
              "command": ["/home/amax/xzq/time-series/.venv/bin/python",
                          REMOTE_ROOT + "/tools/run_policy_cuda_campaign.py"]}
    files["launch-config.json"] = json_bytes(config)
    manifest = {"base_archive_sha256": BASE_SHA256, "remote_root": REMOTE_ROOT,
                "python311_compatibility": (
                    "Only game.py Point/Direction type aliases use assignment"),
                "frozen_source_bindings": source_bindings, "input_bindings": input_bindings,
                "files": {name: {"sha256": digest(data), "bytes": len(data)}
                          for name, data in sorted(files.items())}}
    files["source-manifest.json"] = json_bytes(manifest)
    path = output / "source-v2.tar.gz"
    with path.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            archive.addfile(info, io.BytesIO(data))
    manifest["archive_sha256"] = digest(path.read_bytes())
    with (output / "manifest-v2.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"archive": str(path), "sha256": manifest["archive_sha256"],
                      "bytes": path.stat().st_size, "files": len(files), "cases": len(cases)}))


if __name__ == "__main__":
    main()
