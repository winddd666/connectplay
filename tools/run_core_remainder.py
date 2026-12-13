"""Bounded local exhaustive remainder matching with fresh ordinary component proofs."""

import argparse
import gzip
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

from connectplay.block_grouped import verify_defense
from connectplay.core_remainder import certificate, matching_count, native_input, verify_choice
from connectplay.label_transport import protected_lines, semantic_sha256
from connectplay.raw_swap_transport import make_raw_question

ROOT = Path(__file__).resolve().parents[1]
POOLS = {
    "g0k0": "6b4b60ea24deeb07fb43e039b24855092aa613ca943b989685d9d0e3bc3367a0",
    "g1k1": "0e919fd3ad5eb889442d31fe3290e30093ae7b56d24d50f174ac0e4ed49b4b44"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    start = time.monotonic()
    if time.time() + 300 > 1788655800:
        raise ValueError("less than five minutes before the 08:50 task cutoff")
    resource.setrlimit(resource.RLIMIT_AS, (16 * 1024**3, 16 * 1024**3))
    os.nice(19)
    for sub in ("tmp", "cache", "source", "inputs"):
        (output / sub).mkdir()
    env = dict(os.environ)
    env.update(TMPDIR=str(output / "tmp"), TMP=str(output / "tmp"),
               TEMP=str(output / "tmp"), XDG_CACHE_HOME=str(output / "cache"),
               PYTHONDONTWRITEBYTECODE="1")
    hashes = {}

    def write(name, value):
        data = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + "\n").encode()
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
        hashes[name] = {"sha256": sha(data), "bytes": len(data)}
        return {"path": name, **hashes[name]}

    binary = ROOT / "certificates/defense-core-remainder-v1/control-v1/native"
    binary_ref = write("native", binary.read_bytes())
    (output / "native").chmod(0o755)
    modules = {Path(m.__file__).resolve() for m in sys.modules.values()
               if getattr(m, "__file__", None)
               and Path(m.__file__).resolve().is_relative_to(ROOT / "src/connectplay")}
    modules.update((Path(__file__).resolve(), ROOT / "tools/core_remainder_matching.cpp",
                    ROOT / "tests/test_core_remainder.py"))
    for path in sorted(modules):
        write("source/" + str(path.relative_to(ROOT)), path.read_bytes())
    write("controls.xml", (ROOT / "certificates/defense-core-remainder-v1/control-v1/tests.xml")
          .read_bytes())
    geometry_path = (ROOT / "certificates/defense-static-pairing-lp-v1/round11017-v1"
                     / "geometry-001/problem.json.gz")
    geometry_raw = geometry_path.read_bytes()
    geometry_sha = sha(geometry_raw)
    if geometry_sha != "d876818bac6e970857eaa2ab48e893d7b3c3d6cd11043f3ef2548b18c6c4c83c":
        raise ValueError("actual two-kind geometry changed")
    geometry = json.loads(gzip.decompress(geometry_raw))
    geometry_ref = write("inputs/geometry.json.gz", geometry_raw)
    q = make_raw_question(geometry, geometry_sha, 0, [3], 0)
    write("inputs/physical-question.json", q)
    lines = [r["mask"] for r in q["lines"]]
    actual_lines = [tuple([*r["start"], r["direction"]]) for r in q["lines"]]
    seed_parent = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"
    seed_raw = (seed_parent / "matrix.json").read_bytes()
    seed_matrix = json.loads(seed_raw)
    seed_case = next(row for row in seed_matrix["cases"]
                     if row["source_index"] == 0 and row["kind"] == 0)
    seed_input = (seed_parent / seed_case["native_input"]["path"]).read_bytes()
    if sha(seed_input) != seed_case["native_input"]["sha256"]:
        raise ValueError("source-independent 1152 label mappings changed")
    full_mappings = [list(map(int, line.split()))
                     for line in seed_input.decode().splitlines()[-1152:]]
    if len(full_mappings) != 1152 or any(sorted(p) != list(range(24)) for p in full_mappings):
        raise ValueError("all 1152 complete label bijections are required")
    write("inputs/full-label-mappings.json", {"mappings": full_mappings,
        "source_matrix_sha256": sha(seed_raw), "source_native_input_sha256": sha(seed_input)})
    cases = []
    for name, expected in POOLS.items():
        parent = ROOT / "certificates/defense-pricing-components-v1" / name
        raw = (parent / "policy.json.gz").read_bytes()
        report_raw = (parent / "verification.json").read_bytes()
        report = json.loads(report_raw)
        pool = json.loads(gzip.decompress(raw))
        if (sha(raw) != expected or pool["size"] != 24 or len(pool["certificates"]) != 1
                or report["policy_file_sha256"] != expected or report["verified"] is not True):
            raise ValueError("source small-core decomposition changed")
        source = pool["certificates"][0]
        if semantic_sha256(source) != report["certificate_semantic_sha256"]:
            raise ValueError("entire small ordinary certificate changed")
        states = verify_defense(24, source)
        if states != report["component_checker_states"]:
            raise ValueError("fresh original component replay differs")
        component = source["components"][0]
        core = component["certificate"]
        size = len(component["cells"])
        if size != (12 if name == "g0k0" else 14):
            raise ValueError("exact core size or its neutral cell allocation differs")
        verify_defense(size, core)
        embeddings = [[mapping[i] for i in component["cells"]] for mapping in full_mappings]
        source_ref = write(f"{name}/source-policy.json.gz", raw)
        report_ref = write(f"{name}/source-verification.json", report_raw)
        core_ref = write(f"{name}/core.json", core)
        problem = {"schema": "connectplay-core-remainder-matching-problem-v1", "size": 24,
            "source_name": name, "source": source_ref, "source_verification": report_ref,
            "original_source_fresh_replayed_states": states, "core": core_ref,
            "original_core_cells": component["cells"], "core_size": size,
            "embeddings": embeddings, "full_label_mapping_count": 1152,
            "remaining_cells": 24 - size, "matching_count_per_embedding": matching_count(24 - size),
            "geometry": geometry_ref, "kind": 0, "cells": q["cells"],
            "lines": q["lines"], "threshold": 97,
            "new_target_family_is_not_identical_to_original_source": True,
            "all_core_embeddings_in_board_exhausted": False}
        write(f"{name}/problem.json", problem)
        write(f"{name}/native.input", native_input(24, lines, size, core["targets"], embeddings))
        cases.append((name, core, problem))
    frozen = write("prepared-manifest.json", {"files": hashes.copy(), "native": binary_ref})
    summaries = []
    for name, core, problem in cases:
        with (output / name / "native.input").open("rb") as source_input, \
                (output / name / "native.jsonl").open("x") as out, \
                (output / name / "native.stderr").open("x") as err:
            process = subprocess.Popen([str(output / "native"), "80"], stdin=source_input,
                stdout=out, stderr=err, cwd=output, env=env)
            timed_out = False
            try:
                process.wait(timeout=min(90, max(1, 290 - (time.monotonic() - start))))
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                process.wait()
        if process.returncode != 0:
            summaries.append({"name": name, "status": "unknown", "exit_code": process.returncode,
                              "timed_out": timed_out})
            continue
        proposals = [json.loads(line) for line in (output / name / "native.jsonl")
                     .read_text().splitlines()]
        terminal = proposals[-1]
        if terminal["event"] != "finished":
            raise ValueError("no finite-enumeration termination record")
        reports = []
        for index, proposal in enumerate(proposals[:-1]):
            if proposal["index"] != index:
                raise ValueError("an embedding was skipped or duplicated")
            checked = verify_choice(24, lines, core["targets"], problem["embeddings"], proposal)
            covered = {actual_lines[i] for i in checked["covered_line_indices"]}
            if covered != protected_lines(q["cells"], checked["targets"]):
                raise ValueError("two actual line-union algorithms differ")
            if (proposal["complete"] and proposal["evaluations"]
                    != problem["matching_count_per_embedding"]):
                raise ValueError("native omitted a remainder matching")
            reports.append(checked)
        complete = (terminal["complete"] and terminal["completed_embeddings"] == 1152
                    and len(reports) == 1152)
        if complete and terminal["evaluations"] != 1152 * problem["matching_count_per_embedding"]:
            raise ValueError("full matching counter differs")
        best = max(reports, key=lambda r: r["raw"])
        cert = certificate(24, core, best["core_cells"], best["pairs"])
        if cert["targets"] != best["targets"] or terminal["best_raw"] != best["raw"]:
            raise ValueError("new ordinary positive proof or best union differs")
        states = verify_defense(24, cert)
        out_pool = {"schema": "local-defense-pool-v1", "size": 24,
            "certificates": [cert], "source_core_semantic_sha256": semantic_sha256(core),
            "original_component_source": problem["source"],
            "new_remainder_matching": best["pairs"],
            "independent_complete_component_replay_states": states}
        pool_ref = write(f"{name}/best-policy.json.gz", gzip.compress(
            (json.dumps(out_pool, separators=(",", ":")) + "\n").encode(), mtime=0))
        write(f"{name}/verification.json", {"verified": True,
            "complete_actual_union_two_algorithms_checked": len(reports),
            "embedding_best_choices": reports, "best": best,
            "new_complete_component_proof_states": states, "pool": pool_ref,
            "native_log_sha256": sha((output / name / "native.jsonl").read_bytes()),
            "native_complete_enumeration_reported": complete,
            "global_defense_claimed": False, "all_safe_core_embeddings_closed": False})
        summaries.append({"name": name, "status": "finite_enumeration_complete" if complete
                          else "partial_unknown", "best_raw": best["raw"],
                          "best_embedding": best["embedding_index"],
                          "full_matching_evaluations": terminal["evaluations"],
                          "actual_union_sets_independently_checked": len(reports),
                          "threshold97_reached": best["raw"] >= 97,
                          "pool": pool_ref, "new_proof_states": states})
        print(json.dumps(summaries[-1]), flush=True)
    original = json.loads((output / frozen["path"]).read_bytes())
    for name, expected in original["files"].items():
        if sha((output / name).read_bytes()) != expected["sha256"]:
            raise ValueError("frozen scientific input changed while computing")
    write("summary.json", {"verified": True, "cases": summaries,
        "seconds": time.monotonic() - start, "local_native_child_processes_remaining": 0,
        "configured_max_native_seconds": 80, "configured_max_process_wall_seconds": 90,
        "whole_budget_seconds": 300, "native_sha256": binary_ref["sha256"],
        "source_manifest_sha256": frozen["sha256"], "all_source_evidence_preserved": True,
        "all_unrestricted_core_embeddings_closed": False})
    write("final-file-hashes.json", {"files": {
        str(p.relative_to(output)): {"sha256": sha(p.read_bytes()), "bytes": p.stat().st_size}
        for p in sorted(output.rglob("*")) if p.is_file()}})


if __name__ == "__main__":
    main()
