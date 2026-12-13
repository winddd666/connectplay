"""Cold-audit checkpointed varied-order exact24 cores without canonicalization."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from connectplay.block_residual import replay_residual
from connectplay.block_search import LocalGame
from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_raw1410_fresh_exact24 import tamper_checks
from tools.audit_paired_retry_forcing_types import cold_has_embedding

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rebuild_abstract(targets):
    vertices = sorted({i for mask in targets for i in range(24) if mask >> i & 1})
    labels = {old: new for new, old in enumerate(vertices)}
    return sorted(sum(1 << labels[i] for i in vertices if mask >> i & 1)
                  for mask in targets), vertices


def same_type(targets, abstract):
    return (len(targets) == len(abstract)
            and len({i for m in targets for i in range(24) if m >> i & 1})
            == max((m.bit_length() for m in abstract), default=0)
            and cold_has_embedding(tuple(targets), tuple(abstract)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    summary, summary_sha = read_record(args.run / "summary.json")
    first, _ = read_record(args.run / summary["rows"][0]["result"],
                           summary["rows"][0]["result_sha256"])
    job, job_sha = read_record(ROOT / first["source"]["job"],
                               first["source"]["job_sha256"])
    proof, proof_sha = read_record(ROOT / first["source"]["proof"],
                                   first["source"]["proof_sha256"])
    model = tuple(LocalGame(24, proof["model_targets"], 1).targets)
    if (job_sha != summary["source_job_sha256"] or proof_sha != summary["source_proof_sha256"]
            or proof["status"] != "incremental_sat"
            or proof["terminal_sat_scanned_types"] != len(job["types"])):
        raise ValueError("source frontier identity differs")
    args.output.mkdir(parents=True)
    unique = []
    rows = []
    tampered = Counter()
    for row in summary["rows"]:
        record, record_sha = read_record(args.run / row["result"], row["result_sha256"])
        raw, raw_sha = read_record(args.run / f"seed-{row['seed']:03d}-raw.json.gz",
                                   row["raw_checkpoint_sha256"])
        if (record["deletion_checkpoint_sha256"] != raw_sha
                or record["core_targets"] != raw["core_targets"]
                or record["source"]["proof_sha256"] != proof_sha
                or tuple(record["normalized_model_targets"]) != model):
            raise ValueError("raw checkpoint or source model differs")
        core = tuple(record["core_targets"])
        abstract, vertices = rebuild_abstract(core)
        if abstract != record["abstract_targets"] or vertices != record["source_vertices"]:
            raise ValueError("explicit source relabelling differs")
        if not cold_has_embedding(model, tuple(abstract)):
            raise ValueError("alternative type does not hit its source model")
        duplicate = next((seed for seed, old in unique if same_type(core, old)), None)
        if duplicate != record["duplicate_of_seed"]:
            raise ValueError("first-isomorphic duplicate classification differs")
        states = defenses = 0
        if duplicate is None:
            unique.append((record["seed"], abstract))
            strategy = record["strategy"]
            states = replay_residual(24, core, strategy["certificate"], False)
            if states != strategy["checked_states"] or strategy["safe"]:
                raise ValueError("alternative attack replay differs")
            tampered.update(tamper_checks(core, strategy["certificate"], False))
            for check in record["minimality"]:
                if check["status"] != "safe":
                    continue
                smaller = [value for value in core if value != check["removed"]]
                checked = replay_residual(24, smaller, check["certificate"], True)
                if checked != check["checked_states"] or not check["safe"]:
                    raise ValueError("single-deletion defense replay differs")
                defenses += 1
            if record["minimality_complete"] != (defenses == len(core)):
                raise ValueError("minimality completeness differs")
        elif record["strategy"] is not None or record["minimality"] is not None:
            raise ValueError("duplicate row unexpectedly stores proofs")
        checked_row = {"schema": "connectplay-paired-exact24-alternative-core-audit-v2",
                       "verified": True, "seed": record["seed"],
                       "result_sha256": record_sha, "raw_checkpoint_sha256": raw_sha,
                       "core_targets": len(core), "duplicate_of_seed": duplicate,
                       "attack_states": states, "minimality_defenses_replayed": defenses,
                       "source_model_hits": [summary["source_case_index"]]}
        sha = write_record(args.output / f"seed-{record['seed']:03d}.json", checked_row)
        rows.append({**checked_row, "audit_sha256": sha})
        print(rows[-1], flush=True)
    result = {"schema": "connectplay-paired-exact24-alternative-core-cold-audit-v2",
              "verified": True, "run_summary_sha256": summary_sha,
              "source_job_sha256": job_sha, "source_proof_sha256": proof_sha,
              "orders": len(rows), "unique_types": len(unique),
              "unique_attack_states": sum(r["attack_states"] for r in rows),
              "minimality_defenses_replayed": sum(r["minimality_defenses_replayed"] for r in rows),
              "tamper_rejections": dict(sorted(tampered.items())), "rows": rows,
              "tool_sha256": digest(Path(__file__)),
              "boundary": "Every unique type has a replayed attack and source-model hit."}
    sha = write_record(args.output / "audit.json", result)
    print({"audit_sha256": sha, "orders": len(rows), "unique_types": len(unique)}, flush=True)


if __name__ == "__main__":
    main()
