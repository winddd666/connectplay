"""Replay the 24-cell raw-core library and its complete 1410-type SAT closure.

This audit never imports the experiment runner. Learned incidences and all
terminal SAT models use the independent cold embedding implementation.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import z3

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from tools.analyze_paired_full_union_survivors import ROOT, digest
from tools.audit_paired_retry_forcing_types import cold_has_embedding, digest_value
from tools.prepare_paired_full_raw_library_refinement import enforce_local_envelope
from tools.run_four_batch_forcing_incremental_case import paired_solver


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    enforce_local_envelope()
    args.output.mkdir(exist_ok=True)
    job, job_sha = read_record(args.job, args.job_sha256)
    prior, prior_sha = read_record(ROOT / job["source_union_job"], job["source_union_job_sha256"])
    library, library_sha = read_record(ROOT / job["raw_library"], job["raw_library_sha256"])
    if (
        job["types"][:671] != prior["types"]
        or job["types"][671:] != library["types"]
        or len(job["types"]) != 1410
        or job["prior_types"] != prior["prior_types"]
        or job["dependencies"] != prior["dependencies"]
        or not library["verified"]
        or library["types_count"] != 739
        or library["board_size"] != 24
    ):
        raise ValueError("complete raw library source identity differs")
    raw_replays = []
    cached_path, original, original_sha = None, None, None
    for row in job["types"][671:]:
        source, source_sha = read_record(ROOT / row["source_replay"], row["source_replay_sha256"])
        identity = source["binding"]["source"]
        if identity["result_file"] != cached_path:
            original, original_sha = read_record(
                ROOT / identity["result_file"], identity["result_sha256"]
            )
            cached_path = identity["result_file"]
        if original_sha != identity["result_sha256"]:
            raise ValueError("cached source digest differs")
        core = original["search"]["cores"][identity["core_index"]]
        if (
            digest_value(core["attack"]) != identity["attack_sha256"]
            or core["targets"] != identity["targets"]
            or not cold_has_embedding(tuple(core["targets"]), tuple(row["abstract_targets"]))
        ):
            raise ValueError("raw source attack or incidence differs")
        states = replay_search_certificate(24, core["targets"], core["attack"], False)
        if states != source["checked_states"] or states != core["checked_states"]:
            raise ValueError("raw source replay count differs")
        raw_replays.append(
            {
                "type_id": row["type_id"],
                "states": states,
                "proof_sha256": source_sha,
                "original_sha256": original_sha,
            }
        )
    summary, summary_sha = read_record(args.run / "summary.json")
    if summary["job_sha256"] != job_sha or summary["cases"] != 10:
        raise ValueError("run identity or completeness differs")
    tasks = {task["task_index"]: task for task in job["tasks"]}
    results = []
    for row in summary["rows"]:
        index = row["case_index"]
        task = tasks[index]
        proof, proof_sha = read_record(args.run / row["proof"], row["proof_sha256"])
        binding = {"job_sha256": job_sha, "proof_sha256": proof_sha, "case_index": index}
        path = args.output / f"case-{index:02d}.json"
        if path.exists():
            replay, replay_sha = read_record(path)
            if replay["binding"] != binding or not replay["verified"]:
                raise ValueError("audit checkpoint differs")
        else:
            if proof["task_index"] != index or proof["job_sha256"] != job_sha:
                raise ValueError("case proof identity differs")
            solver, variables, pool, baseline_counts, source = paired_solver(task, job)
            if baseline_counts != proof["baseline_clause_counts"] or source != proof["source"]:
                raise ValueError("baseline reconstruction differs")
            pool_set = set(pool)
            seen = set()
            by_library = Counter()
            for clause_index, (type_index, family) in enumerate(proof["new_clauses"]):
                if type(type_index) is not int or type_index not in range(1410):
                    raise ValueError("invalid type index")
                key = type_index, tuple(family)
                abstract = tuple(job["types"][type_index]["abstract_targets"])
                if (
                    key in seen
                    or family != sorted(set(family))
                    or len(family) != len(abstract)
                    or not set(family) <= pool_set
                    or not cold_has_embedding(tuple(family), abstract)
                ):
                    raise ValueError("learned family is not an exact incidence copy")
                seen.add(key)
                by_library[job["types"][type_index]["union_library"]] += 1
                solver.assert_and_track(
                    z3.Or([z3.Not(variables[mask]) for mask in family]), z3.Bool(f"F{clause_index}")
                )
            if dict(sorted(by_library.items())) != proof["clauses_by_library"]:
                raise ValueError("library clause counts differ")
            if proof["status"] == "incremental_unsat":
                if proof["model_targets"] is not None or solver.check() != z3.unsat:
                    raise ValueError("UNSAT replay differs")
                model_size = None
                scanned = None
            elif proof["status"] == "incremental_sat":
                selected = proof["model_targets"]
                if selected != sorted(set(selected)) or not set(selected) <= pool_set:
                    raise ValueError("invalid terminal SAT model")
                solver.add([variables[m] if m in selected else z3.Not(variables[m]) for m in pool])
                if solver.check() != z3.sat:
                    raise ValueError("pinned terminal SAT model fails")
                for type_row in job["types"]:
                    if cold_has_embedding(tuple(selected), tuple(type_row["abstract_targets"])):
                        raise ValueError("terminal SAT model contains a forbidden type")
                model_size, scanned = len(selected), 1410
            else:
                raise ValueError("unknown result status")
            replay = {
                "binding": binding,
                "verified": True,
                "status": proof["status"],
                "checked_learned_clauses": len(seen),
                "clauses_by_library": dict(by_library),
                "model_targets": model_size,
                "terminal_types_rescanned": scanned,
            }
            replay_sha = write_record(path, replay)
        results.append({"case_index": index, "audit_sha256": replay_sha, **replay})
        print({"audited": len(results), "case": index, "status": replay["status"]}, flush=True)
    result = {
        "schema": "connectplay-paired-full-raw1410-cold-audit-v1",
        "verified": True,
        "job_sha256": job_sha,
        "run_summary_sha256": summary_sha,
        "source_union_job_sha256": prior_sha,
        "raw_library_sha256": library_sha,
        "raw_source_replays": raw_replays,
        "cases": len(results),
        "rows": results,
        "status_counts": dict(sorted(Counter(row["status"] for row in results).items())),
        "tool_sha256": digest(Path(__file__)),
        "boundary": job["boundary"],
    }
    sha = write_record(args.output / "audit.json", result)
    print({"audit_sha256": sha, "status_counts": result["status_counts"]}, flush=True)


if __name__ == "__main__":
    main()
