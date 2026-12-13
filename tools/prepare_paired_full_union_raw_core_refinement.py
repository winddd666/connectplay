"""Cold-replay eight actual attack cores and prepare a 679-type paired closure.

The extra types are exact 24-cell Maker wins, with explicit incidence
isomorphisms to their source attacks. No bounded minimality or transport to
larger blocks is claimed or needed by this paired 24-cell experiment.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import enumerate_embeddings, targets_from_atoms
from tools.analyze_paired_full_union_survivors import BASE, LARGE, ROOT, UNION, digest
from tools.audit_paired_retry_forcing_types import cold_has_embedding, digest_value
from tools.audit_paired_retry_forcing_types_checkpointed import load_catalog_metadata, stream_digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(exist_ok=True)
    (args.output / "core-audits").mkdir(exist_ok=True)
    analysis = BASE / "full-union-survivor-structure-v1"
    census, census_sha = read_record(analysis / "rescreen.json")
    models, models_sha = read_record(analysis / "models.json", census["models_sha256"])
    wanted = {row["task_index"] for row in census["rows"] if row["new_hit_indices"]}
    if wanted != {207, 310, 345, 415, 436, 493, 556, 585}:
        raise ValueError("raw hit scope differs")
    run, run_sha = read_record(LARGE / "cold-snapshot-r1/run.json")
    proofs = BASE / "remote-mining-r3/artifacts-r3/proofs-v1"
    manifest, manifest_sha = read_record(proofs / "manifest.json", run["retry_manifest_sha256"])
    catalog_path = proofs / manifest["types_file"]
    if stream_digest(catalog_path) != run["retry_catalog_sha256"]:
        raise ValueError("source catalog digest mismatch")
    catalog = load_catalog_metadata(catalog_path)
    retry_audit, retry_audit_sha = read_record(
        ROOT / catalog["source"]["retry_audit"], run["retry_source_audit_sha256"]
    )
    if not retry_audit["verified"]:
        raise ValueError("source attack audit failed")
    count = 0
    audited = []
    types = []
    for source in catalog["source"]["source_rows"]:
        result, result_sha = read_record(ROOT / source["result_file"], source["result_sha256"])
        for core_index, core in enumerate(result["search"]["cores"]):
            if len(core["targets"]) not in (9, 10):
                continue
            task_index = count
            count += 1
            if task_index not in wanted:
                continue
            identity = {
                "result_file": source["result_file"],
                "result_sha256": result_sha,
                "core_index": core_index,
                "targets": core["targets"],
                "checked_states": core["checked_states"],
                "attack_sha256": digest_value(core["attack"]),
            }
            old_screen, old_screen_sha = read_record(
                LARGE / f"cold-snapshot-r1/screens/screen-{task_index:03d}.json.gz"
            )
            screen, screen_sha = read_record(analysis / f"screens/screen-{task_index:03d}.json.gz")
            if digest_value(identity) != old_screen["candidate_sha256"]:
                raise ValueError("candidate identity differs")
            abstract = targets_from_atoms(tuple(old_screen["refined_incidence_key"]))
            binding = {
                "candidate_sha256": digest_value(identity),
                "source": identity,
                "source_screen_sha256": old_screen_sha,
                "rescreen_sha256": screen_sha,
                "models_sha256": models_sha,
            }
            audit_path = args.output / "core-audits" / f"core-{task_index:03d}.json.gz"
            if audit_path.exists():
                checked, checked_sha = read_record(audit_path)
                if checked["binding"] != binding:
                    raise ValueError("source replay checkpoint differs")
            else:
                states = replay_search_certificate(
                    24, core["targets"], core["attack"], defender=False
                )
                if states != core["checked_states"]:
                    raise ValueError("source attack state count differs")
                source_embeddings = enumerate_embeddings(tuple(core["targets"]), abstract)
                if len(source_embeddings) != 1:
                    raise ValueError("expected one exact source target family")
                embedding = source_embeddings[0]
                vertex_map = embedding["vertex_map"]
                if len(set(vertex_map)) != len(vertex_map):
                    raise ValueError("incidence map is not injective")
                for abstract_mask, actual_mask in zip(
                    abstract, embedding["edge_masks"], strict=True
                ):
                    image = sum(
                        1 << vertex_map[v]
                        for v in range(len(vertex_map))
                        if abstract_mask & (1 << v)
                    )
                    if image != actual_mask:
                        raise ValueError("independent explicit map check failed")
                # Equal-size 24-cell boards admit a full bijection on all neutral
                # vertices as well; therefore the checked source strategy transports.
                hits = [
                    i
                    for i, row in enumerate(models["cases"])
                    if cold_has_embedding(tuple(row["model_targets"]), abstract)
                ]
                if hits != screen["new_hit_indices"]:
                    raise ValueError("independent model embedding screen differs")
                checked = {
                    "schema": "connectplay-paired-raw-core-cold-replay-v1",
                    "binding": binding,
                    "verified": True,
                    "board_size": 24,
                    "attack": core["attack"],
                    "attack_format": core["attack"].get("format")
                    if isinstance(core["attack"], dict)
                    else "local-moves",
                    "checked_states": states,
                    "abstract_targets": list(abstract),
                    "source_embedding": embedding,
                    "model_hits": hits,
                    "transport": (
                        "Extend the checked incidence injection to a bijection of the two "
                        "24-cell boards; Maker and every Breaker response are preserved."
                    ),
                    "boundary": (
                        "Exact 24-cell attack; not a minimality claim or "
                        "a 36/48-cell transport proof."
                    ),
                }
                checked_sha = write_record(audit_path, checked)
            row = {
                "task_index": task_index,
                "type_id": f"raw24-{task_index:03d}",
                "target_count": len(abstract),
                "abstract_targets": list(abstract),
                "atom_counts": old_screen["refined_incidence_key"],
                "union_library": "new_raw24_8",
                "proof": str(audit_path.relative_to(ROOT)),
                "proof_sha256": checked_sha,
                "model_hits": checked["model_hits"],
            }
            types.append(row)
            audited.append(
                {
                    "task_index": task_index,
                    "checked_states": checked["checked_states"],
                    "model_hits": checked["model_hits"],
                    "audit_sha256": checked_sha,
                }
            )
            print(audited[-1], flush=True)
    if count != 750 or len(types) != 8:
        raise ValueError("source census differs")
    union, union_sha = read_record(UNION / "job.json.gz")
    tasks_by_name = {task["parent_case"]["name"]: task for task in union["tasks"]}
    tasks = []
    for model in models["cases"]:
        task = tasks_by_name[model["parent_name"]]
        tasks.append(
            {
                **task,
                "task_index": model["index"],
                "name": "raw24-" + task["name"],
                "full_union_model": model,
            }
        )
    summary = {
        "schema": "connectplay-paired-raw-core-source-audit-v1",
        "verified": True,
        "source_manifest_sha256": manifest_sha,
        "source_run_sha256": run_sha,
        "source_retry_audit_sha256": retry_audit_sha,
        "rescreen_sha256": census_sha,
        "models_sha256": models_sha,
        "cores": len(audited),
        "rows": audited,
        "checked_states": sum(row["checked_states"] for row in audited),
        "type_counts": dict(sorted(Counter(row["target_count"] for row in types).items())),
        "tool_sha256": digest(Path(__file__)),
    }
    summary_sha = write_record(args.output / "source-audit.json", summary)
    job = {
        "schema": "connectplay-paired-full-union-raw24-job-v1",
        "source_union_job_sha256": union_sha,
        "source_union_job": str((UNION / "job.json.gz").relative_to(ROOT)),
        "source_audit_sha256": summary_sha,
        "source_audit": str((args.output / "source-audit.json").relative_to(ROOT)),
        "dependencies": union["dependencies"],
        "prior_types": union["prior_types"],
        "types": union["types"] + types,
        "type_counts": {"old267": 267, "new404": 404, "raw24": 8, "total": 679},
        "tasks": tasks,
        "models_sha256": models_sha,
        "contract": (
            "Every fresh solver model is screened against all 679 types; "
            "stored union clauses are only a warm start."
        ),
        "boundary": (
            "SAT is full structural-library avoidance, not exact LocalGame safety. "
            "New404-dependent UNSAT awaits its full cold audit. "
            "Raw cores are exact 24-cell attacks only."
        ),
    }
    job_sha = write_record(args.output / "job.json.gz", job)
    print(
        {
            "source_audit_sha256": summary_sha,
            "job_sha256": job_sha,
            "checked_states": summary["checked_states"],
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
