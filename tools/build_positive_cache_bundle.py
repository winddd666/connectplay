"""Freeze four off/on cases, two complete positive sources, and the existing guard."""

import ast
import hashlib
import io
import json
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path

from connectplay.strip_defense import strip_targets, verify_strip_coverage

REMOTE = "/home/amax/xzq/connectplay-positive-cache-v1-20260906"
PYTHON = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def main():
    project = Path(__file__).resolve().parents[1]
    evidence = project / "certificates/defense-positive-cache-v1"
    output = evidence / "deployment-v2"
    files = {}
    python_sources = (
        "src/connectplay/__init__.py", "src/connectplay/game.py",
        "src/connectplay/block_search.py", "src/connectplay/block_native.py",
        "src/connectplay/wide_residual.py", "src/connectplay/strip_defense.py",
        "src/connectplay/positive_cache.py", "tools/prepare_positive_cache.py",
        "tools/run_positive_cache_case.py", "tools/run_positive_cache_batch.py",
        "tools/build_positive_cache_bundle.py", "tools/run_guarded_research.py",
    )
    for name in (*python_sources, "tools/local_game_positive_cache.cpp"):
        files[name] = (project / name).read_bytes()
    files["native/positive-cache"] = (evidence / "positive-cache-static-v1").read_bytes()
    frozen_guard = project / "certificates/defense-guard-v1/source/guard_research_jobs.py"
    files["guard.py"] = frozen_guard.read_bytes()
    if digest(files["guard.py"]) != (
        "8496f442e5406c2366c29fc6e2fd93a63e7724c095754f2f767ac1828002a6af"
    ):
        raise ValueError("existing frozen resource guard changed")

    original = json.loads((evidence / "source-manifest-local.json").read_bytes())
    sources = []
    for index, row in enumerate(original["sources"]):
        current = dict(row)
        for key, suffix in (("certificate", "certificate.json.gz"),
                            ("verification", "verification.json")):
            raw = (evidence / row[key]).read_bytes()
            if digest(raw) != row[key + "_sha256"]:
                raise ValueError("independently checked input changed")
            name = f"inputs/source-{index:02d}/{suffix}"
            files[name] = raw
            current[key] = name
        sources.append(current)
    files["positive-source-manifest.json"] = encode({
        "schema": "connectplay-positive-cache-sources-v1", "sources": sources})

    def case(width, enabled):
        targets = list(strip_targets(width, "upper"))
        if not verify_strip_coverage(width, targets)["complete"]:
            raise ValueError("frozen strip target family misses a real seven-line")
        return {"name": f"strip-{width:02d}-cache-{'on' if enabled else 'off'}",
                "width": width, "corner": "upper", "size": 4 * width,
                "targets": targets, "cache_enabled": enabled,
                "max_states": 50_000_000, "seconds": 300}

    negative = case(7, True)
    negative.update(name="control-7-upper-cache-on", max_states=100_000, seconds=30)
    files["matrix.json"] = encode({
        "schema": "connectplay-positive-cache-ablation-v1",
        "source_manifest": "positive-source-manifest.json",
        "native": {"path": "native/positive-cache",
                   "sha256": digest(files["native/positive-cache"]),
                   "source_sha256": digest(files["tools/local_game_positive_cache.cpp"]),
                   "static_linked": True},
        "cases": [case(width, enabled) for width in (9, 10) for enabled in (False, True)],
        "negative_control": negative,
        "source_positive_controls": "Fresh replay, then each full root game with cache enabled",
        "maximum_cache_rows": 1_999_999,
        "only_exact_empty_count_and_dense_edges_keys": True,
        "all_final_certificates_replayed_without_cache": True,
        "all_resource_exhaustion_remains_unknown": True,
    })
    files["launch-config.json"] = encode({
        "root": REMOTE, "name": "positive-cache-four-case-ablation", "cpu_count": 4,
        "virtual_memory_gib": 32, "max_seconds": 1800,
        "environment": {"PYTHONPATH": REMOTE + ":" + REMOTE + "/src:"
                        "/home/amax/xzq/connectplay-round10-20260905"},
        "command": [PYTHON, "-m", "tools.run_positive_cache_batch", REMOTE + "/matrix.json",
                    REMOTE + "/results", "--workers", "4"],
    })
    control_names = ("s118-c00498", "old-library-28")
    acceptance = {}
    for name in control_names:
        raw = (evidence / f"static-native-control-{name}/result.json").read_bytes()
        row = json.loads(raw)
        if (row["status"] != "safe" or not row["proof_checked"] or
                row["native_statistics"]["positive_cache_hits"] == 0):
            raise ValueError("a real full-proof cache control did not pass")
        for filename, expected in row["sources"].items():
            if digest(Path(filename).read_bytes()) != expected:
                raise ValueError("real native control source/input changed")
        if row["sources"].get(str(evidence / "positive-cache-static-v1")) != digest(
                files["native/positive-cache"]):
            raise ValueError("positive control did not test this static ELF")
        artifact = f"acceptance/{name}.json"
        files[artifact] = raw
        acceptance[name] = {"path": artifact, "sha256": digest(raw),
                            "replayed_states": row["replayed_states"],
                            "search_visited": row["native_statistics"][
                                "search_visited_before_certificate"]}
    xml = (evidence / "pytest-controls-v3.xml").read_bytes()
    suites = ET.fromstring(xml).iter("testsuite")
    test_count = 0
    for suite in suites:
        test_count += int(suite.attrib["tests"])
        if any(int(suite.attrib.get(key, 0)) for key in ("errors", "failures", "skipped")):
            raise ValueError("cache regression acceptance is incomplete")
    if test_count != 13:
        raise ValueError("unexpected control scope")
    files["acceptance/pytest-controls-v3.xml"] = xml
    files["acceptance/test_positive_cache.py"] = (
        project / "tests/test_positive_cache.py").read_bytes()
    files["acceptance/native-base.json"] = (evidence / "native-base.json").read_bytes()
    files["acceptance/static-small-controls.json"] = (
        evidence / "static-small-controls.json").read_bytes()
    static_small = json.loads(files["acceptance/static-small-controls.json"])
    if (not static_small["verified"] or static_small["native_sha256"] != digest(
            files["native/positive-cache"]) or static_small["native_source_sha256"] != digest(
            files["tools/local_game_positive_cache.cpp"])):
        raise ValueError("static small controls failed")
    files["acceptance/local-cache-setup.json"] = (
        evidence / "setup-local-2sources-v1/result.json").read_bytes()
    files["acceptance.json"] = encode({
        "verified": True, "cache_regression_tests": test_count,
        "real_positive_controls": acceptance,
        "frozen_native_source_sha256": digest(files["tools/local_game_positive_cache.cpp"]),
        "frozen_static_elf_sha256": digest(files["native/positive-cache"]),
        "final_checker_sha256": digest(files["src/connectplay/wide_residual.py"]),
        "guarded_replay_of_original_sources_required_again": True,
        "same_source_controls_do_not_measure_transfer_performance": True,
    })
    for name, raw in files.items():
        if name.endswith(".py"):
            ast.parse(raw, filename=name, feature_version=(3, 12))
    manifest = {"remote_root": REMOTE, "candidate_cpus": list(range(40, 48)),
                "resource_policy": {"cpu_count": 4, "per_process_virtual_gib": 32,
                                    "free_ram_floor_gib": 64, "free_disk_floor_gib": 8,
                                    "nice": 19, "hard_seconds": 1800,
                                    "absolute_stop_utc": "2026-09-06T00:59:00+00:00"},
                "launch_prefix": ["taskset", "-c", "40-47", PYTHON],
                "files": {name: {"sha256": digest(raw), "bytes": len(raw)}
                          for name, raw in sorted(files.items())}}
    files["source-manifest.json"] = encode(manifest)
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
    with (output / "manifest.json").open("xb") as stream:
        stream.write(encode(manifest))
    print(json.dumps({"archive": str(archive_path), "sha256": manifest["archive_sha256"],
                      "bytes": archive_path.stat().st_size, "files": len(files)}))


if __name__ == "__main__":
    main()
