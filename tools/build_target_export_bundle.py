"""Freeze the guarded positive-proof export using the original strengthening runtime."""

import ast
import hashlib
import io
import json
import tarfile
from pathlib import Path

BASE_SHA256 = "55764260b40a09c7592f6de4af6732afb91b4b355bbd17dbfc5726ca666007bd"
MATRIX_SHA256 = "d19d3fcd89440024c994dfe0a89cfa3aa3360c5986f9c3b6a3bc2c345b326981"
REMOTE = "/home/amax/xzq/connectplay-target-export-v1-20260906"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def main():
    project = Path(__file__).resolve().parents[1]
    base = project / "certificates/defense-target-strengthening-v1/guarded-deploy/source.tar.gz"
    if digest(base.read_bytes()) != BASE_SHA256:
        raise ValueError("original strengthening runtime changed")
    files = {}
    with tarfile.open(base) as archive:
        for member in archive.getmembers():
            if member.isfile() and (member.name.startswith("src/")
                                    or member.name in (
                                        "tools/run_guarded_research.py", "guard.py")):
                files[member.name] = archive.extractfile(member).read()
        files["inputs/matrix.json"] = archive.extractfile(
            "certificates/defense-target-strengthening-v1/matrix.json").read()
    if digest(files["inputs/matrix.json"]) != MATRIX_SHA256:
        raise ValueError("strengthening matrix changed")
    for name in ("src/connectplay/target_export.py", "tools/export_target_strengthening.py",
                 "tools/build_target_export_bundle.py", "tests/test_target_export.py"):
        files[name] = (project / name).read_bytes()
    python = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
    files["export-plan.json"] = encoded({
        "root": REMOTE,
        "source_root": "/home/amax/xzq/connectplay-target-strengthening-v1-20260906",
        "source_archive_sha256": BASE_SHA256, "matrix_sha256": MATRIX_SHA256,
        "all_safe_proofs_must_replay": True, "full_target_set_deduplication": True,
        "optional_pruning": "universal target subset witnesses; also preserve the full pool",
        "workers": 4, "allowed_cpu_pool": list(range(32, 40))})
    files["launch-config.json"] = encoded({
        "root": REMOTE, "name": "target-export-v1", "max_seconds": 5400,
        "cpu_count": 4, "virtual_memory_gib": 32,
        "environment": {"PYTHONPATH": REMOTE + ":" + REMOTE + "/src:"
                        "/home/amax/xzq/connectplay-round10-20260905"},
        "command": [python, REMOTE + "/tools/export_target_strengthening.py"]})
    for name, data in files.items():
        if name.endswith(".py"):
            ast.parse(data, filename=name, feature_version=(3, 12))
    manifest = {"base_archive_sha256": BASE_SHA256, "remote_root": REMOTE,
                "files": {name: {"sha256": digest(data), "bytes": len(data)}
                          for name, data in sorted(files.items())}}
    files["source-manifest.json"] = encoded(manifest)
    output = project / "certificates/defense-target-export-v1"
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
                      "bytes": path.stat().st_size, "files": len(files)}))


if __name__ == "__main__":
    main()
