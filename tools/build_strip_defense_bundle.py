"""Freeze the independently audited 64-cell strip experiment and its guard."""

import ast
import hashlib
import io
import json
import tarfile
from pathlib import Path

REMOTE = "/home/amax/xzq/connectplay-strip64-v2-20260906"


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    project = Path(__file__).resolve().parents[1]
    audit = project / "certificates/defense-wide-residual-audit-v1"
    audit_inputs = json.loads((audit / "audit-inputs.json").read_text())
    for row in audit_inputs["files"]:
        raw = (project / row["path"]).read_bytes()
        if digest(raw) != row["sha256"] or len(raw) != row["bytes"]:
            raise ValueError("audited source changed before campaign freeze")
    if "18 passed" not in (audit / "pytest-run01.log").read_text():
        raise ValueError("independent differential audit has not completed")
    files = {str(path.relative_to(project)): path.read_bytes()
             for path in (project / "src/connectplay").glob("*.py")}
    for name in ("tools/local_game_wide_residual.cpp", "tools/solve_strip_defense.py",
                 "tools/run_strip_defense_batch.py", "tools/build_strip_defense_bundle.py",
                 "tools/run_guarded_research.py", "tests/test_wide_residual.py"):
        files[name] = (project / name).read_bytes()
    for name in ("audit-inputs.json", "pytest-run01.log", "junit-run01.xml"):
        files["acceptance/" + name] = (audit / name).read_bytes()
    acceptance_path = project / "certificates/defense-strip-literature-v1/static-acceptance-v1.json"
    static_acceptance = json.loads(acceptance_path.read_text())
    static_binary = (project / "certificates/defense-strip-literature-v1/"
                     "wide-residual-static-v1").read_bytes()
    source_sha256 = digest(files["tools/local_game_wide_residual.cpp"])
    if (not static_acceptance["verified"]
            or static_acceptance["source_sha256"] != source_sha256
            or static_acceptance["binary_sha256"] != digest(static_binary)):
        raise ValueError("static binary differs from its independent acceptance control")
    files["native/wide-residual"] = static_binary
    files["acceptance/static-acceptance-v1.json"] = acceptance_path.read_bytes()
    guard = (project / "certificates/defense-guard-v1/source/guard_research_jobs.py").read_bytes()
    if digest(guard) != "8496f442e5406c2366c29fc6e2fd93a63e7724c095754f2f767ac1828002a6af":
        raise ValueError("frozen guard changed")
    files["guard.py"] = guard
    files["matrix.json"] = encoded({
        "schema": "connectplay-strip-matrix-v1", "empty_board_only": True,
        "proof_format": "residual-hypergraph-potential64-v1",
        "cases": [{"name": f"strip-{width:02d}-upper", "width": width, "corner": "upper",
                   "max_states": 50_000_000, "seconds": 1800}
                  for width in (8, 14, 15, 16, 9, 10, 11, 12, 13)],
        "corner_alternative_not_repeated": "16-left already independently checked unsafe",
        "all_timeouts_and_resource_failures_remain_unknown": True})
    python = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
    files["launch-config.json"] = encoded({
        "root": REMOTE, "name": "strip64-independent-potential-search",
        "cpu_count": 4, "virtual_memory_gib": 64, "max_seconds": 7200,
        "environment": {"PYTHONPATH": REMOTE + ":" + REMOTE + "/src:"
                        "/home/amax/xzq/connectplay-round10-20260905"},
        "command": [python, REMOTE + "/tools/run_strip_defense_batch.py",
                    REMOTE + "/matrix.json", REMOTE + "/results", "--workers", "4",
                    "--native", REMOTE + "/native/wide-residual"]})
    for name, raw in files.items():
        if name.endswith(".py"):
            ast.parse(raw, filename=name, feature_version=(3, 12))
    manifest = {"remote_root": REMOTE, "candidate_cpus": list(range(24, 32)),
                "files": {name: {"sha256": digest(raw), "bytes": len(raw)}
                          for name, raw in sorted(files.items())}}
    files["source-manifest.json"] = encoded(manifest)
    output = project / "certificates/defense-strip64-v2"
    output.mkdir()
    archive_path = output / "source.tar.gz"
    with archive_path.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, raw in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = len(raw), 0o644, 0
            if name == "native/wide-residual":
                member.mode = 0o755
            archive.addfile(member, io.BytesIO(raw))
    manifest["archive_sha256"] = digest(archive_path.read_bytes())
    with (output / "manifest.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
    print(json.dumps({"archive": str(archive_path), "sha256": manifest["archive_sha256"],
                      "bytes": archive_path.stat().st_size, "files": len(files)}))


if __name__ == "__main__":
    main()
