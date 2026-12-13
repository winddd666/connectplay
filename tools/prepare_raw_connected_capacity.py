"""Freeze eight raw97 label searches for the two new connected native strategies."""

import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import tarfile
from collections import Counter
from pathlib import Path

from connectplay.raw_swap_transport import make_raw_question, verify_raw_question
from connectplay.swap_transport import (
    independent_score,
    native_input,
    source_identity,
    verify_proposal,
)

ROOT = Path(__file__).resolve().parents[1]
REMOTE = "/home/amax/xzq/connectplay-raw-connected-capacity-v1-20260906"
PYTHON = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
NATIVE_SHA = "bc3032e5de5361dccb5f4d13333e49d06ad7b95cd7c06ecf1e7dc79a511b9ef4"
EXTRA_SHA = "5a0d23e04cb394f411ed10c058ff982fe0825d5e478106dd46c5f432d72ebea9"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def map_mask(mask, mapping):
    return sum(1 << mapping[i] for i in range(24) if mask >> i & 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    files = {}

    def write(name, value):
        raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + "\n").encode()
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        files[name] = {"sha256": sha(raw), "bytes": len(raw)}
        return {"path": name, **files[name]}

    extra_path = (ROOT / "certificates/defense-arbitrary-label-loop-independent-v1"
                  / "round11026-v2/extra6.json.gz")
    raw = extra_path.read_bytes()
    if sha(raw) != EXTRA_SHA:
        raise ValueError("exact released new native capability input changed")
    extra_ref = write("inputs/extra6.json.gz", raw)
    extra = json.loads(gzip.decompress(raw))
    selected = [extra["policies"][i] for i in (3, 4)]
    if [p["name"] for p in selected] != ["g0k1", "g1k0"]:
        raise ValueError("new connected strategy order differs")
    sources, identities = [], []
    for index, policy in enumerate(selected):
        raws = []
        expected = {"certificate_semantic_sha256": policy["certificate_semantic_sha256"]}
        current = {"name": policy["name"], "expected": expected,
                   "extra6_policy_index": policy["additional_column_index"]}
        for role, key in (("release", "release"), ("pool", "ordinary_pool"),
                          ("verification", "original_verification")):
            ref = policy[key]
            data = Path(ref["path"]).read_bytes()
            if sha(data) != ref["sha256"]:
                raise ValueError("complete newly proved source bytes changed")
            expected[role + "_sha256"] = ref["sha256"]
            suffix = "json.gz" if role == "pool" else "json"
            current[role] = write(f"inputs/source-{index:03d}-{role}.{suffix}", data)
            raws.append(data)
        identities.append(source_identity(*raws, expected))
        sources.append(current)
    geometry_path = (ROOT / "certificates/defense-static-pairing-lp-v1/round11017-v1"
                     / "geometry-001/problem.json.gz")
    raw = geometry_path.read_bytes()
    if sha(raw) != "d876818bac6e970857eaa2ab48e893d7b3c3d6cd11043f3ef2548b18c6c4c83c":
        raise ValueError("exact raw physical source changed")
    geometry_ref = write("inputs/geometry.json.gz", raw)
    geometry = json.loads(gzip.decompress(raw))
    seed_parent = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"
    seed_matrix_raw = (seed_parent / "matrix.json").read_bytes()
    seed_matrix = json.loads(seed_matrix_raw)
    seed_case = next(row for row in seed_matrix["cases"]
                     if row["source_index"] == 0 and row["kind"] == 0)
    data = (seed_parent / seed_case["native_input"]["path"]).read_bytes()
    if sha(data) != seed_case["native_input"]["sha256"]:
        raise ValueError("source-independent initial mapping list changed")
    mappings = [list(map(int, line.split())) for line in data.decode().splitlines()[-1152:]]
    if len(mappings) != 1152 or any(sorted(p) != list(range(24)) for p in mappings):
        raise ValueError("complete 24-label mappings required")
    controls, cases, questions = [], [], {}
    native = ROOT / "certificates/defense-arbitrary-label-v1/control-v2/price-label-swaps"
    if sha(native.read_bytes()) != NATIVE_SHA:
        raise ValueError("frozen previously accepted native binary changed")
    local_controls = []
    for si in range(2):
        for kind in range(2):
            q = make_raw_question(geometry, geometry_ref["sha256"], kind,
                                  identities[si]["source_targets"], si)
            verify_raw_question(q, geometry, geometry_ref["sha256"], kind,
                                identities[si]["source_targets"], si)
            questions[si, kind] = q
            identity_score = independent_score(q, q["source_targets"])["raw"]
            qref = write(f"questions/source-{si:03d}-kind-{kind}.json", q)
            controls.append({"source_index": si, "kind": kind, "question": qref,
                             "expected_identity_raw": identity_score})
            swap = list(range(24))
            swap[0], swap[23] = swap[23], swap[0]
            test = native_input(24, q["source_targets"], q["lines"],
                                [list(range(24)), list(reversed(range(24))), swap])
            answer = subprocess.run([str(native), "--score-batch"], input=test,
                                    capture_output=True, timeout=5, check=True)
            proposals = [json.loads(line) for line in answer.stdout.splitlines()]
            if len(proposals) != 3:
                raise ValueError("new-source native controls omitted a complete mapping")
            reports = [verify_proposal(q, proposal, identities[si]) for proposal in proposals]
            if any(p["score"] != p["raw"] for p in proposals):
                raise ValueError("new-source native raw objective differs")
            local_controls.append({"source_index": si, "kind": kind,
                                   "proposals": proposals, "reports": reports})
        q = questions[si, 0]
        qref = next(c["question"] for c in controls if c["source_index"] == si
                    and c["kind"] == 0)
        for seed in range(4):
            name = f"source-{si:03d}-kind-0-seed-{seed}"
            cases.append({"name": name, "source_index": si, "kind": 0,
                          "random_seed": 1974029 + si * 10000 + seed * 1009,
                          "question": qref,
                          "native_input": write(f"questions/{name}.txt", native_input(
                              24, q["source_targets"], q["lines"], mappings)),
                          "seconds": 60, "max_evaluations": 100000000, "threshold": 97})
    mapping = [(i + 12) % 24 for i in range(24)]
    before = Counter(row["mask"] for row in questions[0, 0]["lines"])
    after = Counter(row["mask"] for row in questions[0, 1]["lines"])
    mapped = Counter({map_mask(mask, mapping): count for mask, count in before.items()})
    if mapped != after:
        raise ValueError("raw kind isomorphism does not preserve full mask multiplicity")
    equivalence = {"kind0_to_kind1_label_bijection": mapping,
                   "kind0_mask_multiplicities": sorted(before.items()),
                   "kind1_mask_multiplicities": sorted(after.items()),
                   "equal_after_bijection": True,
                   "physical_real_line_count_each": sum(before.values()),
                   "all_permutations_raw_objective_equivalent": True,
                   "weighted_or_directional_equivalence_claimed": False}
    write("local-native-controls.json", {"verified": True, "controls": local_controls})
    matrix = {"schema": "connectplay-raw-connected-capacity-matrix-v1",
              "geometry": geometry_ref, "sources": sources, "cases": cases,
              "controls": controls, "workers": 4, "max_case_wall_seconds": 75,
              "kind_isomorphism": equivalence, "extra6": extra_ref,
              "physical_line_weights": "Every distinct actual seven-line has integer weight one",
              "capacity96_upper_bound_claimed": False, "dual_bound_claimed": False,
              "all_label_bijections_closed": False,
              "source_independent_mapping_origin": {
                  "matrix_sha256": sha(seed_matrix_raw),
                  "native_input_sha256": sha(data), "complete_mappings": 1152},
              "source_names": [p["name"] for p in selected]}
    matrix_ref = write("matrix.json", matrix)
    loaded = {Path(module.__file__).resolve() for module in tuple(sys.modules.values())
              if getattr(module, "__file__", None)
              and Path(module.__file__).resolve().is_relative_to(ROOT / "src/connectplay")}
    loaded.update({Path(__file__).resolve(), ROOT / "tools/run_raw_connected_capacity_batch.py",
                   ROOT / "tools/run_guarded_research.py"})
    for path in sorted(loaded):
        write(str(path.relative_to(ROOT)), path.read_bytes())
    write("native", native.read_bytes())
    (output / "native").chmod(0o755)
    write("native-source.cpp", native.with_name("price_label_swaps.cpp").read_bytes())
    write("guard.py", (ROOT / "certificates/defense-guard-v1/source/guard_research_jobs.py")
          .read_bytes())
    write("launch-config.json", {"root": REMOTE, "name": "raw-connected-capacity97-v1",
        "cpu_count": 4, "virtual_memory_gib": 32, "max_seconds": 600,
        "command": [PYTHON, REMOTE + "/tools/run_raw_connected_capacity_batch.py"],
        "environment": {"PYTHONPATH": REMOTE + "/src:/home/amax/xzq/connectplay-round10-20260905"}})
    manifest = {"schema": "connectplay-raw-connected-capacity-source-v1", "files": files.copy()}
    write("source-manifest.json", manifest)
    archive = output / "source.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        for name in sorted(files):
            stream.add(output / name, arcname=name, recursive=False)
    archive_sha = sha(archive.read_bytes())
    original = ROOT / "certificates/defense-raw-label-capacity-v1/deployment-v1/bootstrap.py"
    bootstrap = original.read_text().replace("connectplay-raw-label-capacity-v1-20260906",
                                             "connectplay-raw-connected-capacity-v1-20260906")
    bootstrap = bootstrap.replace(
        "23bf4fecb7c958f2b669645b69d234e29f29474ad221ae2332ecf40879bc29b0", archive_sha)
    bootstrap = bootstrap.replace("time.time()+900 >= 1788654600", "time.time()+610 >= 1788654900")
    bootstrap = bootstrap.replace("insufficient pre-08:30 authorization",
                                  "insufficient pre-08:35 task budget")
    if REMOTE not in bootstrap or archive_sha not in bootstrap or "1788654900" not in bootstrap:
        raise ValueError("bootstrap was not exactly frozen")
    write("bootstrap.py", bootstrap.encode())
    prepared = {"root": REMOTE, "archive_sha256": archive_sha,
        "archive_bytes": archive.stat().st_size, "source_files": len(manifest["files"]),
        "matrix_sha256": matrix_ref["sha256"],
        "source_manifest_sha256": sha((output / "source-manifest.json").read_bytes()),
        "bootstrap_sha256": sha(bootstrap.encode()), "case_count": 8,
        "source_names": matrix["source_names"], "cpu_candidates": list(range(40, 48)),
        "guard_seconds": 600, "per_process_memory_gib": 32,
        "task_deadline_utc": "2026-09-06T00:35:00Z", "all_label_bijections_closed": False}
    write("prepared.json", prepared)
    print(json.dumps(prepared, indent=2))


if __name__ == "__main__":
    main()
