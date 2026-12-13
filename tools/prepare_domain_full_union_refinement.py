"""Freeze observed triple/four SAT cases for complete old267+new518 separation."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "certificates/defense-four-batch-forcing-incremental-v1"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source_path = BASE / "job-v1.json.gz"
    source, source_sha = read_record(source_path)
    known = {row["name"]: row for row in source["tasks"]}
    observed = {}
    for path in sorted(BASE.rglob("*.json.gz")):
        if "source" in path.parts or "full-union" in str(path) or "incremental-" not in path.name:
            continue
        try:
            proof, sha = read_record(path)
        except (ValueError, OSError):
            continue
        if proof.get("schema") != "connectplay-four-batch-incremental-screen-proof-v2" or proof.get(
            "domain"
        ) not in ("triple", "four"):
            continue
        name = proof["name"]
        if name not in known:
            raise ValueError("observed name not in original job")
        old = observed.get(name)
        if old and old[1]["status"] != proof["status"]:
            raise ValueError("conflicting observed verdicts")
        observed[name] = (path, proof, sha)
    tasks, carried = [], []
    for name, (path, proof, sha) in observed.items():
        binding = {"proof": str(path.relative_to(ROOT)), "proof_sha256": sha}
        if proof["status"] == "incremental_unsat":
            carried.append({"name": name, "domain": proof["domain"], **binding})
        elif proof["status"] == "incremental_sat":
            task = dict(known[name])
            task.update(source_incremental=binding, previous_rounds=proof["separation_rounds"])
            tasks.append(task)
    tasks.sort(key=lambda t: (t["previous_rounds"], t["domain"], t["name"]))
    for index, task in enumerate(tasks):
        task["source_task_index"] = task["task_index"]
        task["task_index"] = index
    union = []
    for label, rows in [("old267", source["prior_types"]), ("new518", source["types"])]:
        union.extend({**row, "union_library": label} for row in rows)
    job = {
        "schema": "connectplay-domain-full-union-job-v1",
        "source_job": str(source_path.relative_to(ROOT)),
        "source_job_sha256": source_sha,
        "dependencies": source["dependencies"],
        "library": source["library"],
        "prior_types": source["prior_types"],
        "types": union,
        "union_type_counts": {"old267": 267, "new518": 518, "total": 785},
        "tasks": tasks,
        "observed_unsat_not_rerun": carried,
        "scheduled_counts": dict(Counter(t["domain"] for t in tasks)),
        "contract": ("Every fresh model scans the ordered full 785 type union; "
                     "final SAT receives an independent full-union rescan."),
        "boundary": ("SAT is structural-library closure, not LocalGame safety. "
                     "Historical UNSAT remains sound by monotonicity; only locally observed "
                     "results are included, not a complete frontier census."),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    print({"job_sha256": write_record(args.output, job), "scheduled": job["scheduled_counts"]})


if __name__ == "__main__":
    main()
