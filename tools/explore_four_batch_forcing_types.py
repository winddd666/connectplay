"""Canonicalize the short Maker cores learned by the 48-cell exact batch."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import canonical_incidence

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BATCH = ROOT / (
    "certificates/defense-four-tile-defense-v1/"
    "deployment-ranks13-899-v4/remote-run-r1/"
    "connectplay-four-tile-defense-v1-20260906-run-r1"
)
DEFAULT_EXISTING = (
    (
        ROOT / "certificates/defense-paired-structural-forcing-v2/proofs-v1",
        ROOT / (
            "certificates/defense-paired-structural-forcing-v2/"
            "independent-audit-v1/audit.json"
        ),
    ),
    (
        ROOT / (
            "certificates/defense-paired-structural-forcing-depth5-v1/proofs-v1"
        ),
        ROOT / (
            "certificates/defense-paired-structural-forcing-depth5-v1/"
            "independent-audit-v1/audit.json"
        ),
    ),
    (
        ROOT / (
            "certificates/defense-paired-structural-forcing-depth6-v1/proofs-v2"
        ),
        ROOT / (
            "certificates/defense-paired-structural-forcing-depth6-v1/"
            "independent-audit-v1/audit.json"
        ),
    ),
    (
        ROOT / "certificates/defense-structural-forcing-depth7-v1/proofs-v1",
        ROOT / (
            "certificates/defense-structural-forcing-depth7-v1/"
            "independent-audit-v1/audit.json"
        ),
    ),
    (
        ROOT / "certificates/defense-novel-structural-forcing-v1/proofs-v1",
        ROOT / (
            "certificates/defense-novel-structural-forcing-v1/"
            "independent-audit-v1/audit.json"
        ),
    ),
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_task(targets: list[int]) -> tuple[int, ...]:
    return canonical_incidence(tuple(targets))


def load_existing_types() -> tuple[list[dict], dict[int, set[tuple[int, ...]]]]:
    bundles = []
    signatures: dict[int, set[tuple[int, ...]]] = {
        count: set() for count in range(3, 9)
    }
    for proof_root, audit_path in DEFAULT_EXISTING:
        manifest_path = proof_root / "manifest.json"
        manifest, manifest_sha = read_record(manifest_path)
        audit, audit_sha = read_record(audit_path)
        catalog_key = next(
            key for key in ("types_file", "forcing_types_file") if key in manifest
        )
        digest_key = next(
            key
            for key in ("types_file_sha256", "forcing_types_sha256")
            if key in manifest
        )
        catalog_path = proof_root / manifest[catalog_key]
        catalog, catalog_sha = read_record(catalog_path, manifest[digest_key])
        if (
            audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != manifest_sha
            or catalog_sha != manifest[digest_key]
        ):
            raise ValueError(f"unbound existing forcing bundle: {proof_root}")
        for row in catalog["types"]:
            count = row["target_count"]
            if count in signatures:
                signature = tuple(row["atom_counts"])
                if canonical_incidence(tuple(row["abstract_targets"])) != signature:
                    raise ValueError("existing forcing signature is not canonical")
                signatures[count].add(signature)
        bundles.append(
            {
                "manifest": str(manifest_path.relative_to(ROOT)),
                "manifest_sha256": manifest_sha,
                "audit": str(audit_path.relative_to(ROOT)),
                "audit_sha256": audit_sha,
                "catalog": str(catalog_path.relative_to(ROOT)),
                "catalog_sha256": catalog_sha,
            }
        )
    expected = {3: 2, 4: 10, 5: 30, 6: 94, 7: 175, 8: 0}
    actual = {count: len(rows) for count, rows in signatures.items()}
    if actual != expected:
        raise ValueError(f"existing forcing type counts differ: {actual}")
    return bundles, signatures


def load_batch(batch_root: Path) -> tuple[dict, list[dict]]:
    summary_path = batch_root / "batch-summary.json"
    summary, summary_sha = read_record(summary_path)
    if (
        summary.get("schema") != "connectplay-four-tile-cover-batch-v1"
        or summary.get("completed_cases") != 887
        or summary.get("all_exit_zero") is not True
        or summary.get("all_children_reaped") is not True
        or summary.get("source_unchanged") is not True
    ):
        raise ValueError("48-cell batch summary identity differs")
    directories = sorted(
        path
        for path in batch_root.glob("four-*")
        if path.is_dir()
        and (path / "result.json.gz").is_file()
        and (path / "verification.json").is_file()
    )
    if len(directories) != 887:
        raise ValueError("48-cell batch does not contain 887 result directories")
    status_counts = Counter()
    core_counts = Counter()
    selected_counts = Counter()
    selected = []
    result_index = []
    for directory in directories:
        result_path = directory / "result.json.gz"
        verification_path = directory / "verification.json"
        result, result_sha = read_record(result_path)
        verification, verification_sha = read_record(verification_path)
        status = result["search"]["status"]
        if (
            result.get("schema") != "connectplay-four-tile-cover-result-v1"
            or verification.get("schema")
            != "connectplay-four-tile-cover-verification-v1"
            or verification.get("verified") is not True
            or verification.get("result_sha256") != result_sha
            or verification.get("status") != status
        ):
            raise ValueError(f"unverified 48-cell result: {directory.name}")
        status_counts[status] += 1
        result_index.append(
            {
                "name": directory.name,
                "result": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
                "verification": str(verification_path.relative_to(ROOT)),
                "verification_sha256": verification_sha,
                "status": status,
            }
        )
        for core_index, core in enumerate(result["search"]["cores"]):
            target_count = len(core["targets"])
            core_counts[target_count] += 1
            if target_count not in range(4, 9):
                continue
            selected_counts[target_count] += 1
            selected.append(
                {
                    "name": directory.name,
                    "result": str(result_path.relative_to(ROOT)),
                    "result_sha256": result_sha,
                    "verification": str(verification_path.relative_to(ROOT)),
                    "verification_sha256": verification_sha,
                    "status": status,
                    "board_size": 48,
                    "core_index": core_index,
                    "targets": core["targets"],
                    "checked_states": core["checked_states"],
                }
            )
    expected_statuses = {
        "excluded_local_games": 118,
        "unknown_local_budget": 1,
        "unknown_template_time": 768,
    }
    if dict(sorted(status_counts.items())) != expected_statuses:
        raise ValueError("48-cell batch status counts differ")
    if sum(core_counts.values()) != 7939 or sum(selected_counts.values()) != 3135:
        raise ValueError("48-cell batch core counts differ")
    archive_path = batch_root.parent / "remote-run-r1.tar.gz"
    return {
        "root": str(batch_root.relative_to(ROOT)),
        "batch_summary": str(summary_path.relative_to(ROOT)),
        "batch_summary_sha256": summary_sha,
        "archive": str(archive_path.relative_to(ROOT)),
        "archive_sha256": digest(archive_path),
        "status_counts": expected_statuses,
        "all_core_target_count_histogram": {
            str(key): value for key, value in sorted(core_counts.items())
        },
        "selected_core_target_count_histogram": {
            str(key): value for key, value in sorted(selected_counts.items())
        },
        "cases": result_index,
    }, selected


def representative_ranking(row: dict) -> tuple:
    return (
        row["checked_states"],
        row["result"],
        row["core_index"],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--batch", type=Path, default=DEFAULT_BATCH)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 2:
        parser.error("a new output path and 1..2 workers are required")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    batch_root = args.batch.resolve(strict=True)
    bundles, existing = load_existing_types()
    source, cores = load_batch(batch_root)
    unique_targets = sorted({tuple(row["targets"]) for row in cores})
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        unique_signatures = list(
            executor.map(canonical_task, unique_targets, chunksize=1)
        )
    signature_by_targets = dict(zip(unique_targets, unique_signatures, strict=True))
    signatures = [signature_by_targets[tuple(row["targets"])] for row in cores]
    observed = Counter()
    observed_statuses: dict[tuple[int, tuple[int, ...]], Counter] = {}
    representatives = {}
    for row, signature in zip(cores, signatures, strict=True):
        key = len(row["targets"]), signature
        observed[key] += 1
        observed_statuses.setdefault(key, Counter())[row["status"]] += 1
        ranking = representative_ranking(row)
        if key not in representatives or ranking < representatives[key][0]:
            representatives[key] = ranking, row
    novel_keys = sorted(key for key in observed if key[1] not in existing[key[0]])
    rows = []
    for target_count, signature in novel_keys:
        _, representative = representatives[target_count, signature]
        rows.append(
            {
                "target_count": target_count,
                "union_cells": sum(signature),
                "atom_counts": list(signature),
                "observed_cores": observed[target_count, signature],
                "observed_statuses": dict(
                    sorted(observed_statuses[target_count, signature].items())
                ),
                "representative": representative,
            }
        )
    payload = {
        "schema": "connectplay-four-batch-forcing-type-exploration-v1",
        "scope": "canonical 4--8-target learned cores from all 887 batch results",
        "provisional": True,
        "batch_source": source,
        "existing_type_bundles": bundles,
        "existing_type_counts": {
            str(key): len(value) for key, value in existing.items()
        },
        "observed_distinct_type_counts": {
            str(count): len({signature for size, signature in observed if size == count})
            for count in range(4, 9)
        },
        "new_distinct_type_counts": dict(
            sorted(Counter(count for count, _ in novel_keys).items())
        ),
        "new_types": rows,
        "boundary": "This exploratory index binds producer verifications but awaits "
        "the independent batch audit and does not yet prove forcing trees.",
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    output_sha = write_record(args.output, payload)
    print(
        json.dumps(
            {
                "selected_cores": len(cores),
                "unique_labelled_families": len(unique_targets),
                "observed_distinct_type_counts": payload[
                    "observed_distinct_type_counts"
                ],
                "new_distinct_type_counts": payload["new_distinct_type_counts"],
                "output_sha256": output_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
