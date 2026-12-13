"""Bounded acceptance checks for the exact novel-incidence cache supplement."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import time
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools import audit_novel_structural_forcing_screen as legacy
from tools.audit_novel_structural_forcing_cached import (
    _permutation_witness,
    _permuted_counts,
    audit_triple,
    cache_stats,
    incidence_equivalent_cached,
    validate_novel_clauses,
)
from tools.audit_novel_structural_forcing_resume import load_scope
from tools.audit_paired_structural_forcing import targets_from_atoms
from tools.audit_triple_structural_forcing import independent_triple_geometry


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_counts(counts: tuple[int, ...]) -> tuple[int, ...]:
    size = (len(counts) + 1).bit_length() - 1
    return min(
        _permuted_counts(counts, order)
        for order in itertools.permutations(range(size))
    )


def expect_rejected(rows, types, pool) -> None:
    try:
        validate_novel_clauses(rows, types, pool)
    except ValueError:
        return
    raise AssertionError("tampered compact clause was accepted")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")

    started = time.perf_counter()
    root = args.proofs.resolve(strict=True)
    _manifest, manifest_sha, _paired, tasks, dependencies = load_scope(root)

    # Exhaust the 128 binary-valued atom vectors for three targets.  Pairwise
    # comparison checks both positive permutations and negative incidences.
    vectors = [tuple((mask >> i) & 1 for i in range(7)) for mask in range(128)]
    canonical = [canonical_counts(counts) for counts in vectors]
    comparisons = 0
    for left_index, left in enumerate(vectors):
        for right_index, right in enumerate(vectors):
            expected = canonical[left_index] == canonical[right_index]
            actual = _permutation_witness(left, right) is not None
            if actual != expected:
                raise AssertionError("three-target exhaustive equivalence differs")
            comparisons += 1

    # These vectors have identical target sizes and pair intersections.  They
    # differ only in higher-order incidence, so profile pruning must fall
    # through to the final exact atom-vector equality and reject them.
    pair_only = (0, 0, 1, 0, 1, 1, 0)
    singleton_and_triple = (1, 1, 0, 1, 0, 0, 1)
    if _permutation_witness(pair_only, singleton_and_triple) is not None:
        raise AssertionError("higher-order incidence negative control was accepted")
    if incidence_equivalent_cached(
        targets_from_atoms(pair_only), targets_from_atoms(singleton_and_triple)
    ):
        raise AssertionError("public higher-order incidence control was accepted")

    smallest_index = min(
        range(len(tasks)), key=lambda index: tasks[index][0]["novel_clauses"]
    )
    task = tasks[smallest_index]
    case, _parent, source_row, _roots, screen_root_text, types = task
    proof, _proof_sha = read_record(
        Path(screen_root_text) / case["proof_file"], case["proof_file_sha256"]
    )
    _lines, pool = independent_triple_geometry(source_row)
    old_result = legacy.validate_novel_clauses(proof["novel_clauses"], types, pool)
    new_result = validate_novel_clauses(proof["novel_clauses"], types, pool)
    if old_result != new_result:
        raise AssertionError("small real clause validation differs")

    rows = proof["novel_clauses"]
    first_type, first_targets = rows[0]
    expect_rejected([rows[0], rows[0]], types, pool)
    expect_rejected([[first_type, list(reversed(first_targets))]], types, pool)
    repeated = list(first_targets)
    repeated[-1] = repeated[0]
    expect_rejected([[first_type, sorted(repeated)]], types, pool)
    outside = 1
    while outside in set(pool):
        outside <<= 1
    off_pool = list(first_targets)
    off_pool[-1] = outside
    expect_rejected([[first_type, sorted(off_pool)]], types, pool)

    incidence_mutation = None
    for replacement in pool:
        if replacement in first_targets:
            continue
        candidate = sorted((*first_targets[:-1], replacement))
        try:
            validate_novel_clauses([[first_type, candidate]], types, pool)
        except ValueError:
            incidence_mutation = candidate
            break
    if incidence_mutation is None:
        raise AssertionError("could not construct a real incidence negative control")

    audit_started = time.perf_counter()
    actual_row = audit_triple(task)
    audit_seconds = time.perf_counter() - audit_started
    expected_row = {
        key: case[key]
        for key in (
            "name",
            "domain",
            "status",
            "novel_clauses",
            "unsat_core_clauses",
        )
    }
    if actual_row != expected_row:
        raise AssertionError("small complete audit_triple result differs")

    report = {
        "schema": "connectplay-novel-incidence-cache-acceptance-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "dependencies": dependencies,
        "three_target_exhaustive": {
            "binary_atom_vectors": len(vectors),
            "ordered_pair_comparisons": comparisons,
            "matched_exact_canonical_decision": True,
        },
        "higher_order_negative": {
            "left_atom_counts": list(pair_only),
            "right_atom_counts": list(singleton_and_triple),
            "same_single_and_pair_profiles": True,
            "exact_atom_permutation_rejected": True,
        },
        "real_clause_controls": {
            "triple_index": smallest_index + 1,
            "name": case["name"],
            "clauses": len(rows),
            "old_new_validation_equal": True,
            "tamper_rejections": [
                "duplicate-row",
                "unsorted-targets",
                "duplicate-target",
                "off-pool-target",
                "changed-incidence",
            ],
        },
        "complete_small_audit": {
            "expected": expected_row,
            "actual": actual_row,
            "equal": True,
            "seconds": audit_seconds,
        },
        "cache_stats": cache_stats(),
        "elapsed_seconds": time.perf_counter() - started,
        "sources": {
            "acceptance": digest(Path(__file__)),
            "cached_wrapper": digest(
                Path("tools/audit_novel_structural_forcing_cached.py")
            ),
            "frozen_novel_auditor": digest(
                Path("tools/audit_novel_structural_forcing_screen.py")
            ),
            "frozen_incidence": digest(
                Path("tools/audit_paired_structural_forcing.py")
            ),
        },
        "boundary": (
            "The complete real-case control covers triple index 82 with 11 clauses. "
            "The long cases remain unaudited by this supplement until their ordinary "
            "audit_triple rows finish. The monkeypatch wrapper assumes one sequential "
            "task at a time in each process, as in ProcessPoolExecutor workers."
        ),
    }
    sha = write_record(args.output, report)
    print(json.dumps({"verified": True, "sha256": sha, "report": report}))


if __name__ == "__main__":
    main()
