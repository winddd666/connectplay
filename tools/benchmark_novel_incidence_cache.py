"""Bounded benchmark for the exact novel-clause atom-incidence cache."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_novel_structural_forcing_cached import (
    _abstract_signature,
    _canonical_by_atom_counts,
    _permutation_witness,
    _profile,
    cache_stats,
    incidence_equivalent_cached,
)
from tools.audit_paired_structural_forcing import atom_counts, canonical_incidence


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sample", type=int, default=25)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.sample <= 100:
        parser.error("output must be new and sample must be 1..100")
    root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(root / "manifest.json")
    catalog, catalog_sha = read_record(
        Path(manifest["types_file"]), manifest["types_file_sha256"]
    )
    types = catalog["types"]
    triples = [case for case in manifest["cases"] if case["domain"] == "triple"]
    indices = (154, 162, 172, 173)
    inventories = []
    all_keys = set()
    selected_rows = None
    for index in indices:
        case = triples[index - 1]
        proof, proof_sha = read_record(root / case["proof_file"], case["proof_file_sha256"])
        rows = proof["novel_clauses"]
        counts = Counter(atom_counts(tuple(row[1])) for row in rows)
        all_keys.update(counts)
        most_common, multiplicity = counts.most_common(1)[0]
        inventories.append(
            {
                "triple_index": index,
                "name": case["name"],
                "status": case["status"],
                "proof_sha256": proof_sha,
                "clauses": len(rows),
                "unique_atom_count_keys": len(counts),
                "cache_hit_opportunities": len(rows) - len(counts),
                "within_case_hit_fraction": round(1 - len(counts) / len(rows), 6),
                "maximum_key_multiplicity": multiplicity,
            }
        )
        if index == 173:
            selected_rows = [row for row in rows if atom_counts(tuple(row[1])) == most_common][
                : args.sample
            ]
    if selected_rows is None or len(selected_rows) != args.sample:
        raise ValueError("benchmark sample differs")

    started = time.perf_counter()
    legacy_answers = []
    for type_index, target_list in selected_rows:
        actual = tuple(target_list)
        abstract = tuple(types[type_index]["abstract_targets"])
        legacy_answers.append(canonical_incidence(actual) == canonical_incidence(abstract))
    legacy_seconds = time.perf_counter() - started

    _canonical_by_atom_counts.clear()
    _abstract_signature.cache_clear()
    _permutation_witness.cache_clear()
    _profile.cache_clear()
    started = time.perf_counter()
    cached_answers = [
        incidence_equivalent_cached(
            tuple(target_list), tuple(types[type_index]["abstract_targets"])
        )
        for type_index, target_list in selected_rows
    ]
    cached_seconds = time.perf_counter() - started
    if legacy_answers != cached_answers or not all(cached_answers):
        raise ValueError("cached and frozen incidence decisions differ")

    report = {
        "schema": "connectplay-novel-incidence-cache-benchmark-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "types_file_sha256": catalog_sha,
        "indices": list(indices),
        "inventories": inventories,
        "combined_unique_atom_count_keys": len(all_keys),
        "combined_clauses": sum(row["clauses"] for row in inventories),
        "benchmark": {
            "case": 173,
            "sample_rows_sharing_one_atom_count_key": args.sample,
            "legacy_seconds": legacy_seconds,
            "cached_seconds": cached_seconds,
            "speedup": legacy_seconds / cached_seconds,
            "identical_decisions": True,
            "cache_stats": cache_stats(),
        },
        "equivalence": (
            "atom_counts records the multiplicity of every nonempty target-membership atom. "
            "A target permutation with byte-identical atom_counts gives a bijection inside "
            "each atom and is exactly the incidence isomorphism tested by the frozen canonical "
            "minimum plus independent embedding enumeration. Physical target tuples are still "
            "checked for sorting, uniqueness, and pool membership before this pure check."
        ),
        "recommendation": (
            "Import audit_triple from tools.audit_novel_structural_forcing_cached in a new "
            "resume wrapper. Its call signature and result match the frozen audit_triple. "
            "Keep workers persistent within a window so atom-count keys survive between cases."
        ),
        "boundary": (
            "This benchmark does not audit a complete long case and must not replace frozen "
            "case evidence until the returned row is produced and checked by the normal chain."
        ),
        "sources": {
            "cached_wrapper": digest(
                Path("tools/audit_novel_structural_forcing_cached.py")
            ),
            "frozen_novel_auditor": digest(
                Path("tools/audit_novel_structural_forcing_screen.py")
            ),
            "frozen_incidence": digest(
                Path("tools/audit_paired_structural_forcing.py")
            ),
            "benchmark": digest(Path(__file__)),
        },
    }
    sha = write_record(args.output, report)
    print(json.dumps({"verified": True, "sha256": sha, "benchmark": report["benchmark"]}))


if __name__ == "__main__":
    main()
