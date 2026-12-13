"""Adapt only deployment paths and memory reserve of the frozen CUDA acceptance."""

import ast
import hashlib
import io
import json
import tarfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / "certificates/defense-policy-cuda-amax77-acceptance-v2"
    output.mkdir(exist_ok=True)
    remote = "/home/amax/xzq/connectplay-policy-cuda-amax77-acceptance-v2-20260906"
    base = root / "certificates/defense-policy-cuda-v1/source.tar.gz"
    expected = "6445b40c88b642809970bbf1093ccb1c6db411080c2a9bceef41a1226f1128ec"
    if hashlib.sha256(base.read_bytes()).hexdigest() != expected:
        raise ValueError("accepted base archive changed")
    files = {}
    with tarfile.open(base) as archive:
        for member in archive.getmembers():
            if member.isfile() and member.name not in (
                    "source-manifest.json", "launch-config.json"):
                files[member.name] = archive.extractfile(member).read()
    verifier = files["tools/verify_policy_cuda.py"].decode()
    original = "torch.cuda.set_per_process_memory_fraction(0.05, 0)"
    if verifier.count(original) != 1:
        raise ValueError("frozen verifier memory cap was not found uniquely")
    files["tools/verify_policy_cuda.py"] = verifier.replace(
        original, "torch.cuda.set_per_process_memory_fraction(0.15, 0)").encode()
    game_source = files["src/connectplay/game.py"].decode()
    for alias in ("Point", "Direction"):
        statement = f"type {alias} = tuple[int, int]"
        if game_source.count(statement) != 1:
            raise ValueError("expected simple game coordinate type alias exactly once")
        game_source = game_source.replace(statement, statement.removeprefix("type "))
    files["src/connectplay/game.py"] = game_source.encode()
    for name, data in files.items():
        if name.endswith(".py"):
            ast.parse(data, filename=name, feature_version=(3, 11))
    config = {"root": remote, "name": "cuda-amax77-acceptance-v2", "max_seconds": 120,
              "cpu_count": 1, "gpu_uuid": "GPU-0436467a-72c8-252a-1471-841deb75d0c8",
              "gpu_free_floor_gib": 16,
              "environment": {"PYTHONPATH": remote + ":" + remote + "/src:" +
                              "/home/amax/xzq/connectplay-round10-20260905"},
              "command": ["/home/amax/xzq/time-series/.venv/bin/python",
                          remote + "/tools/verify_policy_cuda.py"]}
    files["launch-config.json"] = (json.dumps(config, indent=2) + "\n").encode()
    manifest = {"base_archive_sha256": expected, "remote_root": remote,
                "verifier_change": "memory fraction 0.05 -> 0.15; same 28 cases and 256 restarts",
                "python311_compatibility": (
                    "Only game.py Point/Direction type aliases use assignment"),
                "files": {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                          for name, data in sorted(files.items())}}
    files["source-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    path = output / "source.tar.gz"
    with path.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            archive.addfile(info, io.BytesIO(data))
    manifest["archive_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    with (output / "manifest.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"archive": str(path), "sha256": manifest["archive_sha256"],
                      "bytes": path.stat().st_size}))


if __name__ == "__main__":
    main()
