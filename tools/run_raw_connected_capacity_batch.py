"""Eight bounded raw searches for two newly proved connected target families."""

import gzip
import hashlib
import json
import os
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic

from connectplay.label_transport import permutation
from connectplay.raw_swap_transport import verify_raw_question
from connectplay.swap_transport import native_input, source_identity, verify_proposal


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)


def map_mask(mask, mapping):
    return sum(1 << mapping[i] for i in range(24) if mask >> i & 1)


def main():
    root = Path.cwd().resolve()
    if root != Path(__file__).resolve().parents[1] or not root.is_relative_to("/home/amax/xzq"):
        raise ValueError("new frozen xzq working directory required")
    started = monotonic()
    manifest = json.loads((root / "source-manifest.json").read_bytes())
    manifest_sha = sha(root / "source-manifest.json")
    matrix = json.loads((root / "matrix.json").read_bytes())
    guard = json.loads((root / "guard-config.json").read_bytes())
    if not any(row["identity"]["session"] == os.getsid(0) for row in guard["jobs"]):
        raise ValueError("raw batch is not in its registered guarded session")
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 4 or not set(cpus) <= set(range(40, 48)):
        raise ValueError("four measured idle assigned CPUs required")

    def unchanged():
        if sha(root / "source-manifest.json") != manifest_sha:
            raise ValueError("raw source manifest changed")
        for name, row in manifest["files"].items():
            if sha(root / name) != row["sha256"]:
                raise ValueError("frozen raw scientific source changed: " + name)

    def read(ref):
        path = root / ref["path"]
        if sha(path) != ref["sha256"]:
            raise ValueError("frozen raw source bytes changed")
        return path.read_bytes()

    unchanged()
    sources = [source_identity(*[read(row[role]) for role in ("release", "pool", "verification")],
                               row["expected"]) for row in matrix["sources"]]
    geometry = json.loads(gzip.decompress(read(matrix["geometry"])))
    questions = {}
    for case in matrix["cases"]:
        question = json.loads(read(case["question"]))
        verify_raw_question(question, geometry, matrix["geometry"]["sha256"], case["kind"],
                            sources[case["source_index"]]["source_targets"], case["source_index"])
        questions[case["name"]] = question
    output = root / "results"
    output.mkdir()
    write(output / "source-identities.json", sources)
    equivalent = matrix["kind_isomorphism"]
    transform = permutation(24, equivalent["kind0_to_kind1_label_bijection"])
    qc = [json.loads(read(next(row["question"] for row in matrix["controls"]
                              if row["source_index"] == 0 and row["kind"] == k)))
          for k in range(2)]
    counts = [Counter(row["mask"] for row in q["lines"]) for q in qc]
    if (Counter({map_mask(mask, transform): n for mask, n in counts[0].items()}) != counts[1]
            or [list(p) for p in sorted(counts[0].items())]
            != equivalent["kind0_mask_multiplicities"]
            or [list(p) for p in sorted(counts[1].items())]
            != equivalent["kind1_mask_multiplicities"]):
        raise ValueError("raw kind equivalence lost a true line multiplicity")
    controls = []
    for control in matrix["controls"]:
        question = json.loads(read(control["question"]))
        si = control["source_index"]
        verify_raw_question(question, geometry, matrix["geometry"]["sha256"], control["kind"],
                            sources[si]["source_targets"], si)
        swap = list(range(24))
        swap[0], swap[23] = swap[23], swap[0]
        data = native_input(24, question["source_targets"], question["lines"],
                            [list(range(24)), list(reversed(range(24))), swap])
        checked = subprocess.run([str(root / "native"), "--score-batch"], input=data,
                                 capture_output=True, timeout=5, check=True)
        rows = [json.loads(line) for line in checked.stdout.splitlines()]
        if len(rows) != 3:
            raise ValueError("raw controls omitted a complete mapping")
        for proposal in rows:
            report = verify_proposal(question, proposal, sources[si])
            if proposal["score"] != proposal["raw"]:
                raise ValueError("uniform native objective differs from raw union")
            controls.append({"source_index": si, "kind": control["kind"],
                             "proposal": proposal, "verification": report})
        if rows[0]["raw"] != control["expected_identity_raw"]:
            raise ValueError("frozen source identity capacity differs")
    write(output / "runtime-controls.json", {"verified": True, "controls": controls,
        "uniform_raw_objective": True, "new_rational_source_identities_verified": True})

    def worker(worker_index):
        results = []
        for case in matrix["cases"][worker_index::4]:
            case_started = monotonic()
            destination = output / case["name"]
            destination.mkdir()
            question = questions[case["name"]]
            command = ["taskset", "-c", str(cpus[worker_index]), str(root / "native"),
                "--search", str(root / case["native_input"]["path"]), "60", "100000000",
                str(case["random_seed"]), "97"]
            timeout = False
            with (destination / "native.jsonl").open("x") as log, \
                    (destination / "native.stderr").open("x") as err:
                process = subprocess.Popen(command, stdout=log, stderr=err, cwd=root,
                                           stdin=subprocess.DEVNULL)
                try:
                    process.wait(timeout=75)
                except subprocess.TimeoutExpired:
                    timeout = True
                    process.kill()
                    process.wait()
            row = {"name": case["name"], "source_index": case["source_index"],
                "kind": case["kind"], "seed": case["random_seed"], "cpu": cpus[worker_index],
                "exit_code": process.returncode, "timeout": timeout,
                "seconds": monotonic() - case_started, "status": "unknown_worker_failure",
                "no_threshold_is_not_an_exclusion": True}
            if process.returncode == 0:
                proposals = [json.loads(line) for line in
                             (destination / "native.jsonl").read_text().splitlines()]
                if (not proposals or proposals[-1]["event"] not in
                        ("threshold_proposal", "budget_exhausted")):
                    raise ValueError("no complete raw bounded termination record")
                reports = [verify_proposal(question, proposal, sources[case["source_index"]])
                           for proposal in proposals]
                if any(proposal["raw"] != proposal["score"] for proposal in proposals):
                    raise ValueError("raw native objective differs from literal real-line union")
                best = max(reports, key=lambda report: report["physical_score"]["raw"])
                write(destination / "verification.json", {"verified": True,
                    "question": case["question"], "source": matrix["sources"][case["source_index"]],
                    "native_sha256": sha(root / "native"), "proposals": reports,
                    "native_log_sha256": sha(destination / "native.jsonl")})
                row.update(status="safe_raw_capacity97_transport" if best["threshold_reached"]
                           else "bounded_raw_search_no97", best_raw=best["physical_score"]["raw"],
                           verified_proposals=len(reports),
                           evaluations=proposals[-1]["evaluations"],
                           verification_sha256=sha(destination / "verification.json"))
                if best["threshold_reached"]:
                    source_row = matrix["sources"][case["source_index"]]
                    certificate = json.loads(gzip.decompress(read(source_row["pool"])))
                    source_certificate = certificate["certificates"][0]
                    new_certificate = {"targets": best["targets"],
                        "checked_states": source_certificate["checked_states"],
                        "components": [{"cells": best["permutation"],
                                        "certificate": source_certificate}]}
                    pool = {"schema": "local-defense-pool-v1", "size": 24,
                        "certificates": [new_certificate], "source_transport": best,
                        "fresh_component_checker_replay_pending": True}
                    write(destination / "candidate-policy.json.gz", gzip.compress(
                        (json.dumps(pool, separators=(",", ":")) + "\n").encode(), mtime=0))
                    row["candidate_policy_sha256"] = sha(destination / "candidate-policy.json.gz")
            write(destination / "lifecycle.json", row)
            print(json.dumps(row), flush=True)
            results.append(row)
        return results

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = [row for rows in pool.map(worker, range(4)) for row in rows]
    unchanged()
    write(output / "batch.json", {"planned": len(matrix["cases"]),
        "completed": len(results), "results": results,
        "seconds": monotonic() - started, "source_manifest_sha256": manifest_sha,
        "verified_cases": sum(row["status"] != "unknown_worker_failure" for row in results),
        "unknown_cases": sum(row["status"] == "unknown_worker_failure" for row in results),
        "positive_raw97_cases": sum(row["status"] == "safe_raw_capacity97_transport"
                                    for row in results),
        "all_label_bijections_closed": False, "new_local_game_solve_performed": False})


if __name__ == "__main__":
    main()
