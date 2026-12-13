"""Prepare fresh-model refinement of 16 survivors with cold-audited large types."""

from __future__ import annotations

import argparse
import copy
import hashlib
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_large_forcing_checkpointed import ROOT, SURVIVORS, canonical

DEFAULT_JOB = ROOT / (
    "certificates/defense-paired-safe-transport-v1/combined-old267-new404-v1/job.json.gz"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("audit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--prior-job", type=Path, default=DEFAULT_JOB)
    args = parser.parse_args()
    original, original_sha = read_record(args.prior_job)
    survivors, survivors_sha = read_record(SURVIVORS)
    run, run_sha = read_record(args.snapshot / "run.json")
    screens, screens_sha = read_record(args.audit / "screen-audit.json")
    if (
        screens["identity"]["run_sha256"] != run_sha
        or not screens["result"]["verified"]
        or run["survivors_sha256"] != survivors_sha
        or len(original["types"]) != 404
        or len(original["prior_types"]) != 267
    ):
        raise ValueError("large refinement source identity differs")
    types = copy.deepcopy(original["prior_types"] + original["types"])
    known = {canonical(tuple(row["abstract_targets"])) for row in types}
    sources = []
    for path in sorted(args.audit.glob("item-*.json")):
        audit, audit_sha = read_record(path)
        if audit["result"]["status"] != "proved":
            continue
        identity = audit["identity"]
        if identity["run_sha256"] != run_sha or identity["screen_audit_sha256"] != screens_sha:
            raise ValueError("cold item source binding differs")
        index = identity["index"]
        source_path = args.snapshot / "minimized" / f"minimize-{index:03d}.json.gz"
        row, row_sha = read_record(source_path, identity["minimization_sha256"])
        key = tuple(row["atom_counts"])
        if not row["survivor_hit_indices"] or key in known:
            continue
        known.add(key)
        types.append(
            {
                "type_id": f"paired-large-{index:03d}",
                "target_count": row["target_count"],
                "atom_counts": row["atom_counts"],
                "abstract_targets": row["abstract_targets"],
            }
        )
        sources.append(
            {
                "index": index,
                "audit": str(path.resolve().relative_to(ROOT)),
                "audit_sha256": audit_sha,
                "minimization_sha256": row_sha,
            }
        )
    if not sources:
        raise ValueError("no cold-audited novel survivor-hitting candidates yet")
    survivor_names = {row["parent_name"] for row in survivors["cases"]}
    tasks = [
        copy.deepcopy(task)
        for task in original["tasks"]
        if task["parent_case"]["name"] in survivor_names
    ]
    if len(tasks) != 16:
        raise ValueError("expected sixteen reconstructed survivor cases")
    for index, task in enumerate(tasks):
        task["task_index"] = index
        task["name"] = f"large-{index:02d}-" + task["name"]
    payload = {
        "schema": "connectplay-four-batch-incremental-screen-job-v2",
        "scope": "fresh old267 + new404 + cold-audited partial large-type library on 16 survivors",
        "types": types,
        "full_library_separation": True,
        "prior267_separation_types": 267,
        "retry404_separation_types": 404,
        "prior_types": original["prior_types"],
        "dependencies": original["dependencies"],
        "tasks": tasks,
        "scheduled_counts": {"paired": 16},
        "large_type_audits": sources,
        "prior_job_sha256": original_sha,
        "survivors_sha256": survivors_sha,
        "miner_run_sha256": run_sha,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Partial large-type library. SAT is a template survivor only. "
        "UNSAT requires independent fresh-model proof replay and all library dependencies. "
        "The 404-type full cold audit is tracked separately.",
    }
    sha = write_record(args.output, payload)
    print(
        {
            "job_sha256": sha,
            "tasks": 16,
            "new_large_types": len(sources),
            "runner": "python -m tools.run_four_batch_forcing_incremental_case JOB NEW_PROOF "
            "--job-sha256 SHA --task-index INDEX",
        }
    )


if __name__ == "__main__":
    main()
