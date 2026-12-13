"""Estimate new 48-cell core-type hits on current structural SAT models."""

from __future__ import annotations

import argparse
import hashlib
import json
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
PAIRED = ROOT / (
    "certificates/defense-novel-structural-forcing-v1/screens-paired-triple-v2"
)
DEPTH7 = ROOT / "certificates/defense-structural-forcing-depth7-v1/proofs-v1"
FOUR = ROOT / (
    "certificates/defense-four-tile-defense-v1/exploratory-screen-v1/screen.json"
)


def first_hit(task: tuple[tuple[int, ...], list[tuple[int, ...]]]):
    pool, types = task
    for index, abstract in enumerate(types):
        if has_embedding(pool, abstract):
            return index
    return None


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 2:
        parser.error("a new output path and 1..2 workers are required")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    exploration, exploration_sha = read_record(EXPLORATION)
    type_rows = exploration["new_types"]
    types = [
        targets_from_atoms(tuple(row["atom_counts"]))
        for row in type_rows
    ]
    paired_rows = []
    paired_files = []
    for path in sorted(PAIRED.glob("*.json.gz")):
        proof, proof_sha = read_record(path)
        if proof["domain"] == "paired" and proof["status"] == "novel_sat":
            paired_rows.append(tuple(proof["model_targets"]))
            paired_files.append(
                {"path": str(path.relative_to(ROOT)), "sha256": proof_sha}
            )
    if len(paired_rows) != 29:
        raise ValueError("expected 29 current paired novel-library SAT models")
    depth7_manifest, depth7_sha = read_record(DEPTH7 / "manifest.json")
    triple_rows = []
    triple_files = []
    for case in depth7_manifest["cases"]:
        if case["domain"] != "triple":
            continue
        path = DEPTH7 / case["proof_file"]
        proof, proof_sha = read_record(path, case["proof_file_sha256"])
        if proof["status"] != "depth7_sat":
            raise ValueError("triple depth7 parent status differs")
        triple_rows.append(tuple(proof["model_targets"]))
        triple_files.append(
            {"path": str(path.relative_to(ROOT)), "sha256": proof_sha}
        )
    if len(triple_rows) != 174:
        raise ValueError("expected 174 triple depth7 SAT models")
    four_screen, four_sha = read_record(FOUR)
    four_rows = [
        tuple(row["skeleton"]["model_targets"])
        for row in four_screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    if len(four_rows) != 899:
        raise ValueError("expected 899 four-tile skeleton SAT models")
    domains = {
        "paired_current29": paired_rows,
        "triple_depth7_174": triple_rows,
        "four_skeleton_899": four_rows,
    }
    domain_results = {}
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for domain, models in domains.items():
            hits = list(
                executor.map(
                    first_hit,
                    ((pool, types) for pool in models),
                    chunksize=1,
                )
            )
            first_types = Counter(index for index in hits if index is not None)
            domain_results[domain] = {
                "models": len(models),
                "models_with_a_hit": sum(index is not None for index in hits),
                "models_without_a_hit": sum(index is None for index in hits),
                "first_hit_by_input_target_count": dict(
                    sorted(
                        Counter(
                            type_rows[index]["target_count"]
                            for index in hits
                            if index is not None
                        ).items()
                    )
                ),
                "first_hit_type_indices": {
                    str(key + 1): value for key, value in sorted(first_types.items())
                },
            }
            print(json.dumps({domain: domain_results[domain]}), flush=True)
    payload = {
        "schema": "connectplay-four-batch-forcing-hit-estimate-v1",
        "scope": "first exact incidence hit among 731 pre-minimization new types",
        "exploration": str(EXPLORATION.relative_to(ROOT)),
        "exploration_sha256": exploration_sha,
        "type_count": len(types),
        "paired_model_files": paired_files,
        "triple_parent_manifest": str((DEPTH7 / "manifest.json").relative_to(ROOT)),
        "triple_parent_manifest_sha256": depth7_sha,
        "triple_model_files": triple_files,
        "four_screen": str(FOUR.relative_to(ROOT)),
        "four_screen_sha256": four_sha,
        "domains": domain_results,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "A hit only invalidates the stored SAT model. This estimate "
        "does not add clauses iteratively and therefore does not establish UNSAT.",
    }
    output_sha = write_record(args.output, payload)
    print(json.dumps({"output_sha256": output_sha}), flush=True)


if __name__ == "__main__":
    main()
