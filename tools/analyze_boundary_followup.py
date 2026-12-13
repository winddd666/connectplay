"""Independently pool one area's completed boundary proofs and shrink its attacks."""

import argparse
import json
import subprocess
import sys
from collections import Counter
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_residual import ResidualLocalGame
from connectplay.block_search import BandTiling
from connectplay.boundary_evidence import digest, reference, reference_partial, replay_policy
from connectplay.boundary_extension import (
    compare_controls,
    read_record,
    verify_embedding,
    write_new_record,
)
from connectplay.boundary_followup import (
    exact_recombine,
    footprint_frontier,
    minimize_pool,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path, nargs="?")
    parser.add_argument("recovered", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--area", type=int, choices=(28, 30, 32))
    parser.add_argument("--native", type=Path)
    parser.add_argument("--verify-job", type=Path)
    parser.add_argument("--verify-output", type=Path)
    parser.add_argument("--minimize-seconds", type=float, default=300)
    args = parser.parse_args()
    if args.verify_job:
        job = read_record(args.verify_job)
        tick = monotonic()
        report = replay_policy(job["policy"], job["size"])
        write_new_record(args.verify_output, {**report, "seconds": monotonic() - tick})
        return
    if any(value is None for value in (args.frontier, args.recovered, args.output,
                                       args.area, args.native)) or args.output.exists():
        parser.error("frozen frontier, completed recovery, area, native and new output required")
    recovery = read_record(args.recovered)
    if (recovery.get("schema") != "connectplay-boundary-recovered-evidence-v1"
            or recovery["independently_verified_cases"] != 9):
        parser.error("all nine source cases must have completed independent recovery")
    recovered_by_index = {row["case_index"]: row for row in recovery["cases"]}
    recovered_replays = {}
    for spec in recovery["job_reports"]:
        path = Path(spec["report"])
        if not spec["verified"] or digest(path) != spec["report_sha256"]:
            raise ValueError("completed independent recovery report changed")
        for record in read_record(path)["records"]:
            if record["type"] == "witness" and record["defender"]:
                recovered_replays[record["path"], record["sha256"]] = record, {
                    "path": str(path), "sha256": spec["report_sha256"]}
    frontier = read_record(args.frontier)
    rows = [row for row in frontier["cases"] if row["area"] == args.area]
    if len(rows) != 3:
        parser.error("each finite area must have exactly three source seeds")
    args.output.mkdir(parents=True)
    started = monotonic()
    cases, attacks, policies, sources = [], [], [], []
    for row in rows:
        case_path = args.frontier.parent / row["path"]
        case = read_record(case_path)
        if digest(case_path) != row["sha256"]:
            raise ValueError("source case hash mismatch")
        tiling = verify_embedding(case["embedding"])
        expected = compare_controls(tiling, 7, case["pure_pairing"], case["core_independent"],
                                    case["inherited_same_boundary"],
                                    case["embedding"]["boundary_cells"],
                                    case["mapped_added_targets"])
        if expected != case["comparison"]:
            raise ValueError("source seed's physical gain attribution changed")
        recovered = recovered_by_index[row["case_index"]]
        if recovered["parent_sha256"] != row["sha256"]:
            raise ValueError("recovery belongs to a different source case")
        positives = [item for item in recovered["verified_witnesses"] if item["defender"]]
        negatives = [item for item in recovered["verified_witnesses"] if not item["defender"]]
        for item in positives:
            policies.append(reference(Path(item["path"]), item, witness=True,
                                      sha256=item["sha256"]))
        for item in negatives:
            path = Path(item["path"])
            if digest(path) != item["sha256"]:
                raise ValueError("recovered attack hash mismatch")
            witness = read_record(path)
            if witness["targets"] != item["targets"] or witness["defender"] is not False:
                raise ValueError("recovered attack identity mismatch")
            attacks.append({"targets": witness["targets"], "attack": witness["proof"],
                            "checked_states": witness["checked_states"]})
        best = read_record(Path(recovered["best_path"]))
        if best["tiling"] != case["tiling"]:
            raise ValueError("recovered lower-bound geometry mismatch")
        policies.extend(reference(Path(recovered["best_path"]), policy,
                                  selector=("certificates", index),
                                  sha256=recovered["best_sha256"])
                        for index, policy in enumerate(best["certificates"]))
        for label in ("pure_pairing", "core_independent", "inherited_same_boundary"):
            policies.extend(reference(case_path, policy, selector=(label, "certificates", index),
                                      sha256=row["sha256"])
                            for index, policy in enumerate(case[label]["certificates"]))
        cases.append(case)
        sources.append({"case_index": row["case_index"], "parent_sha256": row["sha256"],
                        "safe_pool": len(positives), "attack_count": len(negatives),
                        "unknown": len(recovered["unknown"]),
                        "original_final_verified": recovered["original_final_verified"],
                        "original_result_sha256": recovered["original_result_sha256"]})
    if any(case["tiling"] != cases[0]["tiling"] for case in cases):
        raise ValueError("source seeds do not share one exact geometry")
    write_new_record(args.output / "sources.json", {
        "area": args.area, "sources": sources, "recovery_sha256": digest(args.recovered),
        "input_policy_occurrences": len(policies), "policy_references": policies,
        "source_attack_occurrences": len(attacks),
        "source_attack_unique_families": len({tuple(sorted(row["targets"])) for row in attacks}),
        "source_target_count_histogram": dict(Counter(len(row["targets"]) for row in attacks)),
    })
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        def event(row):
            events.write(json.dumps(row, separators=(",", ":")) + "\n")

        tick = monotonic()
        policies, dominance = footprint_frontier(
            BandTiling.from_dict(cases[0]["tiling"]), 7, policies)
        write_new_record(args.output / "footprint-dominance.json", dominance)
        library = []
        (args.output / "replay").mkdir()
        reports = []
        for index, policy in enumerate(policies):
            source = policy["source"]
            if source["witness"]:
                replayed, replay_source = recovered_replays[source["path"], source["sha256"]]
                if (digest(Path(source["path"])) != source["sha256"]
                        or replayed["targets"] != policy["targets"]
                        or replayed["checked_states"] != policy["checked_states"]
                        or not replayed["verified"]):
                    raise ValueError("retained policy differs from independently replayed witness")
                library.append(policy)
                reports.append(replay_source)
                event({"event": "policy_verified", "index": index,
                       "checked_states": policy["checked_states"], "seconds": replayed["seconds"],
                       "method": "reuse hash-bound completed isolated replay"})
                continue
            job = args.output / "replay" / f"policy-{index:03d}.json"
            report_path = args.output / "replay" / f"verified-{index:03d}.json"
            write_new_record(job, {"size": args.area, "policy": policy})
            with (args.output / "replay" / f"policy-{index:03d}.log").open("x") as log:
                subprocess.run([sys.executable, str(Path(__file__).resolve()),
                                "--verify-job", str(job), "--verify-output", str(report_path)],
                               check=True, stdout=log, stderr=subprocess.STDOUT)
            report = read_record(report_path)
            if (not report["verified"] or report["source"] != policy["source"]
                    or report["targets"] != policy["targets"]
                    or report["checked_states"] != policy["checked_states"]):
                raise ValueError("isolated retained-policy replay identity mismatch")
            library.append(policy)
            reports.append({"path": str(report_path.resolve()), "sha256": digest(report_path)})
            event({"event": "policy_verified", "index": index,
                   "checked_states": policy["checked_states"], "seconds": report["seconds"]})
        library_seconds = monotonic() - tick
        library_record = {"schema": "connectplay-boundary-reference-pool-v1", "size": args.area,
                          "certificates": library, "source_results": sources,
                          "independent_replay_reports": reports}
        library_sha = write_new_record(args.output / "library.json.gz", library_record)
        required = {case["name"]: case["comparison"]["core_gained_ids"] for case in cases}
        tick = monotonic()
        recombined = exact_recombine(BandTiling.from_dict(cases[0]["tiling"]), 7, library, required,
                                     partial_factory=reference_partial)
        recombination_seconds = monotonic() - tick
        recombination_sha = write_new_record(args.output / "recombined.json.gz", {
            "schema": "connectplay-boundary-library-recombination-v1", "area": args.area,
            "library_sha256": library_sha, "results": recombined})
        for case in cases:
            result = recombined[case["name"]]
            event({"event": "exact_recombination", "name": case["name"],
                   "status": result["status"],
                   "control": case["core_independent"]["coverage"]["covered"],
                   "covered": result.get("best", {}).get("coverage", {}).get("covered")})
        core_count = 0

        def core_witness(core, metadata):
            nonlocal core_count
            filename = f"core-{core_count:04d}.json.gz"
            core_sha = write_new_record(args.output / filename, core)
            core_count += 1
            event({"event": "attack_core_verified", "path": filename, "sha256": core_sha,
                   "targets": core["targets"], "checked_states": core["checked_states"],
                   **metadata})

        cores, stats = minimize_pool(
            args.area, attacks, game_factory=partial(ResidualLocalGame, binary=args.native,
                                                     process_timeout=10),
            seconds=args.minimize_seconds, on_core=core_witness)
    cores_sha = write_new_record(args.output / "attack-cores.json.gz", {
        "schema": "connectplay-boundary-attack-pool-v1", "size": args.area,
        "attacks": cores, "statistics": stats, "source_results": sources})
    summary = {
        "area": args.area, "library_size": len(library), "library_sha256": library_sha,
        "source_policy_occurrences": dominance["source_policy_occurrences"],
        "footprint_dominated_occurrences": len(dominance["discarded"]),
        "library_verification_seconds": library_seconds,
        "recombination_seconds": recombination_seconds, "recombination_sha256": recombination_sha,
        "attack_cores_sha256": cores_sha,
        "attack_statistics": stats, "total_seconds": monotonic() - started,
        "results": [{"name": case["name"], "required_gains": required[case["name"]],
                     "control": case["core_independent"]["coverage"]["covered"],
                     "covered": recombined[case["name"]].get("best", {}).get("coverage", {}).get(
                         "covered"), "total": case["core_independent"]["coverage"]["total"]}
                    for case in cases],
    }
    write_new_record(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
