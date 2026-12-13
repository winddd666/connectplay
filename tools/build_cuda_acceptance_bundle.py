"""Freeze an acceptance bundle from the already checked CPU snapshot."""

import hashlib
import io
import json
import tarfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / "certificates/defense-policy-cuda-v1"
    output.mkdir(exist_ok=True)
    destination = "/home/amax/xzq/connectplay-policy-cuda-v1-20260906"
    base = (root / "certificates/defense-policy-recombine-v1/torch-cpu-readiness"
            / "remote-source-v2.tar.gz")
    files = {}
    with tarfile.open(base) as archive:
        for member in archive.getmembers():
            if member.isfile() and (member.name.startswith(("src/", "inputs/"))
                                    or member.name == "tools/search_policy_recombine.py"):
                files[member.name] = archive.extractfile(member).read()
    for name in ("run_guarded_research.py", "verify_policy_cuda.py"):
        files["tools/" + name] = (root / "tools" / name).read_bytes()
    guard = root / "certificates/defense-guard-v1/source/guard_research_jobs.py"
    files["guard.py"] = guard.read_bytes()
    config = {"root": destination, "name": "cuda-acceptance-v1", "max_seconds": 120,
              "cpu_count": 1, "gpu_uuid": "GPU-a791887f-d0d2-9ded-7851-37c33a79f517",
              "gpu_free_floor_gib": 64,
              "environment": {"PYTHONPATH": destination + ":" + destination + "/src:" +
                              "/home/amax/xzq/connectplay-large-area-v1-20260905/vendor"},
              "command": ["/home/amax/xzq/connectplay-policy-value-v0/.venv/bin/python",
                          destination + "/tools/verify_policy_cuda.py"]}
    files["launch-config.json"] = (json.dumps(config, indent=2) + "\n").encode()
    manifest = {"base_cpu_bundle_sha256": hashlib.sha256(base.read_bytes()).hexdigest(),
                "remote_root": destination, "files": {
                    name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                    for name, data in sorted(files.items())}}
    files["source-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    path = output / "source.tar.gz"
    with path.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            archive.addfile(info, io.BytesIO(data))
    manifest["archive_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"archive": str(path), "sha256": manifest["archive_sha256"],
                      "bytes": path.stat().st_size, "files": len(files)}))


if __name__ == "__main__":
    main()
