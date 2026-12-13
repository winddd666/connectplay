"""Hash-bind the corrected 13-model frontier and rescreen frozen large cores.

The per-core screen records are immutable and resumable.  A screen hit is only
an embedding in a particular model, never a proof that its whole case is UNSAT.
"""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from itertools import combinations
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import enumerate_embeddings, targets_from_atoms
from tools.mine_paired_large_forcing_survivors import has_embedding

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "certificates/defense-paired-safe-transport-v1"
UNION = BASE / "combined-old267-new404-full-union-v2"
LARGE = BASE / "large-type-followup-v1"
SUMMARY_SHA = "345866bc3c7d7fec14233c0f2d42a8895228cc6f4dd29be680d6b7ad76d75550"
AUDIT_SHA = "e3c3499980f126d967c13071405321c17224bce80a58baf7ebf2398acb819525"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stats(targets):
    """Sparse atoms avoid allocating 2**len(targets) entries for full models."""
    targets = tuple(targets)
    minimal = tuple(t for t in targets if not any(s != t and s & t == s for s in targets))
    union = 0
    for target in targets:
        union |= target
    atoms = Counter()
    degrees = Counter()
    for vertex in range(union.bit_length()):
        code = sum(1 << i for i, t in enumerate(targets) if t & (1 << vertex))
        if code:
            atoms[code] += 1
            degrees[code.bit_count()] += 1
    return {
        "targets": len(targets),
        "target_sizes": dict(sorted(Counter(t.bit_count() for t in targets).items())),
        "minimal_targets": list(minimal),
        "minimal_target_count": len(minimal),
        "minimal_target_sizes": dict(sorted(Counter(t.bit_count() for t in minimal).items())),
        "redundant_supersets": len(targets) - len(minimal),
        "union_cells": union.bit_count(),
        "vertex_degrees": dict(sorted(degrees.items())),
        "pair_intersections": dict(
            sorted(Counter((a & b).bit_count() for a, b in combinations(minimal, 2)).items())
        ),
        "sparse_atoms": [[code, count] for code, count in sorted(atoms.items())],
    }


def save_or_check(path, value):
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
    args.output.mkdir(exist_ok=True)
    (args.output / "screens").mkdir(exist_ok=True)
    summary, summary_sha = read_record(UNION / "run-local-r1/summary.json", SUMMARY_SHA)
    audit, audit_sha = read_record(UNION / "independent-audit-v1.json", AUDIT_SHA)
    if summary["status_counts"] != {"sat": 13, "unsat": 48} or not audit["verified"]:
        raise ValueError("frontier scope differs")
    audited = {r["proof_sha256"] for r in audit["rows"] if r["status"] == "incremental_sat"}
    old, old_sha = read_record(LARGE / "combined-survivor-models-v1.json")
    previous = {r["original_model_index_zero_based"]: (i, r) for i, r in enumerate(old["cases"])}
    cases = []
    for row in summary["frontier"]:
        if row["status"] != "sat":
            continue
        path = UNION / "run-local-r1" / row["proof"]
        proof, sha = read_record(path, row["proof_sha256"])
        if sha not in audited or proof["status"] != "incremental_sat":
            raise ValueError("model is not independently audited")
        old_index, old_row = previous[row["original_model_index_zero_based"]]
        cases.append(
            {
                "index": len(cases),
                **{
                    k: row[k]
                    for k in (
                        "original_model_index_zero_based",
                        "parent_name",
                        "shape_class",
                        "source_lattice",
                        "pairing",
                    )
                },
                "proof": str(path.relative_to(ROOT)),
                "proof_sha256": sha,
                "model_targets": proof["model_targets"],
                "old_survivor_index": old_index,
                "old_model_unchanged": proof["model_targets"] == old_row["model_targets"],
                "removed_old_targets": sorted(
                    set(old_row["model_targets"]) - set(proof["model_targets"])
                ),
                "added_targets": sorted(
                    set(proof["model_targets"]) - set(old_row["model_targets"])
                ),
                "stats": stats(proof["model_targets"]),
            }
        )
    export = {
        "schema": "connectplay-paired-full-union-survivor-analysis-v1",
        "summary_sha256": summary_sha,
        "audit_sha256": audit_sha,
        "old_survivors_sha256": old_sha,
        "cases": cases,
        "boundary": (
            "SAT means avoidance of all 671 types only, not LocalGame safety; "
            "new404-dependent UNSAT awaits its full cold audit."
        ),
    }
    export_sha = save_or_check(args.output / "models.json", export)
    models = tuple(tuple(row["model_targets"]) for row in cases)
    screen_paths = sorted((LARGE / "cold-snapshot-r1/screens").glob("screen-*.json.gz"))
    if len(screen_paths) != 750:
        raise ValueError("raw source screen census differs")
    rows = []
    for path in screen_paths:
        source, source_sha = read_record(path)
        target_path = args.output / "screens" / path.name
        binding = {
            "models_sha256": export_sha,
            "source_screen_sha256": source_sha,
            "candidate_sha256": source["candidate_sha256"],
            "task_index": source["task_index"],
        }
        if target_path.exists():
            result, result_sha = read_record(target_path)
            if result["binding"] != binding:
                raise ValueError("screen resume identity differs")
        else:
            abstract = targets_from_atoms(tuple(source["refined_incidence_key"]))
            hits = [i for i, model in enumerate(models) if has_embedding(model, abstract)]
            embeddings = {str(i): enumerate_embeddings(models[i], abstract) for i in hits}
            if any(not value for value in embeddings.values()):
                raise ValueError("independent enumeration disagrees with screen")
            result = {
                "binding": binding,
                "target_count": source["target_count"],
                "old_hit_indices": source["survivor_hit_indices"],
                "new_hit_indices": hits,
                "embeddings": embeddings,
            }
            result_sha = write_record(target_path, result)
        rows.append(
            {
                "task_index": source["task_index"],
                "new_hit_indices": result["new_hit_indices"],
                "old_hit_indices": result["old_hit_indices"],
                "screen_sha256": result_sha,
            }
        )
        if len(rows) % 100 == 0 or result["new_hit_indices"]:
            print(
                {
                    "screened": len(rows),
                    "task": source["task_index"],
                    "hits": result["new_hit_indices"],
                },
                flush=True,
            )
    large_rows = []
    for path in sorted((LARGE / "cold-snapshot-r1/minimized").glob("minimize-*.json.gz")):
        row, sha = read_record(path)
        if row["status"] != "proved":
            continue
        abstract = tuple(row["abstract_targets"])
        hits = [i for i, model in enumerate(models) if has_embedding(model, abstract)]
        large_rows.append(
            {
                "source": str(path.relative_to(ROOT)),
                "source_sha256": sha,
                "target_count": len(abstract),
                "abstract_targets": list(abstract),
                "maker_moves": row["maker_moves"],
                "new_hit_indices": hits,
                "old_hit_indices": row["survivor_hit_indices"],
            }
        )
    result = {
        "schema": "connectplay-paired-full-union-raw-large-rescreen-v1",
        "models_sha256": export_sha,
        "raw_candidates": len(rows),
        "rows": rows,
        "hit_candidates": sum(bool(row["new_hit_indices"]) for row in rows),
        "hit_models": sorted({i for row in rows for i in row["new_hit_indices"]}),
        "completed_large_types": large_rows,
        "tool_sha256": digest(Path(__file__)),
    }
    sha = save_or_check(args.output / "rescreen.json", result)
    print(
        {
            "models_sha256": export_sha,
            "rescreen_sha256": sha,
            "hit_candidates": result["hit_candidates"],
            "hit_models": result["hit_models"],
            "large_types": large_rows,
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
