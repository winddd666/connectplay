"""Search a frozen shared boundary library with shrunk, semantically lifted attacks."""

import argparse
import json
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_residual import ResidualLocalGame
from connectplay.boundary_evidence import BoundaryPolicyManager, digest
from connectplay.boundary_extension import (
    covered_ids,
    physical_lines,
    read_record,
    search_joint_boundary,
    verify_case,
    verify_search,
    write_new_record,
)


def changes(case, result):
    tiling = verify_case(case)
    lines = physical_lines(tiling, case["k"])
    control = set(case["comparison"]["core_independent_covered_ids"])
    actual = covered_ids(lines, result["best"]["certificates"])
    return {"gained_ids": sorted(actual - control), "lost_ids": sorted(control - actual),
            "gained_lines": [line for line in lines if line["id"] in actual - control],
            "lost_lines": [line for line in lines if line["id"] in control - actual],
            "required_gain_ids_retained": set(case["comparison"]["core_gained_ids"]) <= actual}


def verify_result(result, *, manager=None):
    required_paths = {result["source_case_path"], result["source_recombination_path"]}
    directory = Path(result["source_recombination_path"]).parent
    required_paths.update(str(directory / name) for name in (
        "library.json.gz", "attack-cores.json.gz"))
    if (len(result["frozen_inputs"]) != 4
            or {item["path"] for item in result["frozen_inputs"]} != required_paths):
        raise ValueError("boundary followup omitted a required frozen input")
    for item in result["frozen_inputs"]:
        if digest(item["path"]) != item["sha256"]:
            raise ValueError("boundary followup frozen input changed")
    case = read_record(Path(result["source_case_path"]))
    if result["source_case"] != {key: case[key] for key in (
            "case_index", "name", "area", "core_index")}:
        raise ValueError("boundary followup source label differs from its actual parent")
    tiling = verify_case(case)
    recombination = read_record(Path(result["source_recombination_path"]))
    initial = recombination["results"][case["name"]]["best"]
    initial_ids = sorted(covered_ids(physical_lines(tiling, case["k"]), initial["certificates"]))
    if (initial != result["initial"] or result["initial_covered_ids"] != initial_ids
            or result["best"]["tiling"] != case["tiling"]
            or result["scope"]["required_line_ids"] != case["comparison"]["core_gained_ids"]
            or result["best"]["k"] != case["k"]):
        raise ValueError("boundary followup geometry, initial or required-gain binding mismatch")
    if (initial["coverage"]["covered"] < case["core_independent"]["coverage"]["covered"]
            or result["coverage_changes"] != changes(case, result)):
        raise ValueError("boundary followup changed its original control or physical attribution")
    if manager:
        manager.verify_partial(initial)
    else:
        from connectplay.boundary_evidence import verify_reference_partial

        verify_reference_partial(initial)
    verify_search(result, policy_manager=manager)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path, nargs="?")
    parser.add_argument("analysis", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--case-index", type=int)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--seconds", type=float, default=900)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--local-seconds", type=float, default=45)
    parser.add_argument("--process-timeout", type=float, default=90)
    parser.add_argument("--max-rounds", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20260906)
    parser.add_argument("--verify-result", type=Path)
    args = parser.parse_args()
    if args.verify_result:
        result = read_record(args.verify_result)
        verify_result(result)
        print(json.dumps({"verified": True, "sha256": digest(args.verify_result)}), flush=True)
        return
    if any(value is None for value in (args.frontier, args.analysis, args.output,
                                       args.case_index, args.native)) or args.output.exists():
        parser.error("frozen frontier, analysis, case, native and new output required")
    remaining = (datetime(2026, 9, 6, 0, 59, tzinfo=UTC) - datetime.now(UTC)).total_seconds()
    if remaining <= 60:
        parser.error("authorized computation cutoff has arrived")
    frontier = read_record(args.frontier)
    row = next(row for row in frontier["cases"] if row["case_index"] == args.case_index)
    case_path = args.frontier.parent / row["path"]
    if digest(case_path) != row["sha256"]:
        raise ValueError("frozen boundary parent hash mismatch")
    case = read_record(case_path)
    area = args.analysis / f"area-{row['area']}"
    summary = read_record(area / "summary.json")
    inputs = [{"path": str(case_path.resolve()), "sha256": row["sha256"]}]
    for filename, field in (("library.json.gz", "library_sha256"),
                            ("recombined.json.gz", "recombination_sha256"),
                            ("attack-cores.json.gz", "attack_cores_sha256")):
        path = area / filename
        if digest(path) != summary[field]:
            raise ValueError("frozen boundary analysis artifact changed")
        inputs.append({"path": str(path.resolve()), "sha256": summary[field]})
    recombination = read_record(area / "recombined.json.gz")
    library = read_record(area / "library.json.gz")
    attacks = read_record(area / "attack-cores.json.gz")
    selection = recombination["results"][case["name"]]
    if (selection["status"] != "optimal_within_library"
            or selection["required_line_ids"] != case["comparison"]["core_gained_ids"]
            or library["size"] != case["area"] or attacks["size"] != case["area"]):
        raise ValueError("finite boundary analysis does not bind this seed's gain requirement")
    initial = selection["best"]
    args.output.mkdir(parents=True)
    configuration = {"arguments": {name: str(value) if isinstance(value, Path) else value
                                    for name, value in vars(args).items()},
                     "frozen_inputs": inputs, "source_case_path": str(case_path.resolve()),
                     "source_recombination_path": str((area / "recombined.json.gz").resolve()),
                     "native_sha256": digest(args.native)}
    write_new_record(args.output / "config.json", configuration)
    tick = monotonic()
    tiling = verify_case(case)
    parent_seconds = monotonic() - tick
    required = case["comparison"]["core_gained_ids"]
    manager = BoundaryPolicyManager()
    versions = witnesses = 0
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        def event(value):
            events.write(json.dumps(value, separators=(",", ":")) + "\n")

        def checkpoint(best):
            nonlocal versions
            path = args.output / f"best-{versions:04d}.json.gz"
            sha = write_new_record(path, best)
            versions += 1
            event({"event": "verified_lower_bound_saved", "path": path.name, "sha256": sha,
                   "covered": best["coverage"]["covered"]})

        def witness(record):
            nonlocal witnesses
            path = args.output / f"witness-{witnesses:05d}.json.gz"
            sha = write_new_record(path, record)
            witnesses += 1
            event({"event": "verified_witness_saved", "path": path.name, "sha256": sha,
                   "defender": record["defender"], "kind": record["kind"]})
            return {"path": str(path.resolve()), "sha256": sha}

        checkpoint(initial)
        result = search_joint_boundary(
            tiling, case["k"], initial, required,
            game_factory=partial(ResidualLocalGame, binary=args.native.resolve(),
                                 process_timeout=args.process_timeout),
            seconds=min(args.seconds, remaining - 60), max_states=args.max_states,
            local_seconds=args.local_seconds, max_rounds=args.max_rounds, seed=args.seed,
            on_event=event, on_best=checkpoint, on_witness=witness,
            reuse_defenses=library["certificates"], reuse_attacks=attacks["attacks"],
            lift_attacks=True, minimize_new_attacks=True, verify_on_return=False,
            policy_manager=manager)
    result.update(configuration)
    result.update(initial=initial, coverage_changes=changes(case, result),
                  source_case={key: case[key] for key in (
                      "case_index", "name", "area", "core_index")},
                  parent_replay_seconds=parent_seconds)
    result["scope"]["objective"] = "strictly improve exact same-geometry shared-library lower bound"
    sha = write_new_record(args.output / "result.json.gz", result)
    tick = monotonic()
    verify_result(result, manager=manager)
    verification_seconds = monotonic() - tick
    write_new_record(args.output / "verification.json", {
        "verified": True, "sha256": sha, "seconds": verification_seconds,
        "method": "independent proof replay, persisted hash recheck and final physical replay"})
    coverage = result["best"]["coverage"]
    final = {"case_index": args.case_index, "name": case["name"], "area": case["area"],
             "status": result["status"], "covered": coverage["covered"], "total": coverage["total"],
             "control_covered": case["core_independent"]["coverage"]["covered"],
             "merged_initial_covered": initial["coverage"]["covered"],
             "improved_over_control": coverage["covered"] > case["core_independent"]["coverage"][
                 "covered"], "improved_over_merged_initial": coverage["covered"] > initial[
                     "coverage"]["covered"],
             "above_eleven_twelfths": coverage["covered"] * 12 > coverage["total"] * 11,
             "required_gains_retained": result["coverage_changes"]["required_gain_ids_retained"],
             "gained_classes": len(result["coverage_changes"]["gained_ids"]),
             "lost_classes": len(result["coverage_changes"]["lost_ids"]),
             "attacks": len(result["attacks"]), "safe_pool": len(result["safe_pool"]),
             "unknown": len(result["unknown"]), "stats": result["stats"],
             "setup_seconds": result["setup_seconds"], "search_seconds": result["search_seconds"],
             "verification_seconds": verification_seconds, "sha256": sha}
    write_new_record(args.output / "summary.json", final)
    print(json.dumps(final), flush=True)


if __name__ == "__main__":
    main()
