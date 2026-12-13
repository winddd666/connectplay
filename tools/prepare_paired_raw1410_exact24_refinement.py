"""Add nine cold-audited exact-24 attack types to the complete 1410 library."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from connectplay.block_residual import replay_residual
from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import enumerate_embeddings, targets_from_atoms
from tools.mine_paired_large_forcing_survivors import refined_incidence_key

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "certificates/defense-paired-safe-transport-v1/full-raw1410-refinement-v1"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exact_run", type=Path)
    parser.add_argument("exact_audit", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    args.output = args.output.resolve()
    exact_summary, exact_summary_sha = read_record(args.exact_run / "summary.json")
    exact_audit, exact_audit_sha = read_record(args.exact_audit / "audit.json")
    old_job, old_job_sha = read_record(SOURCE / "job.json.gz")
    old_summary, old_summary_sha = read_record(SOURCE / "run-local-r1/summary.json")
    old_audit, old_audit_sha = read_record(SOURCE / "independent-audit-r1/audit.json")
    if (
        exact_audit["run_summary_sha256"] != exact_summary_sha
        or exact_audit["status_counts"] != {"exact24_unsafe": 9}
        or not exact_audit["verified"]
        or exact_summary["source_job_sha256"] != old_job_sha
        or exact_summary["source_summary_sha256"] != old_summary_sha
        or exact_summary["source_audit_sha256"] != old_audit_sha
        or not old_audit["verified"]
    ):
        raise ValueError("exact24 or 1410-library source audit differs")
    audit_rows = {row["case_index"]: row for row in exact_audit["rows"]}
    args.output.mkdir(parents=True)
    (args.output / "source-replays").mkdir()
    new_types = []
    signatures = set()
    for row in exact_summary["rows"]:
        index = row["case_index"]
        source, source_sha = read_record(
            args.exact_run / row["result"], row["result_sha256"]
        )
        if (
            audit_rows[index]["result_sha256"] != source_sha
            or source["status"] != "exact24_unsafe"
            or not source["minimality_complete"]
        ):
            raise ValueError("exact24 source case is not fully audited")
        core = tuple(source["core_targets"])
        attack = source["attack"]
        states = replay_residual(24, core, attack["certificate"], False)
        if states != attack["checked_states"]:
            raise ValueError("source attack replay differs")
        signature = refined_incidence_key(core)
        if signature in signatures:
            raise ValueError("new exact24 source types are not distinct")
        signatures.add(signature)
        abstract = targets_from_atoms(signature)
        mappings = enumerate_embeddings(core, abstract)
        if len(mappings) != 1:
            raise ValueError("source-to-abstract incidence mapping is not unique")
        replay = {
            "schema": "connectplay-paired-raw1410-exact24-source-replay-v1",
            "verified": True,
            "case_index": index,
            "source_result_sha256": source_sha,
            "source_audit_sha256": audit_rows[index]["audit_sha256"],
            "source_targets": list(core),
            "source_attack": attack["certificate"],
            "checked_states": states,
            "minimality_defenses_replayed": len(source["minimality"]),
            "atom_counts": list(signature),
            "abstract_targets": list(abstract),
            "source_embedding": mappings[0],
            "transport": "Extend the incidence injection to a bijection of 24-cell boards.",
        }
        replay_path = args.output / "source-replays" / f"case-{index:02d}.json.gz"
        replay_sha = write_record(replay_path, replay)
        new_types.append(
            {
                "type_id": f"fresh-exact24-case-{index:02d}",
                "target_count": len(abstract),
                "atom_counts": list(signature),
                "abstract_targets": list(abstract),
                "union_library": "fresh_exact24_9",
                "source_replay": str(replay_path.relative_to(ROOT)),
                "source_replay_sha256": replay_sha,
                "checked_states": states,
                "source_case_index": index,
            }
        )
    old_signatures = {
        refined_incidence_key(tuple(row["abstract_targets"])) for row in old_job["types"]
    }
    if signatures & old_signatures or len(new_types) != 9:
        raise ValueError("new exact24 types overlap the complete 1410 library")
    library = {
        "schema": "connectplay-paired-raw1410-exact24-library-v1",
        "verified": True,
        "board_size": 24,
        "types": new_types,
        "types_count": len(new_types),
        "type_counts": dict(sorted(Counter(row["target_count"] for row in new_types).items())),
        "checked_states": sum(row["checked_states"] for row in new_types),
        "exact_run_summary_sha256": exact_summary_sha,
        "exact_cold_audit_sha256": exact_audit_sha,
        "tool_sha256": digest(Path(__file__)),
    }
    library_sha = write_record(args.output / "exact24-library.json.gz", library)
    tasks = []
    for row in old_summary["rows"]:
        if row["status"] != "incremental_sat":
            continue
        old_task = old_job["tasks"][row["case_index"]]
        proof_path = SOURCE / "run-local-r1" / row["proof"]
        proof, proof_sha = read_record(proof_path, row["proof_sha256"])
        model = {
            **old_task["full_union_model"],
            "model_targets": proof["model_targets"],
            "proof": str(proof_path.relative_to(ROOT)),
            "proof_sha256": proof_sha,
        }
        tasks.append(
            {
                **old_task,
                "task_index": len(tasks),
                "name": "exact24-" + old_task["name"],
                "full_union_model": model,
                "warm_type_remapping": list(range(1410)),
                "source_1410_case_index": row["case_index"],
            }
        )
    if len(tasks) != 9:
        raise ValueError("1410 closure survivor count differs")
    job = {
        "schema": "connectplay-paired-raw1410-exact24-refinement-job-v1",
        "types": old_job["types"] + new_types,
        "type_counts": {**old_job["type_counts"], "fresh_exact24": 9, "total": 1419},
        "tasks": tasks,
        "dependencies": old_job["dependencies"],
        "prior_types": old_job["prior_types"],
        "source_1410_job": str((SOURCE / "job.json.gz").relative_to(ROOT)),
        "source_1410_job_sha256": old_job_sha,
        "source_1410_summary_sha256": old_summary_sha,
        "source_1410_audit_sha256": old_audit_sha,
        "exact24_library": str((args.output / "exact24-library.json.gz").relative_to(ROOT)),
        "exact24_library_sha256": library_sha,
        "contract": "Every fresh model is separated against all 1419 types.",
        "boundary": "SAT is structural-library avoidance, not exact LocalGame safety.",
    }
    job_sha = write_record(args.output / "job.json.gz", job)
    print({"library_sha256": library_sha, "job_sha256": job_sha,
           "new_types": len(new_types), "tasks": len(tasks)}, flush=True)


if __name__ == "__main__":
    main()
