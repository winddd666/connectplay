"""Run seed shards of a frozen strengthening matrix, retaining all proof outcomes."""

import argparse
import gzip
import json
import shutil
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import verify_defense, verify_local_certificate
from connectplay.block_residual import ResidualLocalGame
from connectplay.block_search import SearchLimit
from connectplay.target_strengthening import (
    SCHEMA,
    canonical_targets,
    eligible_modifications,
    file_sha256,
    implies,
    physical_signature,
    read_json,
    verify_answer,
)


def write_json_new(path, data):
    raw = json.dumps(data, separators=(",", ":")).encode() + b"\n"
    if str(path).endswith(".gz"):
        raw = gzip.compress(raw, mtime=0)
    with path.open("xb") as stream:
        stream.write(raw)


def solve_candidate(size, targets, *, binary, search_seconds, proof_seconds,
                    max_states, minimize_seconds, minimize_states, stop_epoch):
    timings = {}

    def game_for(requested, seconds, states):
        remaining = stop_epoch - datetime.now(UTC).timestamp()
        return ResidualLocalGame(size, requested, states, binary=Path(binary),
                                 deadline=monotonic() + min(seconds, remaining),
                                 process_timeout=seconds)

    started = monotonic()
    game = game_for(targets, search_seconds, max_states)
    stage, verdict = "search", None
    try:
        verdict = game.safe()
        timings["search"] = monotonic() - started
        stage = "proof_generation"
        started = monotonic()
        proof_game = game_for(targets, proof_seconds, max_states)
        proof = proof_game.certificate(verdict)
        timings["proof_generation"] = monotonic() - started
        stage = "independent_replay"
        started = monotonic()
        checked = verify_local_certificate(size, targets, proof, verdict)
        timings["independent_replay"] = monotonic() - started
        answer = {"status": "safe" if verdict else "unsafe",
                  "oracle_states": game.visited, "proof_states": proof_game.visited}
        if verdict:
            answer["certificate"] = {"targets": list(targets), "defense": proof,
                                      "checked_states": checked}
        else:
            witness = {"targets": list(targets), "attack": proof, "checked_states": checked}
            minimize_started = monotonic()
            deadline = minimize_started + minimize_seconds
            # Keep the fully checked original attack if any minimization call is unresolved.
            for target in list(targets):
                remaining = min(deadline - monotonic(),
                                stop_epoch - datetime.now(UTC).timestamp())
                if remaining <= 0:
                    break
                smaller = [t for t in witness["targets"] if t != target]
                child = game_for(smaller, remaining, minimize_states)
                try:
                    if child.safe():
                        continue
                    attack = child.certificate(False)
                    visits = verify_local_certificate(size, smaller, attack, False)
                except SearchLimit:
                    continue
                witness = {"targets": list(child.targets), "attack": attack,
                           "checked_states": visits}
            answer["witness"] = witness
            timings["minimization_including_proofs"] = monotonic() - minimize_started
    except SearchLimit as error:
        timings[stage] = monotonic() - started
        answer = {"status": "unknown", "stage": stage, "oracle_verdict": verdict,
                  "reason": str(error), "oracle_states": game.visited}
    answer["timings"] = {key: round(value, 6) for key, value in timings.items()}
    return answer


def run_seed(matrix, seed, output, options):
    started = monotonic()
    directory = Path(output) / f"seed-{seed['double_gap_index']:03d}"
    directory.mkdir()
    answers_dir = directory / "answers"
    answers_dir.mkdir()
    events = directory / "events.jsonl"
    write_json_new(directory / "configuration.json", {
        "matrix_sha256": options["matrix_sha256"], "seed": seed["double_gap_index"],
        "limits": options, "started_utc": datetime.now(UTC).isoformat()})

    def event(row):
        with events.open("a") as stream:
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")

    def should_stop():
        if datetime.now(UTC).timestamp() >= options["stop_epoch"] - options["stop_reserve"]:
            return "absolute_deadline"
        if monotonic() - started >= options["seed_seconds"]:
            return "seed_time_limit"
        if shutil.disk_usage(directory).free < options["min_free_gib"] * 1024**3:
            return "disk_reserve"
        return None

    source = seed["proof_source"]
    proof_path = Path(options["source_root"]) / source["path"]
    if file_sha256(proof_path) != source["sha256"]:
        raise ValueError("seed proof source hash changed")
    reason = should_stop()
    if reason is not None:
        result = {"seed": seed["double_gap_index"], "status": reason, "counts": {}}
        write_json_new(directory / "summary.json", result)
        return result
    seed_cert = read_json(proof_path)["certificate"]
    if canonical_targets(matrix["size"], seed_cert["targets"]) != seed["targets"]:
        raise ValueError("seed proof does not match the frozen targets")
    verification_started = monotonic()
    checked = verify_defense(matrix["size"], seed_cert)
    event({"event": "seed_positive_control", "checked_states": checked,
           "seconds": round(monotonic() - verification_started, 6),
           "physical_coverage": physical_signature(matrix, seed, seed["targets"])})
    single_attacks, attacks = {}, {}
    counts, statuses, performed = Counter(), {}, 0
    certified_progress = []
    requested_by_id = {row["id"]: row for row in seed["candidates"]}
    prior = {}
    for root in options["resume_from"]:
        previous = Path(root) / directory.name / "answers"
        for path in sorted(previous.glob("*.json.gz")):
            answer = read_json(path)
            candidate = requested_by_id.get(answer["candidate_id"])
            if candidate is None or answer["matrix_sha256"] != options["matrix_sha256"]:
                raise ValueError("resume answer belongs to a different frozen matrix")
            if answer["status"] in ("safe", "unsafe"):
                verify_answer(matrix, seed, candidate, answer)
                prior[candidate["id"]] = answer
    reason = None
    for candidate in seed["candidates"]:
        if options["phase"] == "singles" and candidate["phase"] != 1:
            continue
        reason = should_stop()
        if reason is not None or performed >= options["max_candidates"]:
            reason = reason or "candidate_limit"
            break
        eligible = eligible_modifications(candidate, single_attacks)
        if not eligible:
            counts["ineligible_by_attack_rule"] += 1
            statuses[candidate["id"]] = "ineligible_by_attack_rule"
            event({"event": "ineligible", "candidate_id": candidate["id"]})
            continue
        event({"event": "candidate_started", "candidate_id": candidate["id"],
               "phase": candidate["phase"]})
        candidate_started = monotonic()
        if candidate["id"] in prior:
            answer = {**prior[candidate["id"]], "reused_prior_answer": True}
        else:
            prior_attack = next((a for a in attacks.values()
                                 if implies(candidate["requested"], a["targets"])), None)
            if prior_attack is not None:
                answer = {"status": "unsafe", "witness": prior_attack,
                          "method": "replayed_attack_monotonicity", "timings": {}}
            elif candidate["requested"] == seed["targets"]:
                # Reuse only for exactly equal normalized obligations: changing a DAG's
                # root binding is invalid even when its strategy has a weaker consequence.
                answer = {"status": "safe", "certificate": seed_cert,
                          "method": "identical_checked_policy", "timings": {}}
            else:
                answer = None
            if answer is None:
                answer = solve_candidate(
                    matrix["size"], candidate["requested"], binary=options["binary"],
                    search_seconds=options["search_seconds"],
                    proof_seconds=options["proof_seconds"],
                    max_states=options["max_states"], minimize_seconds=options["minimize_seconds"],
                    minimize_states=options["minimize_states"], stop_epoch=options["stop_epoch"])
        answer.update(candidate_id=candidate["id"], requested=candidate["requested"],
                      matrix_sha256=options["matrix_sha256"], seed=seed["double_gap_index"],
                      eligible_modifications=eligible)
        if answer["status"] == "safe":
            answer["physical_coverage"] = physical_signature(
                matrix, seed, answer["certificate"]["targets"])
        verification_started = monotonic()
        verify_answer(matrix, seed, candidate, answer)
        answer["final_verification_seconds"] = round(monotonic() - verification_started, 6)
        answer["elapsed_seconds"] = round(monotonic() - candidate_started, 6)
        if answer["status"] == "unsafe":
            witness = answer["witness"]
            attacks[tuple(witness["targets"])] = witness
            for modification in candidate["modifications"]:
                if modification["phase"] == 1:
                    single_attacks.setdefault(modification["added"][0], []).append(witness)
        elif answer["status"] == "safe":
            certified_progress.append({"candidate_id": candidate["id"], "occurrences": [
                {key: row[key] for key in ("occurrence", "covered", "gained_from_seed",
                                           "lost_from_seed", "gained_from_baseline",
                                           "lost_from_baseline")}
                for row in answer["physical_coverage"]]})
        answer_path = answers_dir / f"{candidate['id']}.json.gz"
        write_json_new(answer_path, answer)
        counts[answer["status"]] += 1
        statuses[candidate["id"]] = answer["status"]
        performed += 1
        event({"event": "candidate_finished", "candidate_id": candidate["id"],
               "status": answer["status"], "sha256": file_sha256(answer_path),
               "seconds": answer["elapsed_seconds"],
               "coverage": answer.get("physical_coverage", [])})
    result = {"seed": seed["double_gap_index"], "status": reason or "selected_scope_exhausted",
              "phase": options["phase"], "counts": dict(counts),
              "candidate_statuses": statuses, "seconds": round(monotonic() - started, 6),
              "certified_progress": certified_progress,
              "closed_within_attack_guided_scope": reason is None and counts["unknown"] == 0,
              "scope_note": ("Ineligible removals were not tested; "
                             "this is not full one-swap closure.")}
    write_json_new(directory / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--source-root", type=Path, default=Path.cwd())
    parser.add_argument("--seeds", type=int, nargs="*")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--phase", choices=("singles", "all"), default="all")
    parser.add_argument("--search-seconds", type=float, default=15)
    parser.add_argument("--proof-seconds", type=float, default=60)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--minimize-seconds", type=float, default=2)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--seed-seconds", type=float, default=3600)
    parser.add_argument("--max-candidates", type=int, default=100_000)
    parser.add_argument("--min-free-gib", type=float, default=8)
    parser.add_argument("--stop-at", default="2026-09-06T00:59:00+00:00")
    parser.add_argument("--stop-reserve", type=float, default=120)
    parser.add_argument("--resume-from", type=Path, action="append", default=[])
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output directory must be new; --resume-from keeps earlier artifacts intact")
    if (args.workers < 1 or args.search_seconds <= 0 or args.proof_seconds <= 0
            or args.max_states < 0 or args.minimize_seconds < 0 or args.minimize_states < 0
            or args.seed_seconds <= 0 or args.max_candidates < 1 or args.min_free_gib < 0
            or args.stop_reserve < 0):
        parser.error("invalid resource or search budgets")
    stop = datetime.fromisoformat(args.stop_at)
    if stop.tzinfo is None:
        parser.error("--stop-at requires an explicit UTC offset")
    if stop > datetime(2026, 9, 6, 0, 59, tzinfo=UTC):
        parser.error("stop time exceeds the authorized research cutoff")
    matrix = read_json(args.matrix)
    if matrix["schema"] != SCHEMA:
        parser.error("wrong matrix schema")
    chosen = matrix["seeds"] if args.seeds is None else [
        seed for seed in matrix["seeds"] if seed["double_gap_index"] in args.seeds]
    if not chosen or (args.seeds is not None
                      and {s["double_gap_index"] for s in chosen} != set(args.seeds)):
        parser.error("empty selection or unknown seed number")
    args.output.mkdir(parents=True)
    options = {key: value for key, value in vars(args).items()
               if key not in ("matrix", "output", "workers", "seeds", "stop_at")}
    options.update(binary=str(args.binary.resolve()), source_root=str(args.source_root.resolve()),
                   resume_from=[str(path.resolve()) for path in args.resume_from],
                   stop_epoch=stop.timestamp(), matrix_sha256=file_sha256(args.matrix))
    sources = {"matrix": options["matrix_sha256"], "binary": file_sha256(args.binary)}
    root = Path(__file__).resolve().parents[1]
    for relative in ("src/connectplay/target_strengthening.py",
                     "src/connectplay/block_residual.py", "src/connectplay/block_native.py",
                     "src/connectplay/block_grouped.py", "src/connectplay/block_proof_cache.py",
                     "src/connectplay/block_coverage.py", "src/connectplay/block_search.py",
                     "src/connectplay/game.py",
                     "tools/run_target_strengthening.py"):
        sources[relative] = file_sha256(root / relative)
    write_json_new(args.output / "launch.json", {"options": options, "workers": args.workers,
                                               "sources": sources,
                                               "seeds": [s["double_gap_index"] for s in chosen]})
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(run_seed, matrix, seed, str(args.output.resolve()), options):
                   seed["double_gap_index"] for seed in chosen}
        for future in as_completed(pending):
            try:
                result = future.result()
            except Exception as error:
                result = {"seed": pending[future], "status": "worker_error",
                          "error": f"{type(error).__name__}: {error}"}
            results.append(result)
            print(json.dumps(result), flush=True)
    write_json_new(args.output / "summary.json", {
        "matrix_sha256": options["matrix_sha256"], "sources": sources,
        "results": sorted(results, key=lambda row: row["seed"])})


if __name__ == "__main__":
    main()
