"""Independently accept a completed 123-case full-union repair run.

This checker is read-only over the job, run, source libraries, and finalizer
manifest.  It publishes one new acceptance JSON with exclusive creation.
"""

from __future__ import annotations

import argparse
import collections
import copy
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
from typing import Any


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def load_gzip_json(path: Path) -> dict[str, Any]:
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"expected gzip JSON object: {path}")
    return value


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def checked_hash(project: Path, path: str, expected: str) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = project / candidate
    require(candidate.is_file(), f"missing bound file: {candidate}")
    require(digest(candidate) == expected, f"SHA-256 mismatch: {candidate}")
    return candidate


def verify_triplet(
    index: int,
    task: dict[str, Any],
    proof: dict[str, Any],
    audit: dict[str, Any],
    lifecycle: dict[str, Any],
    hashes: dict[str, str],
    job_sha256: str,
    types: list[dict[str, Any]],
) -> tuple[dict[str, Any], collections.Counter[str]]:
    identity = (index, task.get("domain"), task.get("name"))
    require(task.get("task_index") == index, f"job task index mismatch: {index}")
    require(
        (proof.get("task_index"), proof.get("domain"), proof.get("name")) == identity,
        f"proof identity mismatch: {index}",
    )
    require(proof.get("job_sha256") == job_sha256, f"proof job mismatch: {index}")
    require(
        proof.get("schema") == "connectplay-four-batch-incremental-screen-proof-v2",
        f"proof schema mismatch: {index}",
    )
    status = proof.get("status")
    require(status in {"incremental_sat", "incremental_unsat"}, f"bad status: {index}")
    require(
        proof.get("full_union_contract")
        == "Every fresh model scans the ordered full 785 type union; final SAT receives an independent full-union rescan.",
        f"full-union contract mismatch: {index}",
    )

    clauses = proof.get("new_clauses")
    require(isinstance(clauses, list), f"missing new clauses: {index}")
    by_type: collections.Counter[str] = collections.Counter()
    by_library: collections.Counter[str] = collections.Counter()
    for clause in clauses:
        require(
            isinstance(clause, list) and len(clause) == 2,
            f"malformed clause: {index}",
        )
        type_index, targets = clause
        require(
            isinstance(type_index, int) and 0 <= type_index < len(types),
            f"type index outside union: {index}",
        )
        require(
            isinstance(targets, list)
            and len(targets) == types[type_index].get("target_count")
            and len(set(targets)) == len(targets)
            and all(isinstance(target, int) and target > 0 for target in targets),
            f"invalid embedded targets: {index}",
        )
        by_type[str(types[type_index]["type_id"])] += 1
        by_library["old267" if type_index < 267 else "new518"] += 1
    require(
        dict(by_type) == proof.get("new_clauses_by_type"),
        f"per-type clause accounting mismatch: {index}",
    )
    require(
        dict(by_library) == proof.get("union_clauses_by_library"),
        f"per-library clause accounting mismatch: {index}",
    )

    if status == "incremental_sat":
        require(
            isinstance(proof.get("model_targets"), list)
            and len(proof["model_targets"]) > 0
            and proof.get("unsat_core") is None,
            f"SAT terminal payload mismatch: {index}",
        )
    else:
        require(
            proof.get("model_targets") is None
            and isinstance(proof.get("unsat_core"), list)
            and len(proof["unsat_core"]) > 0,
            f"UNSAT terminal payload mismatch: {index}",
        )

    require(audit.get("verified") is True, f"audit not verified: {index}")
    require(audit.get("job_sha256") == job_sha256, f"audit job mismatch: {index}")
    require(audit.get("proof_sha256") == hashes["proof"], f"audit proof mismatch: {index}")
    require(audit.get("union_types") == 785, f"audit union scope mismatch: {index}")
    require(
        audit.get("independent_terminal_full_union_rescan")
        is (status == "incremental_sat"),
        f"terminal rescan flag inconsistent with status: {index}",
    )
    require(
        audit.get("library_source_tree_cold_audits_hash_bound") is True,
        f"library cold-audit binding absent: {index}",
    )
    replay = audit.get("replay")
    require(isinstance(replay, dict), f"audit replay absent: {index}")
    require(
        (
            replay.get("task_index"),
            replay.get("domain"),
            replay.get("name"),
            replay.get("status"),
            replay.get("new_clauses"),
            replay.get("proof_sha256"),
        )
        == (
            index,
            proof.get("domain"),
            proof.get("name"),
            status,
            len(clauses),
            hashes["proof"],
        ),
        f"audit replay mismatch: {index}",
    )
    require(
        lifecycle
        == {
            "task_index": index,
            "name": proof.get("name"),
            "domain": proof.get("domain"),
            "status": status,
            "proof_sha256": hashes["proof"],
            "audit_sha256": hashes["audit"],
        },
        f"lifecycle mismatch: {index}",
    )
    return (
        {
            "task_index": index,
            "domain": proof["domain"],
            "name": proof["name"],
            "status": status,
            "proof_sha256": hashes["proof"],
            "audit_sha256": hashes["audit"],
            "lifecycle_sha256": hashes["lifecycle"],
            "new_clauses": len(clauses),
            "unsat_core_clauses": (
                len(proof["unsat_core"]) if status == "incremental_unsat" else None
            ),
        },
        by_library,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("final_manifest", type=Path)
    parser.add_argument("novel_terminal_audit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--novel-audit-sha256", required=True)
    args = parser.parse_args()

    project = Path.cwd().resolve()
    job_path = args.job.resolve()
    run_root = args.run_root.resolve()
    final_manifest_path = args.final_manifest.resolve()
    novel_audit_path = args.novel_terminal_audit.resolve()
    require(digest(job_path) == args.job_sha256, "job SHA-256 mismatch")
    require(
        digest(novel_audit_path) == args.novel_audit_sha256,
        "novel terminal audit SHA-256 mismatch",
    )

    job = load_gzip_json(job_path)
    manifest = load_json(final_manifest_path)
    novel_audit = load_json(novel_audit_path)
    tasks = job.get("tasks")
    types = job.get("types")
    prior_types = job.get("prior_types")
    require(job.get("schema") == "connectplay-domain-full-union-job-v1", "job schema")
    require(isinstance(tasks, list) and len(tasks) == 123, "job task count")
    require([task.get("task_index") for task in tasks] == list(range(123)), "job scope")
    require(isinstance(types, list) and len(types) == 785, "union type count")
    require(isinstance(prior_types, list) and len(prior_types) == 267, "old type count")
    require(
        [
            {key: value for key, value in item.items() if key != "union_library"}
            for item in types[:267]
        ]
        == prior_types
        and all(item.get("union_library") == "old267" for item in types[:267])
        and all(item.get("union_library") == "new518" for item in types[267:]),
        "ordered union library partition mismatch",
    )
    require(len({item.get("type_id") for item in types}) == 785, "duplicate union type")
    require(
        job.get("union_type_counts") == {"old267": 267, "new518": 518, "total": 785},
        "union counts",
    )
    domain_counts = collections.Counter(str(task.get("domain")) for task in tasks)
    require(dict(domain_counts) == {"triple": 113, "four": 10}, "task domains")

    dependency_specs = [
        (job["dependencies"]["prior_screen"], "manifest", "manifest_sha256"),
        (job["dependencies"]["prior_screen"], "parent_audit", "parent_audit_sha256"),
        (job["dependencies"]["prior_screen"]["prior_library"], "manifest", "manifest_sha256"),
        (job["dependencies"]["prior_screen"]["prior_library"], "audit", "audit_sha256"),
        (job["dependencies"]["prior_screen"]["prior_library"], "catalog", "catalog_sha256"),
        (job["dependencies"]["four_exact"], "top12_manifest", "top12_manifest_sha256"),
        (job["dependencies"]["four_exact"], "top12_audit", "top12_audit_sha256"),
        (job["dependencies"]["four_exact"], "ranks13_899_audit", "ranks13_899_audit_sha256"),
        (job["dependencies"]["roots"], "triple_source_screen", "triple_source_screen_sha256"),
        (job["library"], "manifest", "manifest_sha256"),
        (job["library"], "audit", "audit_sha256"),
        (job["library"], "catalog", "catalog_sha256"),
    ]
    dependency_bindings: list[dict[str, str]] = []
    for owner, path_key, hash_key in dependency_specs:
        path = checked_hash(project, owner[path_key], owner[hash_key])
        dependency_bindings.append(
            {"path": str(path.relative_to(project)), "sha256": owner[hash_key]}
        )

    old_audit = load_json(project / job["dependencies"]["prior_screen"]["prior_library"]["audit"])
    require(old_audit.get("verified") is True, "old267 audit not verified")
    require(old_audit.get("forcing_types") == 267, "old267 audit count")
    require(
        old_audit.get("proof_manifest_sha256")
        == job["dependencies"]["prior_screen"]["prior_library"]["manifest_sha256"]
        and old_audit.get("types_file_sha256")
        == job["dependencies"]["prior_screen"]["prior_library"]["catalog_sha256"],
        "old267 audit lineage",
    )
    new_audit = load_json(project / job["library"]["audit"])
    require(new_audit.get("verified") is True, "new518 audit not verified")
    require(new_audit.get("forcing_types") == 518, "new518 audit count")
    require(
        new_audit.get("proof_manifest_sha256") == job["library"]["manifest_sha256"]
        and new_audit.get("types_file_sha256") == job["library"]["catalog_sha256"]
        and new_audit.get("source_batch_audit_sha256")
        == job["dependencies"]["four_exact"]["ranks13_899_audit_sha256"],
        "new518 audit lineage",
    )
    require(novel_audit.get("verified") is True, "novel terminal audit not verified")
    require(novel_audit.get("audited_cases") == 235, "novel audit count")
    require(novel_audit.get("original_completed_cases") == 234, "novel original count")
    require(
        novel_audit.get("status_counts") == {"novel_sat": 186, "novel_unsat": 49}
        and novel_audit.get("domain_counts") == {"paired": 61, "triple": 174},
        "novel audit terminal accounting",
    )
    require(
        novel_audit.get("proof_manifest_sha256")
        == job["dependencies"]["prior_screen"]["manifest_sha256"],
        "novel terminal manifest binding",
    )
    require(
        novel_audit["dependencies"].get("library_audit_sha256")
        == job["dependencies"]["prior_screen"]["prior_library"]["audit_sha256"]
        and novel_audit["dependencies"].get("library_manifest_sha256")
        == job["dependencies"]["prior_screen"]["prior_library"]["manifest_sha256"]
        and novel_audit["dependencies"].get("types_file_sha256")
        == job["dependencies"]["prior_screen"]["prior_library"]["catalog_sha256"],
        "novel terminal library binding",
    )

    require(
        manifest.get("schema") == "connectplay-domain-full-union-repair-final-manifest-v1",
        "final manifest schema",
    )
    require(manifest.get("status") == "complete", "final manifest incomplete")
    require(manifest.get("producer_state") == "exited", "producer not cleanly exited")
    require(manifest.get("job_sha256") == args.job_sha256, "manifest job binding")
    require(manifest.get("expected_tasks") == 123, "manifest expected count")
    require(manifest.get("committed_triplets") == 123, "manifest committed count")
    require(manifest.get("missing") == [], "manifest missing tasks")
    rows = manifest.get("rows")
    require(isinstance(rows, list) and len(rows) == 123, "manifest rows")
    require([row.get("task_index") for row in rows] == list(range(123)), "manifest row scope")

    rebuilt_rows: list[dict[str, Any]] = []
    total_library_clauses: collections.Counter[str] = collections.Counter()
    source_bindings = 0
    for index, task in enumerate(tasks):
        paths = {
            "proof": run_root / "results" / f"{index:03d}.json.gz",
            "audit": run_root / "audits" / f"{index:03d}.json",
            "lifecycle": run_root / "lifecycles" / f"{index:03d}.json",
        }
        require(all(path.is_file() for path in paths.values()), f"missing triplet: {index}")
        hashes = {kind: digest(path) for kind, path in paths.items()}
        proof = load_gzip_json(paths["proof"])
        audit = load_json(paths["audit"])
        lifecycle = load_json(paths["lifecycle"])
        rebuilt, library_counts = verify_triplet(
            index, task, proof, audit, lifecycle, hashes, args.job_sha256, types
        )
        total_library_clauses.update(library_counts)
        rebuilt_rows.append(rebuilt)

        source_incremental = task.get("source_incremental")
        require(isinstance(source_incremental, dict), f"source incremental absent: {index}")
        checked_hash(
            project, source_incremental["proof"], source_incremental["proof_sha256"]
        )
        source_bindings += 1
        if task["domain"] == "triple":
            baseline = task["baseline_case"]
            baseline_path = (
                project
                / job["dependencies"]["roots"]["baseline_screen_root"]
                / baseline["proof_file"]
            )
            require(
                digest(baseline_path) == baseline["proof_file_sha256"],
                f"triple baseline binding: {index}",
            )
            require(
                proof["source"].get("baseline_proof")
                == str(baseline_path.relative_to(project))
                and proof["source"].get("baseline_proof_sha256")
                == baseline["proof_file_sha256"],
                f"triple output source binding: {index}",
            )
            source_bindings += 1
        else:
            checked_hash(project, task["exact_result"], task["exact_result_sha256"])
            require(
                proof["source"].get("exact_result") == task["exact_result"]
                and proof["source"].get("exact_result_sha256")
                == task["exact_result_sha256"]
                and proof["source"].get("rank") == task["rank"],
                f"four output source binding: {index}",
            )
            source_bindings += 1

        row = rows[index]
        require(
            row.get("task_index") == index
            and row.get("domain") == rebuilt["domain"]
            and row.get("name") == rebuilt["name"]
            and row.get("status") == rebuilt["status"]
            and row.get("proof_sha256") == rebuilt["proof_sha256"]
            and row.get("audit_sha256") == rebuilt["audit_sha256"]
            and row.get("lifecycle_sha256") == rebuilt["lifecycle_sha256"]
            and row.get("independent_terminal_full_union_rescan")
            is (rebuilt["status"] == "incremental_sat"),
            f"final manifest row mismatch: {index}",
        )

    status_counts = collections.Counter(row["status"] for row in rebuilt_rows)
    domain_status_counts = collections.Counter(
        (row["domain"], row["status"]) for row in rebuilt_rows
    )
    require(dict(status_counts) == manifest.get("status_counts"), "manifest status counts")
    require(dict(domain_counts) == manifest.get("domain_counts"), "manifest domain counts")
    unsat_rows = [row for row in rebuilt_rows if row["status"] == "incremental_unsat"]

    scope_hash = hashlib.sha256()
    for row in rebuilt_rows:
        scope_hash.update(
            json.dumps(row, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
        )

    negative_controls: dict[str, bool] = {}
    sample_task = tasks[0]
    sample_paths = {
        "proof": run_root / "results" / "000.json.gz",
        "audit": run_root / "audits" / "000.json",
        "lifecycle": run_root / "lifecycles" / "000.json",
    }
    sample_proof = load_gzip_json(sample_paths["proof"])
    sample_audit = load_json(sample_paths["audit"])
    sample_lifecycle = load_json(sample_paths["lifecycle"])
    sample_hashes = {kind: digest(path) for kind, path in sample_paths.items()}
    mutations = {
        "altered_proof_job_hash": ("proof", "job_sha256", "0" * 64),
        "altered_audit_proof_hash": ("audit", "proof_sha256", "0" * 64),
        "altered_lifecycle_status": ("lifecycle", "status", "incremental_unsat"),
    }
    for name, (which, key, value) in mutations.items():
        proof_copy = copy.deepcopy(sample_proof)
        audit_copy = copy.deepcopy(sample_audit)
        lifecycle_copy = copy.deepcopy(sample_lifecycle)
        {"proof": proof_copy, "audit": audit_copy, "lifecycle": lifecycle_copy}[which][key] = value
        try:
            verify_triplet(
                0,
                sample_task,
                proof_copy,
                audit_copy,
                lifecycle_copy,
                sample_hashes,
                args.job_sha256,
                types,
            )
        except ValueError:
            negative_controls[name] = True
        else:
            negative_controls[name] = False
    require(all(negative_controls.values()), "negative control accepted")

    output = {
        "schema": "connectplay-domain-full-union-repair-terminal-acceptance-v1",
        "recorded_utc": dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z"),
        "verified": True,
        "checker": {
            "path": str(Path(__file__).resolve().relative_to(project)),
            "sha256": digest(Path(__file__).resolve()),
        },
        "job": {"path": str(job_path.relative_to(project)), "sha256": args.job_sha256},
        "finalizer_manifest": {
            "path": str(final_manifest_path.relative_to(project)),
            "sha256": digest(final_manifest_path),
            "status": "complete",
            "producer_state": "exited",
        },
        "independent_rebuild": {
            "expected_tasks": 123,
            "committed_triplets": 123,
            "continuous_task_indices": True,
            "proof_hashes_verified": 123,
            "audit_hashes_verified": 123,
            "lifecycle_hashes_verified": 123,
            "audits_verified": 123,
            "terminal_full_union_rescans": status_counts["incremental_sat"],
            "independently_replayed_unsat_terminals": status_counts[
                "incremental_unsat"
            ],
            "library_source_tree_cold_audit_bindings": 123,
            "source_artifact_hash_bindings": source_bindings,
            "ordered_scope_sha256": scope_hash.hexdigest(),
            "domain_counts": dict(domain_counts),
            "status_counts": dict(status_counts),
            "domain_status_counts": {
                f"{domain}:{status}": count
                for (domain, status), count in sorted(domain_status_counts.items())
            },
            "union_type_counts": {"old267": 267, "new518": 518, "total": 785},
            "learned_union_clauses_by_library": dict(total_library_clauses),
            "unsat_cases": unsat_rows,
        },
        "source_library_bindings": {
            "old267": {
                "audit_sha256": job["dependencies"]["prior_screen"]["prior_library"]["audit_sha256"],
                "verified": True,
                "forcing_types": 267,
            },
            "new518": {
                "audit_sha256": job["library"]["audit_sha256"],
                "verified": True,
                "forcing_types": 518,
            },
            "all_unsat_case_audits_bind_source_tree_cold_audits": True,
            "dependency_artifacts": dependency_bindings,
        },
        "novel235_terminal_audit": {
            "path": str(novel_audit_path.relative_to(project)),
            "sha256": args.novel_audit_sha256,
            "verified": True,
            "audited_cases": 235,
            "original_checkpoints": 234,
            "supplemental_exact_cached_checker_cases": 1,
            "status_counts": {"novel_sat": 186, "novel_unsat": 49},
            "domain_counts": {"paired": 61, "triple": 174},
        },
        "negative_controls": negative_controls,
        "boundary": (
            "This accepts the complete 123-task repair run against the audited ordered "
            "785-type structural library. The 117 SAT terminals are structural survivors, "
            "not LocalGame defenses. The six UNSAT terminals are structural exclusions "
            "whose source-library cold-audit bindings were verified. This is not a complete "
            "frontier census and does not settle G7."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(output, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "sha256": digest(args.output),
                "status_counts": dict(status_counts),
                "scope_sha256": scope_hash.hexdigest(),
                "verified": True,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
