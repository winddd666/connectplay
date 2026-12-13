"""Estimate current-model hits for minimized 48-cell-batch forcing types."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import targets_from_atoms
from tools.mine_paired_retry_forcing_types import has_embedding

ROOT = Path(__file__).resolve().parents[1]
EXPLORATION = ROOT / (
    "certificates/defense-four-batch-forcing-v1/exploration-v1/"
    "canonical-types.json.gz"
)
PARTIAL = ROOT / (
    "certificates/defense-four-batch-forcing-v1/prepared-resume-v3/"
    "accepted-partial-results.json.gz"
)
PAIRED = ROOT / (
    "certificates/defense-novel-structural-forcing-v1/screens-paired-triple-v2"
)
DEPTH7 = ROOT / "certificates/defense-structural-forcing-depth7-v1/proofs-v1"
FOUR_SCREEN = ROOT / (
    "certificates/defense-four-tile-defense-v1/exploratory-screen-v1/screen.json"
)
FOUR_TOP12 = ROOT / (
    "certificates/defense-four-tile-defense-v1/exact-probes-top12-v1/manifest.json"
)
FOUR_TOP12_AUDIT = ROOT / (
    "certificates/defense-four-tile-defense-v1/exact-probes-top12-v1/"
    "independent-audit-v1/audit.json"
)
FOUR_BATCH_AUDIT = ROOT / (
    "certificates/defense-four-tile-defense-v1/"
    "deployment-ranks13-899-v4/remote-run-r1/independent-audit-v1/audit.json"
)
FOUR_BATCH_RUN = ROOT / (
    "certificates/defense-four-tile-defense-v1/"
    "deployment-ranks13-899-v4/remote-run-r1/"
    "connectplay-four-tile-defense-v1-20260906-run-r1"
)


def first_hit(task: tuple[tuple[int, ...], list[tuple[int, ...]]]):
    pool, types = task
    started = time.monotonic()
    for index, abstract in enumerate(types):
        if has_embedding(pool, abstract):
            return index, time.monotonic() - started
    return None, time.monotonic() - started


def load_existing(exploration: dict) -> set[tuple[int, tuple[int, ...]]]:
    signatures = set()
    for source in exploration["existing_type_bundles"]:
        manifest_path = ROOT / source["manifest"]
        manifest, manifest_sha = read_record(manifest_path, source["manifest_sha256"])
        audit, audit_sha = read_record(ROOT / source["audit"], source["audit_sha256"])
        catalog_key = "types_file" if "types_file" in manifest else "forcing_types_file"
        digest_key = (
            "types_file_sha256"
            if "types_file_sha256" in manifest
            else "forcing_types_sha256"
        )
        catalog, catalog_sha = read_record(
            manifest_path.parent / manifest[catalog_key], manifest[digest_key]
        )
        if (
            manifest_sha != source["manifest_sha256"]
            or audit_sha != source["audit_sha256"]
            or audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != manifest_sha
            or catalog_sha != manifest[digest_key]
        ):
            raise ValueError("forcing baseline binding differs")
        signatures.update(
            (row["target_count"], tuple(row["atom_counts"]))
            for row in catalog["types"]
        )
    return signatures


def load_partial_types() -> tuple[list[dict], dict]:
    exploration, exploration_sha = read_record(EXPLORATION)
    partial, partial_sha = read_record(PARTIAL)
    if (
        partial.get("verified") is not True
        or partial.get("accepted_results") != 281
        or len(partial.get("results", [])) != 281
    ):
        raise ValueError("accepted partial forcing results differ")
    existing = load_existing(exploration)
    occurrences = Counter()
    for source in partial["results"]:
        result, _ = read_record(ROOT / source["result"], source["result_sha256"])
        if result.get("status") != "proved":
            raise ValueError("accepted partial forcing result is not proved")
        key = result["target_count"], tuple(result["atom_counts"])
        occurrences[key] += 1
    new_keys = sorted(key for key in occurrences if key not in existing)
    rows = [
        {
            "type_id": f"partial-{target_count}-{index:03d}",
            "target_count": target_count,
            "atom_counts": list(signature),
            "abstract_targets": list(targets_from_atoms(signature)),
        }
        for index, (target_count, signature) in enumerate(new_keys, 1)
    ]
    return rows, {
        "kind": "cold-accepted partial minimized-result census",
        "partial": str(PARTIAL.relative_to(ROOT)),
        "partial_sha256": partial_sha,
        "exploration": str(EXPLORATION.relative_to(ROOT)),
        "exploration_sha256": exploration_sha,
        "accepted_results": 281,
    }


def load_library_types(
    manifest_path: Path, audit_path: Path
) -> tuple[list[dict], dict]:
    manifest, manifest_sha = read_record(manifest_path)
    audit, audit_sha = read_record(audit_path)
    catalog, catalog_sha = read_record(
        manifest_path.parent / manifest["types_file"], manifest["types_file_sha256"]
    )
    if (
        manifest.get("schema")
        != "connectplay-four-batch-minimal-forcing-library-manifest-v1"
        or audit.get("verified") is not True
        or audit.get("proof_manifest_sha256") != manifest_sha
        or catalog_sha != manifest["types_file_sha256"]
    ):
        raise ValueError("final forcing library lacks its matching cold audit")
    rows = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "atom_counts": row["atom_counts"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in catalog["types"]
    ]
    return rows, {
        "kind": "cold-audited final minimized library",
        "manifest": str(manifest_path.relative_to(ROOT)),
        "manifest_sha256": manifest_sha,
        "audit": str(audit_path.relative_to(ROOT)),
        "audit_sha256": audit_sha,
        "catalog_sha256": catalog_sha,
    }


def current_models() -> tuple[dict[str, list[tuple[int, ...]]], dict]:
    paired_rows = []
    paired_files = []
    for path in sorted(PAIRED.glob("*.json.gz")):
        proof, proof_sha = read_record(path)
        if proof.get("domain") == "paired" and proof.get("status") == "novel_sat":
            paired_rows.append(tuple(proof["model_targets"]))
            paired_files.append(
                {"path": str(path.relative_to(ROOT)), "sha256": proof_sha}
            )
    if len(paired_rows) != 29:
        raise ValueError("expected 29 current paired SAT models")

    depth7, depth7_sha = read_record(DEPTH7 / "manifest.json")
    triple_rows = []
    triple_files = []
    for case in depth7["cases"]:
        if case["domain"] != "triple":
            continue
        proof_path = DEPTH7 / case["proof_file"]
        proof, proof_sha = read_record(proof_path, case["proof_file_sha256"])
        if proof.get("status") != "depth7_sat":
            raise ValueError("triple parent status differs")
        triple_rows.append(tuple(proof["model_targets"]))
        triple_files.append(
            {"path": str(proof_path.relative_to(ROOT)), "sha256": proof_sha}
        )
    if len(triple_rows) != 174:
        raise ValueError("expected 174 triple depth-seven SAT models")

    _screen, screen_sha = read_record(FOUR_SCREEN)
    top12, top12_sha = read_record(FOUR_TOP12)
    top12_audit, top12_audit_sha = read_record(FOUR_TOP12_AUDIT)
    batch_audit, batch_audit_sha = read_record(FOUR_BATCH_AUDIT)
    if (
        top12.get("status_counts")
        != {"excluded_local_games": 8, "unknown_template_time": 4}
        or top12_audit.get("verified") is not True
        or top12_audit.get("probe_manifest_sha256") != top12_sha
        or batch_audit.get("verified") is not True
        or batch_audit.get("status_counts")
        != {
            "excluded_local_games": 118,
            "unknown_local_budget": 1,
            "unknown_template_time": 768,
        }
    ):
        raise ValueError("four-tile exact audit identities differ")
    statuses = {case["rank"]: case["status"] for case in top12["cases"]}
    statuses.update({row["rank"]: row["status"] for row in batch_audit["rows"]})
    four_rows = []
    four_ranks = []
    four_model_files = []
    top12_by_rank = {case["rank"]: case for case in top12["cases"]}
    batch_by_rank = {row["rank"]: row for row in batch_audit["rows"]}
    remote_root = FOUR_BATCH_RUN
    for rank in range(1, 900):
        if statuses.get(rank) == "excluded_local_games":
            continue
        if rank <= 12:
            case = top12_by_rank[rank]
            result_path = FOUR_TOP12.parent / case["result_file"]
            expected_sha = case["result_sha256"]
        else:
            case = batch_by_rank[rank]
            result_path = remote_root / case["name"] / "result.json.gz"
            expected_sha = case["result_sha256"]
        result, result_sha = read_record(result_path, expected_sha)
        search = result["search"]
        unresolved = search.get("unresolved_selection")
        if (
            result_sha != expected_sha
            or search.get("status") != statuses[rank]
            or not isinstance(unresolved, dict)
            or set(unresolved) != {"0"}
            or not isinstance(unresolved["0"], list)
        ):
            raise ValueError("four-tile exact UNKNOWN residual model differs")
        four_rows.append(tuple(unresolved["0"]))
        four_ranks.append(rank)
        four_model_files.append(
            {"rank": rank, "path": str(result_path.relative_to(ROOT)), "sha256": result_sha}
        )
    if len(statuses) != 899 or len(four_rows) != 773:
        raise ValueError("expected exactly 773 current four-tile exact UNKNOWN rows")

    return {
        "paired_current29": paired_rows,
        "triple_depth7_174": triple_rows,
        "four_exact_unknown_773": four_rows,
    }, {
        "paired_model_files": paired_files,
        "triple_parent_manifest": str((DEPTH7 / "manifest.json").relative_to(ROOT)),
        "triple_parent_manifest_sha256": depth7_sha,
        "triple_model_files": triple_files,
        "four_screen": str(FOUR_SCREEN.relative_to(ROOT)),
        "four_screen_sha256": screen_sha,
        "four_top12_manifest": str(FOUR_TOP12.relative_to(ROOT)),
        "four_top12_manifest_sha256": top12_sha,
        "four_top12_audit": str(FOUR_TOP12_AUDIT.relative_to(ROOT)),
        "four_top12_audit_sha256": top12_audit_sha,
        "four_batch_audit": str(FOUR_BATCH_AUDIT.relative_to(ROOT)),
        "four_batch_audit_sha256": batch_audit_sha,
        "four_unknown_ranks": four_ranks,
        "four_residual_model_files": four_model_files,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--library-manifest", type=Path)
    parser.add_argument("--library-audit", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if (
        args.output.exists()
        or not 1 <= args.workers <= 2
        or ((args.library_manifest is None) != (args.library_audit is None))
    ):
        parser.error("new output, 1..2 workers, and both/neither library paths required")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.library_manifest is None:
        type_rows, type_source = load_partial_types()
    else:
        type_rows, type_source = load_library_types(
            args.library_manifest.resolve(strict=True),
            args.library_audit.resolve(strict=True),
        )
    types = [tuple(row["abstract_targets"]) for row in type_rows]
    domains, model_sources = current_models()
    domain_results = {}
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for domain, models in domains.items():
            started = time.monotonic()
            results = list(
                executor.map(
                    first_hit,
                    ((pool, types) for pool in models),
                    chunksize=1,
                )
            )
            elapsed = time.monotonic() - started
            hits = [index for index, _ in results]
            per_model = [seconds for _, seconds in results]
            domain_results[domain] = {
                "models": len(models),
                "models_with_a_hit": sum(index is not None for index in hits),
                "models_without_a_hit": sum(index is None for index in hits),
                "elapsed_seconds_two_worker_wall": round(elapsed, 6),
                "per_model_search_seconds": {
                    "minimum": round(min(per_model), 6),
                    "median": round(sorted(per_model)[len(per_model) // 2], 6),
                    "maximum": round(max(per_model), 6),
                    "sum": round(sum(per_model), 6),
                },
                "first_hit_by_target_count": dict(
                    sorted(
                        Counter(
                            type_rows[index]["target_count"]
                            for index in hits
                            if index is not None
                        ).items()
                    )
                ),
            }
            print(json.dumps({domain: domain_results[domain]}), flush=True)
    payload = {
        "schema": "connectplay-four-batch-screen-feasibility-estimate-v2",
        "scope": "first exact incidence hit on the current post-CEGAR residual SAT model",
        "type_source": type_source,
        "type_count": len(types),
        "type_counts": dict(sorted(Counter(row["target_count"] for row in type_rows).items())),
        "model_sources": model_sources,
        "domains": domain_results,
        "total_cases_for_iterative_screen": sum(len(rows) for rows in domains.values()),
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "A first-model hit is a workload and potential-impact estimate. "
        "It does not add clauses iteratively and cannot establish UNSAT.",
    }
    output_sha = write_record(args.output, payload)
    print(json.dumps({"output_sha256": output_sha}), flush=True)


if __name__ == "__main__":
    main()
