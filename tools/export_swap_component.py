"""Wrap one useful label transport using the unchanged component proof format."""

import argparse
import gzip
import json
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import verify_defense
from connectplay.block_proof_cache import LOCAL_PROOF_CACHE
from connectplay.label_transport import semantic_sha256
from connectplay.swap_transport import sha, source_identity, verify_proposal, verify_question


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("case_name")
    parser.add_argument("native_log", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--proposal-index", type=int, default=-1)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bindings = {}

    def read(path, expected=None):
        raw = path.read_bytes()
        if expected is not None and sha(raw) != expected:
            raise ValueError("frozen source changed")
        bindings[str(path.resolve())] = sha(raw)
        return raw

    matrix = json.loads(read(args.prepared / "matrix.json"))
    case = next(row for row in matrix["cases"] if row["name"] == args.case_name)
    source_row = matrix["sources"][case["source_index"]]
    raws = [
        read(args.prepared / source_row[role]["path"], source_row[role]["sha256"])
        for role in ("release", "pool", "verification")
    ]
    identity = source_identity(*raws, source_row["expected"])
    bound = read(args.prepared / matrix["bound"]["path"], matrix["bound"]["sha256"])
    question = json.loads(
        read(args.prepared / case["question"]["path"], case["question"]["sha256"])
    )
    verify_question(question, bound, identity["source_targets"])
    rows = [json.loads(line) for line in read(args.native_log).splitlines()]
    proposal = rows[args.proposal_index]
    transport = verify_proposal(question, proposal, identity)
    source = json.loads(gzip.decompress(raws[1]))["certificates"][0]
    certificate = {
        "targets": transport["targets"],
        "checked_states": source["checked_states"],
        "components": [{"cells": transport["permutation"], "certificate": source}],
    }
    before = LOCAL_PROOF_CACHE.stats
    checked, replay_seconds = None, None
    if args.replay:
        started = monotonic()
        checked = verify_defense(24, certificate)
        replay_seconds = monotonic() - started
        if checked != source["checked_states"]:
            raise ValueError("existing component checker count differs")
    pool = {
        "schema": "local-defense-pool-v1",
        "size": 24,
        "certificates": [certificate],
        "source_transport_binding": bindings,
        "component_mapping_is_explicit_old_to_new_bijection": True,
    }
    with (args.output / "policy.json.gz").open("xb") as stream:
        stream.write(
            gzip.compress((json.dumps(pool, separators=(",", ":")) + "\n").encode(), mtime=0)
        )
    for path, expected in bindings.items():
        if sha(Path(path).read_bytes()) != expected:
            raise ValueError("source changed during component export")
    record = {
        "transport_verified": True,
        "transport_report": transport,
        "existing_component_checker_called": args.replay,
        "component_checker_states": checked,
        "component_checker_seconds": replay_seconds,
        "proof_cache_before": before,
        "proof_cache_after": LOCAL_PROOF_CACHE.stats,
        "certificate_semantic_sha256": semantic_sha256(certificate),
        "policy_file_sha256": sha((args.output / "policy.json.gz").read_bytes()),
        "input_files": bindings,
        "source_child_preserved_exactly": True,
        "parent_single_component_covers_all_24_labels": True,
        "new_local_game_solve_performed": False,
        "exporter_source_sha256": sha(Path(__file__).read_bytes()),
    }
    with (args.output / "verification.json").open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "pool_sha256": record["policy_file_sha256"],
                "verification_sha256": sha((args.output / "verification.json").read_bytes()),
                "score": proposal["score"],
                "raw": proposal["raw"],
                "component_checker_states": checked,
                "component_checker_seconds": replay_seconds,
                "cache_before": before,
                "cache_after": LOCAL_PROOF_CACHE.stats,
            }
        )
    )


if __name__ == "__main__":
    main()
