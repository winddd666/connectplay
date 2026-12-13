"""Freeze the exact 192-case profile matrix and its existing guarded launcher."""

import argparse
import gzip
import hashlib
import json
import tarfile
from pathlib import Path

from connectplay.profile_geometry import digest, profile_matrix

ROOT = Path(__file__).resolve().parents[1]
REMOTE = "/home/amax/xzq/connectplay-profile-geometry-v1-20260906"
PYTHON = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
EXPECTED = (
    "3f1627229fa80d41f4fbc2ec5e5a711120b1f9d0df545b2bc3e1f9f2567b5212",
    "d876818bac6e970857eaa2ab48e893d7b3c3d6cd11043f3ef2548b18c6c4c83c",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return {"bytes": len(raw), "sha256": sha(raw)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    files, problems = {}, []
    prefix = ROOT / "certificates/defense-static-pairing-lp-v1/round11017-v1"
    for index, expected in enumerate(EXPECTED):
        source = prefix / f"geometry-{index:03d}/problem.json.gz"
        raw = source.read_bytes()
        if sha(raw) != expected:
            raise ValueError("source ability problem changed")
        problem = json.loads(gzip.decompress(raw))
        targets = problem["policy_targets"]
        if len(targets) != 11017 or any(
            not family or any(type(t) is not int or t <= 0 or t >> 24 or t.bit_count() < 2
                              for t in family) for family in targets
        ):
            raise ValueError("invalid frozen complete 24-label target abilities")
        problems.append(problem)
        name = f"inputs/source-problem-{index:03d}.json.gz"
        files[name] = write(output / name, raw)
    if problems[0]["policy_targets"] != problems[1]["policy_targets"]:
        raise ValueError("source geometry templates used different policy index orders")
    matrix = {
        "schema": "connectplay-profile-geometry-matrix-v1",
        "policy_problem": "inputs/source-problem-000.json.gz",
        "policy_problem_sha256": EXPECTED[0],
        "grouping_problem_sha256": list(EXPECTED),
        "policy_targets_sha256": digest(problems[0]["policy_targets"]),
        "policy_count": 11017,
        "profile_count": 24,
        "case_count": 192,
        "per_profile_stage_seconds": 60,
        "profiles": profile_matrix([problem["tiling"] for problem in problems]),
        "scope": "297 existing policy columns plus 6688 and 4032 literal transport abilities, "
            "in the exact source index order. The arithmetic bound does not assume literal "
            "safety. A finite positive needs separately admitted complete proof transport "
            "and a global physical coverage check. No new local game is solved.",
        "matrix_rule": "grouping=horizontal,horizontal-staggered; width=4; signs=[1,-1]; "
            "phases=[0,p], p=0..3; profile=[0,a,a+b], a,b=-3..3; first nonzero step "
            "positive; include all-zero; exclude [0,1,2]; deduplicate complete tiling",
    }
    files["matrix.json"] = write(output / "matrix.json", matrix)
    paths = [
        "src/connectplay/__init__.py", "src/connectplay/game.py",
        "src/connectplay/block_search.py", "src/connectplay/block_grouped.py",
        "src/connectplay/label_transport.py", "src/connectplay/profile_geometry.py",
        "tools/run_guarded_research.py", "tools/run_profile_geometry.py",
        "tools/run_profile_geometry_batch.py", "tools/check_profile_geometry_controls.py",
        "tools/prepare_profile_geometry.py", "tests/test_profile_geometry.py",
    ]
    for name in paths:
        files[name] = write(output / name, (ROOT / name).read_bytes())
    files["guard.py"] = write(output / "guard.py",
        (ROOT / "certificates/defense-guard-v1/source/guard_research_jobs.py").read_bytes())
    config = {"root": REMOTE, "name": "profile-geometry-192-v1", "cpu_count": 4,
        "max_seconds": 900, "virtual_memory_gib": 16,
        "command": [PYTHON, REMOTE + "/tools/run_profile_geometry_batch.py"],
        "environment": {"PYTHONPATH": REMOTE + "/src:/home/amax/xzq/connectplay-round10-20260905"}}
    files["launch-config.json"] = write(output / "launch-config.json", config)
    manifest = {"schema": "connectplay-profile-geometry-source-v1", "files": files}
    write(output / "source-manifest.json", manifest)
    archive = output / "source.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        for name in sorted([*files, "source-manifest.json"]):
            stream.add(output / name, arcname=name, recursive=False)
    archive_sha = sha(archive.read_bytes())
    template = (ROOT / "certificates/defense-static-pairing-lp-v1/deployment-v2/bootstrap.py")
    bootstrap = template.read_text()
    bootstrap = bootstrap.replace("connectplay-static-pairing-lp-v2-20260906",
                                  "connectplay-profile-geometry-v1-20260906")
    bootstrap = bootstrap.replace(
        "571bf9912be433949fe6977ddb78b5cf715bb226934a5701f9dc689f36e59ef6", archive_sha)
    bootstrap = bootstrap.replace("32,33,34,35,36,37,38,39", "40,41,42,43,44,45,46,47")
    bootstrap = bootstrap.replace("[32,33,34,35,36,37,38,39]", "[40,41,42,43,44,45,46,47]")
    if (REMOTE not in bootstrap or archive_sha not in bootstrap
            or "32,33,34,35,36,37,38,39" in bootstrap):
        raise ValueError("bootstrap identities did not freeze exactly")
    write(output / "bootstrap.py", bootstrap.encode())
    prepared = {"remote_root": REMOTE, "archive_sha256": archive_sha,
        "archive_bytes": archive.stat().st_size,
        "source_manifest_sha256": sha((output / "source-manifest.json").read_bytes()),
        "source_file_count": len(files), "matrix_sha256": files["matrix.json"]["sha256"],
        "bootstrap_sha256": sha(bootstrap.encode()), "profiles": 24, "cases": 192,
        "cpu_candidates": list(range(40, 48)), "hard_seconds": 900,
        "per_process_virtual_memory_gib": 16, "finish_before_beijing": "2026-09-06 08:30"}
    write(output / "prepared.json", prepared)
    print(json.dumps(prepared, indent=2))


if __name__ == "__main__":
    main()
