"""Freeze a bounded 4x9/4x10 pairing-budget comparison and its resource guard."""

import ast
import hashlib
import io
import json
import tarfile
from pathlib import Path

REMOTE = "/home/amax/xzq/connectplay-strip-pairing-ablation-v1-20260906"


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    project = Path(__file__).resolve().parents[1]
    acceptance = project / "certificates/defense-pairing-residual-v1/acceptance.json"
    audit = json.loads(acceptance.read_text())
    if not audit["verified"]:
        raise ValueError("independent controls have not passed")
    for name, row in audit["sources"].items():
        if digest((project / name).read_bytes()) != row["sha256"]:
            raise ValueError("audited source changed")
    binary = (project / "certificates/defense-pairing-residual-v1/pairing-control").read_bytes()
    if digest(binary) != audit["binary_sha256"]:
        raise ValueError("tested static binary changed")
    files = {str(path.relative_to(project)): path.read_bytes()
             for path in (project / "src/connectplay").glob("*.py")}
    for name in (*audit["sources"], "tools/build_pairing_ablation_bundle.py",
                 "tools/run_guarded_research.py"):
        files[name] = (project / name).read_bytes()
    files["acceptance.json"] = acceptance.read_bytes()
    files["native/pairing-residual"] = binary
    guard = (project / "certificates/defense-guard-v1/source/guard_research_jobs.py").read_bytes()
    if digest(guard) != "8496f442e5406c2366c29fc6e2fd93a63e7724c095754f2f767ac1828002a6af":
        raise ValueError("frozen resource guard changed")
    files["guard.py"] = guard
    files["matrix.json"] = encode({
        "schema": "connectplay-strip-pairing-ablation-v1",
        "purpose": "compare pairing discovery cost and exact state counts on identical games",
        "control": {"name": "control-7-upper", "width": 7, "corner": "upper",
                    "max_states": 100_000, "seconds": 30, "pairing_nodes": 128},
        "cases": [{"name": f"strip-{width:02d}-pairing-{nodes:03d}", "width": width,
                   "corner": "upper", "max_states": 50_000_000, "seconds": 300,
                   "pairing_nodes": nodes}
                  for width in (9, 10) for nodes in (0, 8, 32, 128)],
        "all_resource_exhaustion_remains_unknown": True})
    python = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
    files["launch-config.json"] = encode({
        "root": REMOTE, "name": "strip-pairing-budget-ablation", "cpu_count": 4,
        "virtual_memory_gib": 64, "max_seconds": 1800,
        "environment": {"PYTHONPATH": REMOTE + ":" + REMOTE + "/src:"
                        "/home/amax/xzq/connectplay-round10-20260905"},
        "command": [python, REMOTE + "/tools/run_strip_pairing_batch.py",
                    REMOTE + "/matrix.json", REMOTE + "/results", "--workers", "4",
                    "--native", REMOTE + "/native/pairing-residual"]})
    for name, raw in files.items():
        if name.endswith(".py"):
            ast.parse(raw, filename=name, feature_version=(3, 12))
    manifest = {"remote_root": REMOTE, "candidate_cpus": list(range(24, 32)),
                "files": {name: {"sha256": digest(raw), "bytes": len(raw)}
                          for name, raw in sorted(files.items())}}
    files["source-manifest.json"] = encode(manifest)
    output = project / "certificates/defense-strip-pairing-ablation-v1"
    output.mkdir(exist_ok=False)
    archive_path = output / "source.tar.gz"
    with archive_path.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, raw in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = len(raw), 0o644, 0
            if name.startswith("native/"):
                member.mode = 0o755
            archive.addfile(member, io.BytesIO(raw))
    manifest["archive_sha256"] = digest(archive_path.read_bytes())
    with (output / "manifest.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
    print(json.dumps({"archive": str(archive_path), "sha256": manifest["archive_sha256"],
                      "bytes": archive_path.stat().st_size, "files": len(files)}))


if __name__ == "__main__":
    main()
