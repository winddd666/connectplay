"""Audit all 739 exact 24-cell raw types and prepare the 1410-type closure.

Each raw type has an immutable independent source-attack replay checkpoint.
Inclusion minimality is deliberately outside this paired-only contract.
"""

from __future__ import annotations

import argparse
import resource
import signal
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import enumerate_embeddings, targets_from_atoms
from tools.analyze_paired_full_union_survivors import BASE, LARGE, ROOT, UNION, digest
from tools.audit_paired_retry_forcing_types import digest_value
from tools.audit_paired_retry_forcing_types_checkpointed import load_catalog_metadata, stream_digest


def enforce_local_envelope():
    resource.setrlimit(resource.RLIMIT_AS, (8 << 30, 8 << 30))
    deadline = datetime.fromisoformat("2026-09-06T22:08:00+00:00").timestamp()
    if time.time() >= deadline:
        raise SystemExit("authorized computation window ended")
    signal.alarm(max(1, int(deadline - time.time())))


def immutable(path, value):
    if path.exists():
        old, sha = read_record(path)
        if old != value:
            raise ValueError(f"immutable identity differs: {path}")
        return sha
    return write_record(path, value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    enforce_local_envelope()
    args.output = args.output.resolve()
    args.output.mkdir(exist_ok=True)
    (args.output / "source-replays").mkdir(exist_ok=True)
    run, run_sha = read_record(LARGE / "cold-snapshot-r1/run.json")
    proofs = BASE / "remote-mining-r3/artifacts-r3/proofs-v1"
    manifest, manifest_sha = read_record(proofs / "manifest.json", run["retry_manifest_sha256"])
    catalog_path = proofs / manifest["types_file"]
    if stream_digest(catalog_path) != run["retry_catalog_sha256"]:
        raise ValueError("raw catalog digest differs")
    metadata = load_catalog_metadata(catalog_path)
    retry_audit, retry_audit_sha = read_record(
        ROOT / metadata["source"]["retry_audit"], run["retry_source_audit_sha256"]
    )
    if not retry_audit["verified"]:
        raise ValueError("retry source audit failed")
    groups = {}
    screens = {}
    for path in sorted((LARGE / "cold-snapshot-r1/screens").glob("screen-*.json.gz")):
        screen, sha = read_record(path)
        index = screen["task_index"]
        screens[index] = screen, sha
        groups.setdefault(tuple(screen["refined_incidence_key"]), []).append(index)
    if len(screens) != 750 or len(groups) != 739:
        raise ValueError("raw type census differs")
    representatives = {indices[0]: (key, indices) for key, indices in groups.items()}
    types = []
    count = 0
    for source in metadata["source"]["source_rows"]:
        original, source_sha = read_record(ROOT / source["result_file"], source["result_sha256"])
        for core_index, core in enumerate(original["search"]["cores"]):
            if len(core["targets"]) not in (9, 10):
                continue
            index = count
            count += 1
            if index not in representatives:
                continue
            atoms, group_indices = representatives[index]
            screen, screen_sha = screens[index]
            identity = {
                "result_file": source["result_file"],
                "result_sha256": source_sha,
                "core_index": core_index,
                "targets": core["targets"],
                "checked_states": core["checked_states"],
                "attack_sha256": digest_value(core["attack"]),
            }
            if digest_value(identity) != screen["candidate_sha256"]:
                raise ValueError("raw source identity differs")
            abstract = targets_from_atoms(atoms)
            binding = {
                "task_index": index,
                "candidate_sha256": digest_value(identity),
                "source": identity,
                "screen_sha256": screen_sha,
                "source_run_sha256": run_sha,
                "abstract_targets": list(abstract),
            }
            path = args.output / "source-replays" / f"raw-{index:03d}.json.gz"
            if path.exists():
                replay, replay_sha = read_record(path)
                if replay["binding"] != binding or not replay["verified"]:
                    raise ValueError("source replay resume identity differs")
            else:
                states = replay_search_certificate(24, core["targets"], core["attack"], False)
                if states != core["checked_states"]:
                    raise ValueError("raw source attack state count differs")
                maps = enumerate_embeddings(tuple(core["targets"]), abstract)
                if len(maps) != 1:
                    raise ValueError("source family isomorphism differs")
                mapping = maps[0]
                vertices = mapping["vertex_map"]
                if len(vertices) != len(set(vertices)) or any(v not in range(24) for v in vertices):
                    raise ValueError("source point injection differs")
                for abstract_mask, actual_mask in zip(abstract, mapping["edge_masks"], strict=True):
                    image = sum(
                        1 << vertices[v] for v in range(len(vertices)) if abstract_mask & (1 << v)
                    )
                    if image != actual_mask:
                        raise ValueError("independent point-image check differs")
                replay = {
                    "schema": "connectplay-paired-raw739-source-replay-v1",
                    "verified": True,
                    "binding": binding,
                    "checked_states": states,
                    "source_isomorphism": mapping,
                    "board_size": 24,
                    "transport": "Extend the point injection to a 24-cell bijection.",
                    "boundary": (
                        "Exact paired 24-cell Maker win; no larger-board or minimality claim."
                    ),
                }
                replay_sha = write_record(path, replay)
            types.append(
                {
                    "type_id": f"raw24-{index:03d}",
                    "target_count": len(abstract),
                    "atom_counts": list(atoms),
                    "abstract_targets": list(abstract),
                    "union_library": "raw739",
                    "raw_candidate_indices": group_indices,
                    "source_replay": str(path.relative_to(ROOT)),
                    "source_replay_sha256": replay_sha,
                    "checked_states": replay["checked_states"],
                }
            )
            if len(types) % 25 == 0:
                print({"audited_types": len(types), "last_raw_index": index}, flush=True)
    if count != 750 or len(types) != 739:
        raise ValueError("complete source census differs")
    library = {
        "schema": "connectplay-paired-raw739-cold-library-v1",
        "verified": True,
        "board_size": 24,
        "types": types,
        "types_count": 739,
        "raw_candidates": 750,
        "source_manifest_sha256": manifest_sha,
        "source_retry_audit_sha256": retry_audit_sha,
        "source_run_sha256": run_sha,
        "checked_states": sum(row["checked_states"] for row in types),
        "type_counts": dict(sorted(Counter(row["target_count"] for row in types).items())),
        "tool_sha256": digest(Path(__file__)),
        "boundary": "All raw types are independently replayed exact 24-cell Maker wins.",
    }
    library_sha = immutable(args.output / "raw739-library.json.gz", library)
    previous = BASE / "full-union-raw24-refinement-v1"
    previous_job, previous_job_sha = read_record(previous / "job.json.gz")
    previous_summary, previous_summary_sha = read_record(previous / "run-local-r1/summary.json")
    previous_audit, previous_audit_sha = read_record(previous / "independent-audit-r1/audit.json")
    if (
        not previous_audit["verified"]
        or previous_audit["run_summary_sha256"] != previous_summary_sha
    ):
        raise ValueError("previous 679-type closure is not cold audited")
    union, union_sha = read_record(UNION / "job.json.gz", previous_job["source_union_job_sha256"])
    all_types = union["types"] + types
    by_id = {row["type_id"]: i for i, row in enumerate(all_types)}
    if len(by_id) != 1410:
        raise ValueError("combined library IDs are not unique")
    remapping = [by_id[row["type_id"]] for row in previous_job["types"]]
    tasks = []
    for row in previous_summary["rows"]:
        if row["status"] != "incremental_sat":
            continue
        old_task = previous_job["tasks"][row["case_index"]]
        proof_path = previous / "run-local-r1" / row["proof"]
        proof, proof_sha = read_record(proof_path, row["proof_sha256"])
        old_model = old_task["full_union_model"]
        model = {
            **old_model,
            "model_targets": proof["model_targets"],
            "proof": str(proof_path.relative_to(ROOT)),
            "proof_sha256": proof_sha,
        }
        tasks.append(
            {
                **old_task,
                "task_index": len(tasks),
                "name": "fullraw-" + old_task["name"],
                "full_union_model": model,
                "warm_type_remapping": remapping,
            }
        )
    if len(tasks) != 10:
        raise ValueError("expected ten survivors of audited 679 closure")
    job = {
        "schema": "connectplay-paired-full-raw1410-job-v1",
        "types": all_types,
        "type_counts": {"old267": 267, "new404": 404, "raw739": 739, "total": 1410},
        "tasks": tasks,
        "dependencies": union["dependencies"],
        "prior_types": union["prior_types"],
        "source_union_job": str((UNION / "job.json.gz").relative_to(ROOT)),
        "source_union_job_sha256": union_sha,
        "raw_library": str((args.output / "raw739-library.json.gz").relative_to(ROOT)),
        "raw_library_sha256": library_sha,
        "previous_job_sha256": previous_job_sha,
        "previous_summary_sha256": previous_summary_sha,
        "previous_audit_sha256": previous_audit_sha,
        "contract": "Every fresh model is separated against the entire 1410-type library.",
        "boundary": (
            "SAT is structural-library avoidance, not LocalGame safety; "
            "new404-dependent UNSAT still awaits the new404 full cold audit. "
            "Raw types are exact 24-cell attacks only."
        ),
    }
    job_sha = immutable(args.output / "job.json.gz", job)
    print(
        {
            "raw_library_sha256": library_sha,
            "job_sha256": job_sha,
            "checked_states": library["checked_states"],
            "cases": len(tasks),
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
