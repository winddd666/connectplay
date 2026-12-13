"""Freeze the independent 16-case raw97 label-capacity campaign."""

import argparse
import gzip
import hashlib
import json
import sys
import tarfile
from pathlib import Path

from connectplay.raw_swap_transport import make_raw_question, verify_raw_question
from connectplay.swap_transport import native_input, source_identity

ROOT = Path(__file__).resolve().parents[1]
REMOTE = "/home/amax/xzq/connectplay-raw-label-capacity-v1-20260906"
PYTHON = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
NATIVE_SHA = "bc3032e5de5361dccb5f4d13333e49d06ad7b95cd7c06ecf1e7dc79a511b9ef4"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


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

    parent = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"
    matrix_path = parent / "matrix.json"
    old = json.loads(matrix_path.read_bytes())
    sources, identities = [], []
    for row in old["sources"]:
        raws = []
        current = {"expected": row["expected"]}
        for role in ("release", "pool", "verification"):
            path = parent / row[role]["path"]
            raw = path.read_bytes()
            if sha(raw) != row[role]["sha256"]:
                raise ValueError("frozen original source changed")
            current[role] = write(row[role]["path"], raw)
            raws.append(raw)
        identities.append(source_identity(*raws, row["expected"]))
        sources.append(current)
    geometry_path = (ROOT / "certificates/defense-static-pairing-lp-v1/round11017-v1"
                     / "geometry-001/problem.json.gz")
    raw = geometry_path.read_bytes()
    if sha(raw) != "d876818bac6e970857eaa2ab48e893d7b3c3d6cd11043f3ef2548b18c6c4c83c":
        raise ValueError("exact raw physical source changed")
    geometry_ref = write("inputs/geometry.json.gz", raw)
    geometry = json.loads(gzip.decompress(raw))
    cases = []
    for source_index in range(4):
        for kind in range(2):
            seed_source = next(row for row in old["cases"]
                               if row["source_index"] == source_index and row["kind"] == kind)
            data = (parent / seed_source["native_input"]["path"]).read_bytes()
            if sha(data) != seed_source["native_input"]["sha256"]:
                raise ValueError("initial complete mappings changed")
            mappings = [list(map(int, line.split())) for line in data.decode().splitlines()[-1152:]]
            for seed in range(2):
                name = f"source-{source_index:03d}-kind-{kind}-seed-{seed}"
                question = make_raw_question(geometry, geometry_ref["sha256"], kind,
                    identities[source_index]["source_targets"], source_index)
                verify_raw_question(question, geometry, geometry_ref["sha256"], kind,
                    identities[source_index]["source_targets"], source_index)
                cases.append({"name": name, "source_index": source_index, "kind": kind,
                    "random_seed": 974013 + source_index * 1000 + kind * 100 + seed * 37,
                    "question": write(f"questions/{name}.json", question),
                    "native_input": write(f"questions/{name}.txt", native_input(24,
                        question["source_targets"], question["lines"], mappings)),
                    "seconds": 60, "max_evaluations": 100000000, "threshold": 97})
    matrix = {"schema": "connectplay-raw-label-capacity-matrix-v1", "geometry": geometry_ref,
        "sources": sources, "cases": cases, "workers": 4, "max_case_wall_seconds": 75,
        "physical_line_weights": "Every distinct actual seven-line has integer weight one",
        "capacity96_upper_bound_claimed": False, "dual_bound_claimed": False,
        "all_label_bijections_closed": False,
        "parent_seed_matrix_sha256": sha(matrix_path.read_bytes())}
    matrix_ref = write("matrix.json", matrix)
    loaded = {Path(module.__file__).resolve() for module in tuple(sys.modules.values())
              if getattr(module, "__file__", None)
              and Path(module.__file__).resolve().is_relative_to(ROOT / "src/connectplay")}
    loaded.update({Path(__file__).resolve(), ROOT / "tools/run_raw_label_capacity_batch.py",
                   ROOT / "tools/run_guarded_research.py",
                   ROOT / "tests/test_raw_swap_transport.py"})
    for path in sorted(loaded):
        write(str(path.relative_to(ROOT)), path.read_bytes())
    binary = (ROOT / "certificates/defense-arbitrary-label-v1/control-v2/price-label-swaps")
    raw = binary.read_bytes()
    if sha(raw) != NATIVE_SHA:
        raise ValueError("frozen native binary changed")
    write("native", raw)
    (output / "native").chmod(0o755)
    write("native-source.cpp", binary.with_name("price_label_swaps.cpp").read_bytes())
    write("guard.py", (ROOT / "certificates/defense-guard-v1/source/guard_research_jobs.py")
          .read_bytes())
    write("launch-config.json", {"root": REMOTE, "name": "raw-label-capacity97-v1",
        "cpu_count": 4, "virtual_memory_gib": 32, "max_seconds": 900,
        "command": [PYTHON, REMOTE + "/tools/run_raw_label_capacity_batch.py"],
        "environment": {"PYTHONPATH": REMOTE + "/src:/home/amax/xzq/connectplay-round10-20260905"}})
    manifest = {"schema": "connectplay-raw-label-capacity-source-v1", "files": files.copy()}
    write("source-manifest.json", manifest)
    archive = output / "source.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        for name in sorted(files):
            stream.add(output / name, arcname=name, recursive=False)
    archive_sha = sha(archive.read_bytes())
    template = (ROOT / "certificates/defense-static-pairing-lp-v1/deployment-v2/bootstrap.py")
    bootstrap = template.read_text().replace("connectplay-static-pairing-lp-v2-20260906",
                                           "connectplay-raw-label-capacity-v1-20260906")
    bootstrap = bootstrap.replace(
        "571bf9912be433949fe6977ddb78b5cf715bb226934a5701f9dc689f36e59ef6", archive_sha)
    bootstrap = bootstrap.replace("32,33,34,35,36,37,38,39", "40,41,42,43,44,45,46,47")
    bootstrap = bootstrap.replace("[32,33,34,35,36,37,38,39]", "[40,41,42,43,44,45,46,47]")
    bootstrap = bootstrap.replace("for n in ['tmp'",
                                  "(root/'native').chmod(0o755)\nfor n in ['tmp'")
    if REMOTE not in bootstrap or archive_sha not in bootstrap:
        raise ValueError("bootstrap was not exactly frozen")
    write("bootstrap.py", bootstrap.encode())
    prepared = {"root": REMOTE, "archive_sha256": archive_sha,
        "archive_bytes": archive.stat().st_size, "source_files": len(manifest["files"]),
        "matrix_sha256": matrix_ref["sha256"],
        "source_manifest_sha256": sha((output / "source-manifest.json").read_bytes()),
        "bootstrap_sha256": sha(bootstrap.encode()), "case_count": 16,
        "cpu_candidates": list(range(40, 48)), "guard_seconds": 900,
        "per_process_memory_gib": 32, "all_label_bijections_closed": False}
    write("prepared.json", prepared)
    print(json.dumps(prepared, indent=2))


if __name__ == "__main__":
    main()
