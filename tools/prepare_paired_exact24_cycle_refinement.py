"""Append one cold-audited exact24 cycle to a paired structural library."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

from connectplay.block_residual import replay_residual
from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import enumerate_embeddings, targets_from_atoms
from tools.mine_paired_large_forcing_survivors import refined_incidence_key

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_job", type=Path)
    parser.add_argument("source_run", type=Path)
    parser.add_argument("source_audit", type=Path)
    parser.add_argument("exact_run", type=Path)
    parser.add_argument("exact_audit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-job-sha256", required=True)
    parser.add_argument("--cycle", type=int, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.cycle < 2:
        parser.error("new output and cycle >= 2 required")
    args.output = args.output.resolve()
    old_job, old_job_sha = read_record(args.source_job, args.source_job_sha256)
    old_summary, old_summary_sha = read_record(args.source_run / "summary.json")
    old_audit, old_audit_sha = read_record(args.source_audit / "audit.json")
    exact_summary, exact_summary_sha = read_record(args.exact_run / "summary.json")
    exact_audit, exact_audit_sha = read_record(args.exact_audit / "audit.json")
    if (
        old_summary["job_sha256"] != old_job_sha
        or old_audit["run_summary_sha256"] != old_summary_sha
        or not old_audit["verified"]
        or exact_summary["source_job_sha256"] != old_job_sha
        or exact_summary["source_summary_sha256"] != old_summary_sha
        or exact_summary["source_audit_sha256"] != old_audit_sha
        or exact_audit["run_summary_sha256"] != exact_summary_sha
        or not exact_audit["verified"]
    ):
        raise ValueError("cycle inputs are not one audited chain")
    audit_rows = {row["case_index"]: row for row in exact_audit["rows"]}
    old_signatures = {
        refined_incidence_key(tuple(row["abstract_targets"])) for row in old_job["types"]
    }
    groups = defaultdict(list)
    sources = {}
    for row in exact_summary["rows"]:
        if row["status"] != "exact24_unsafe":
            continue
        source, source_sha = read_record(args.exact_run / row["result"], row["result_sha256"])
        if (
            audit_rows[row["case_index"]]["result_sha256"] != source_sha
            or not source["minimality_complete"]
        ):
            raise ValueError("exact24 source is not fully audited")
        signature = refined_incidence_key(tuple(source["core_targets"]))
        if signature in old_signatures:
            raise ValueError("a fresh model attack type was already in the source library")
        groups[signature].append(row["case_index"])
        sources[row["case_index"]] = source, source_sha
    if not groups:
        raise ValueError("cycle produced no new attack type")
    args.output.mkdir(parents=True)
    (args.output / "source-replays").mkdir()
    new_types = []
    for type_number, (signature, case_indices) in enumerate(sorted(groups.items())):
        index = case_indices[0]
        source, source_sha = sources[index]
        core = tuple(source["core_targets"])
        strategy = source["strategy"]
        states = replay_residual(24, core, strategy["certificate"], False)
        if states != strategy["checked_states"]:
            raise ValueError("source attack replay differs")
        abstract = targets_from_atoms(signature)
        mappings = enumerate_embeddings(core, abstract)
        if not mappings:
            raise ValueError("source incidence map is missing")
        replay = {"schema": "connectplay-paired-exact24-cycle-source-replay-v1",
                  "verified": True, "cycle": args.cycle,
                  "source_case_indices": case_indices,
                  "representative_case_index": index,
                  "source_result_sha256": source_sha,
                  "source_audit_sha256": audit_rows[index]["audit_sha256"],
                  "source_targets": list(core), "source_attack": strategy["certificate"],
                  "checked_states": states,
                  "minimality_defenses_replayed": len(source["minimality"]),
                  "atom_counts": list(signature), "abstract_targets": list(abstract),
                  "source_embedding": mappings[0],
                  "transport": "Extend the incidence injection to a 24-cell bijection."}
        replay_path = args.output / "source-replays" / f"type-{type_number:02d}.json.gz"
        replay_sha = write_record(replay_path, replay)
        new_types.append({"type_id": f"fresh-exact24-cycle-{args.cycle:02d}-{type_number:02d}",
                          "target_count": len(abstract), "atom_counts": list(signature),
                          "abstract_targets": list(abstract),
                          "union_library": f"fresh_exact24_cycle_{args.cycle:02d}",
                          "source_replay": str(replay_path.relative_to(ROOT)),
                          "source_replay_sha256": replay_sha, "checked_states": states,
                          "source_case_indices": case_indices})
    library = {"schema": "connectplay-paired-exact24-cycle-library-v1",
               "verified": True, "cycle": args.cycle, "board_size": 24,
               "types": new_types, "types_count": len(new_types),
               "type_counts": dict(sorted(Counter(r["target_count"] for r in new_types).items())),
               "checked_states": sum(r["checked_states"] for r in new_types),
               "exact_run_summary_sha256": exact_summary_sha,
               "exact_cold_audit_sha256": exact_audit_sha,
               "tool_sha256": digest(Path(__file__))}
    library_sha = write_record(args.output / "exact24-library.json.gz", library)
    tasks = []
    for row in old_summary["rows"]:
        if row["status"] != "incremental_sat":
            continue
        old_task = old_job["tasks"][row["case_index"]]
        proof_path = args.source_run / row["proof"]
        proof, proof_sha = read_record(proof_path, row["proof_sha256"])
        model = {**old_task["full_union_model"], "model_targets": proof["model_targets"],
                 "proof": str(proof_path.resolve().relative_to(ROOT)),
                 "proof_sha256": proof_sha}
        tasks.append({**old_task, "task_index": len(tasks),
                      "name": f"cycle{args.cycle:02d}-" + old_task["name"],
                      "full_union_model": model,
                      "warm_type_remapping": list(range(len(old_job["types"]))),
                      "source_case_index": row["case_index"]})
    total = len(old_job["types"]) + len(new_types)
    job = {"schema": "connectplay-paired-exact24-cycle-refinement-job-v1",
           "cycle": args.cycle, "types": old_job["types"] + new_types,
           "type_counts": {"total": total, "new_this_cycle": len(new_types)},
           "tasks": tasks, "dependencies": old_job["dependencies"],
           "prior_types": old_job["prior_types"],
           "source_job": str(args.source_job.resolve().relative_to(ROOT)),
           "source_job_sha256": old_job_sha,
           "source_summary_sha256": old_summary_sha,
           "source_audit_sha256": old_audit_sha,
           "exact24_library": str((args.output / "exact24-library.json.gz").relative_to(ROOT)),
           "exact24_library_sha256": library_sha,
           "contract": f"Every fresh model is separated against all {total} types.",
           "boundary": "SAT is structural-library avoidance, not exact LocalGame safety; new404 dependency boundary is inherited."}
    job_sha = write_record(args.output / "job.json.gz", job)
    print({"library_sha256": library_sha, "job_sha256": job_sha,
           "new_types": len(new_types), "total_types": total, "tasks": len(tasks)}, flush=True)


if __name__ == "__main__":
    main()
