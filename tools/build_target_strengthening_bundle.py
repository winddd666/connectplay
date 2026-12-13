"""Freeze the checked strengthening matrix and its exact runtime for amax77."""

import hashlib
import io
import json
import tarfile
from pathlib import Path


def main():
    project = Path(__file__).resolve().parents[1]
    directory = project / "certificates/defense-target-strengthening-v1/guarded-deploy"
    directory.mkdir(parents=True, exist_ok=True)
    remote = "/home/amax/xzq/connectplay-target-strengthening-v1-20260906"
    python = (
        "/home/amax/.local/share/uv/python/"
        "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
    )
    matrix = "certificates/defense-target-strengthening-v1/matrix.json"
    input_manifest = "certificates/defense-target-strengthening-v1/input-manifest.json"
    inputs = json.loads((project / input_manifest).read_text())
    files = {str(p.relative_to(project)): p.read_bytes()
             for p in (project / "src/connectplay").glob("*.py")}
    for path in [matrix, input_manifest, "tools/run_target_strengthening.py",
                 "tools/prepare_target_strengthening.py", "tools/run_guarded_research.py",
                 "tools/build_target_strengthening_bundle.py", "tools/local_game_residual.cpp",
                 "tests/test_target_strengthening.py",
                 "docs/DEFENSE_TARGET_STRENGTHENING_V1.md"]:
        files[path] = (project / path).read_bytes()
    for row in inputs["proof_inputs"]:
        payload = (project / row["path"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != row["sha256"]:
            raise ValueError("proof input hash mismatch")
        files[row["path"]] = payload
    if hashlib.sha256(files[matrix]).hexdigest() != inputs["matrix"]["sha256"]:
        raise ValueError("matrix hash mismatch")
    files["guard.py"] = (project / "certificates/defense-guard-v1/source/"
                         "guard_research_jobs.py").read_bytes()
    files["native/local_game_residual"] = Path("/tmp/connectplay-local-residual-v3").read_bytes()
    if hashlib.sha256(files["native/local_game_residual"]).hexdigest() != (
            "04e2a6a7b7b2f15587117676a72c6c4e53966f84fba347ea3cbebed5dfeabc69"):
        raise ValueError("residual oracle binary hash mismatch")
    config = {
        "root": remote, "name": "target-strengthening-v1", "max_seconds": 7500,
        "cpu_count": 8, "virtual_memory_gib": 16,
        "environment": {"PYTHONPATH": (
            f"{remote}:{remote}/src:/home/amax/xzq/connectplay-round10-20260905")},
        "command": [python, f"{remote}/tools/run_target_strengthening.py",
                    f"{remote}/{matrix}", f"{remote}/results",
                    "--binary", f"{remote}/native/local_game_residual",
                    "--source-root", remote, "--workers", "8", "--phase", "all",
                    "--search-seconds", "15", "--proof-seconds", "60",
                    "--max-states", "5000000", "--minimize-seconds", "2",
                    "--minimize-states", "100000", "--seed-seconds", "3600",
                    "--min-free-gib", "8", "--stop-at", "2026-09-06T00:59:00+00:00"],
    }
    files["launch-config.json"] = (json.dumps(config, indent=2) + "\n").encode()
    manifest = {
        "schema": "connectplay-target-strengthening-deployment-v1",
        "remote_root": remote,
        "preparation_manifest": input_manifest,
        "runtime_note": (
            "The input manifest records preparation sources. This deployment freezes current "
            "runtime sources; block_coverage includes independently tested anchored constraints. "
            "All other target runtime sources match the preparation input manifest."),
        "files": {path: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                  for path, data in sorted(files.items())},
    }
    files["source-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    archive = directory / "source.tar.gz"
    with archive.open("xb") as output, tarfile.open(fileobj=output, mode="w:gz") as bundle:
        for path, data in sorted(files.items()):
            info = tarfile.TarInfo(path)
            info.size = len(data)
            info.mode = 0o755 if path.startswith("native/") else 0o644
            bundle.addfile(info, io.BytesIO(data))
    manifest["archive"] = {"path": str(archive.relative_to(project)),
                           "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
                           "bytes": archive.stat().st_size}
    with (directory / "manifest.json").open("x") as output:
        output.write(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest["archive"]))


if __name__ == "__main__":
    main()
