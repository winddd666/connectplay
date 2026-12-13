"""Use completed checked attack pools against a replay-bound enhanced physical anchor."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from connectplay.block_grouped import verify_local_certificate
from tools.audit_physical_anchor_attacks import fingerprint, investigate, validate_pool
from tools.prepare_anchored_coverage import read_bound, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--release-sha256", required=True)
    parser.add_argument("--pool-sha256", required=True)
    parser.add_argument("--pool-name", default="terminal-attack-pool.json.gz")
    parser.add_argument("--replay-small-attacks", action="store_true",
                        help="independently replay every supplied attack, each <=64 states")
    parser.add_argument("--case", required=True)
    parser.add_argument("--kind", type=int, default=0)
    parser.add_argument("--radii", type=int, nargs="+", default=[6])
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    if args.output.exists() or args.seconds <= 0 or any(radius < 0 for radius in args.radii):
        parser.error("new output and positive solver budgets required")
    os.nice(19)
    cpus = sorted(os.sched_getaffinity(0))[:2]
    os.sched_setaffinity(0, set(cpus))
    release, release_sha = read_bound(args.release, args.release_sha256)
    if release["verified_source_binding"] is not True:
        raise ValueError("anchor lacks its complete source replay binding")
    root = Path(__file__).resolve().parents[1]
    reference = release["source_geometries"][args.case]
    parent, _ = read_bound(root / reference["path"], reference["sha256"])
    pool, pool_sha = read_bound(args.evidence / args.pool_name, args.pool_sha256)
    replayed = 0
    if args.replay_small_attacks:
        if sum(item["witness"]["checked_states"] for item in pool["attacks"]) > 20_000:
            raise ValueError("small negative-proof replay batch exceeds its bounded scope")
        attacks = []
        for item in pool["attacks"]:
            witness = item["witness"]
            if (witness["checked_states"] > 64
                    or fingerprint(witness) != item["fingerprint_sha256"]):
                raise ValueError("small negative attack identity or state bound differs")
            count = verify_local_certificate(24, witness["targets"], witness["attack"], False)
            if count != witness["checked_states"]:
                raise ValueError("small negative proof replay differs")
            replayed += count
            attacks.append(item)
    else:
        attacks = validate_pool(pool, args.evidence)
    args.output.mkdir(parents=True)
    source = args.output / "source"
    source.mkdir()
    hashes = {}
    for name in ("tools/audit_physical_anchor.py", "tools/audit_physical_anchor_attacks.py",
                 "tools/audit_released_anchor_attacks.py"):
        raw = (root / name).read_bytes()
        with (source / Path(name).name).open("xb") as stream:
            stream.write(raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    results = []
    for radius in args.radii:
        record = investigate(parent, {"targets": release["actual_fixed_targets"]}, args.kind,
                             radius, args.seconds, attacks)
        needed = {row["fingerprint_sha256"]
                  for row in record.get("independent_core_attacks", [])}
        record.update(schema="connectplay-released-physical-anchor-attack-audit-v1",
                      release_sha256=release_sha,
                      actual_fixed_targets=release["actual_fixed_targets"],
                      source_parent=reference, tiling=parent["tiling"], k=7,
                      baseline_targets={str(c["kind"]): c["targets"]
                                        for c in parent["baseline"]["certificates"]},
                      core_full_attacks=[attack for attack in attacks
                                         if attack["fingerprint_sha256"] in needed],
                      attack_pool_sha256=pool_sha, source_results=pool["sources"],
                      small_attack_states_independently_replayed=replayed,
                      scope="fixed actual anchor declared capability, arbitrary physical neighbors",
                      oracle_calls=0, full_positive_proofs_replayed_locally=0)
        path = f"radius-{radius}.json.gz"
        digest = write_record(args.output / path, record)
        row = {key: record[key] for key in ("radius", "status", "primary_verdict",
                                           "required_lines", "attack_instances", "setup_seconds",
                                           "solver_seconds")}
        row.update(path=path, sha256=digest, core_lines=len(record.get("core_lines", [])),
                   core_attacks=len(record.get("independent_core_attacks", [])))
        results.append(row)
        print(json.dumps(row), flush=True)
        if record["status"] == "independently_checked_unsat":
            break
    write_record(args.output / "matrix.json", {
        "release_sha256": release_sha, "attack_pool_sha256": pool_sha,
        "source_parent": reference, "source_hashes": hashes, "cpu_affinity": cpus,
        "source_results": pool["sources"], "unique_target_families": len(attacks),
        "small_attack_states_independently_replayed": replayed,
        "rows": results, "scope": "same partition and actual declared anchor, B union G",
        "incidental_capabilities": "unclaimed; no exclusion of undeclared incidental ability"})


if __name__ == "__main__":
    main()
