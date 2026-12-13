"""Large-area coverage search with immutable proof objects and compact snapshots."""

import argparse
import gc
import gzip
import hashlib
import json
import resource
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_coverage import line_report, search_coverage, verify_partial
from connectplay.block_residual import ResidualLocalGame
from connectplay.block_search import BandTiling
from connectplay.proof_artifacts import ProofArtifacts
from tools.search_large_area_coverage import pairing_initial


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, record):
    with path.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--case-index", type=int, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=600)
    parser.add_argument("--local-seconds", type=float, default=45)
    parser.add_argument("--process-timeout", type=float, default=120)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=20260905)
    parser.add_argument("--pairing-random", type=int, default=24)
    parser.add_argument("--checkpoint-seconds", type=float, default=30)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--resume-sha256")
    parser.add_argument("--stop-at", default="2026-09-06T00:59:00+00:00")
    args = parser.parse_args()
    stop = datetime.fromisoformat(args.stop_at)
    if stop.tzinfo is None or stop > datetime(2026, 9, 6, 0, 59, tzinfo=UTC):
        parser.error("an explicit stop time within the authorized window is required")
    if args.output.exists() or args.checkpoint_seconds <= 0:
        parser.error("need a new output directory and positive checkpoint interval")
    frontier = json.loads(args.frontier.read_text())
    if (frontier["schema"] != "connectplay-large-area-frontier-v1"
            or not 0 <= args.case_index < len(frontier["cases"])):
        parser.error("invalid frontier or case index")
    case = frontier["cases"][args.case_index]
    tiling = BandTiling.from_dict(case["tiling"])
    if tiling.size != case["area"]:
        parser.error("frontier geometry has a different area")
    args.output.mkdir(parents=True)
    store = ProofArtifacts(args.output / "objects", tiling.size)
    started = monotonic()
    initial, initialization = pairing_initial(tiling, case["k"], args.seed, args.pairing_random)
    provided = case["initial_certificates"]
    if line_report(tiling, case["k"], provided)["covered"] >= line_report(
            tiling, case["k"], initial)["covered"]:
        initial, initialization = provided, {"method": "provided_initial_certificates"}
    resume = None
    if args.resume is not None:
        if args.resume_sha256 is None or digest(args.resume) != args.resume_sha256:
            parser.error("resume must match its explicitly audited SHA256")
        with gzip.open(args.resume, "rt") as stream:
            resume = json.load(stream)
        if (resume["frontier_case_index"] != args.case_index
                or resume["parent_sha256"] != digest(args.frontier)):
            parser.error("resume belongs to another original frontier case")
    metadata = {"name": case["name"], "frontier_case_index": args.case_index,
                "parent_sha256": digest(args.frontier), "parent_mapping": case["parent"],
                "native_sha256": digest(args.native), "initialization": initialization,
                "resume_sha256": args.resume_sha256,
                "storage": "immutable per-case proof objects and numbered reference snapshots"}
    config = {**metadata, "arguments": {key: str(value) if isinstance(value, Path) else value
                                        for key, value in vars(args).items()},
              "source_sha256": {"driver": digest(Path(__file__)),
                                "proof_artifacts": digest(Path(__file__).parents[1]
                                    / "src/connectplay/proof_artifacts.py")}}
    write_new(args.output / "config.json", config)
    version, checkpoint_time = 0, 0

    def checkpoint(result):
        nonlocal version, checkpoint_time
        if monotonic() - checkpoint_time >= args.checkpoint_seconds:
            store.write(args.output / f"snapshot-{version:06d}.json.gz", {**result, **metadata})
            version += 1
            checkpoint_time = monotonic()

    remaining = (stop - datetime.now(UTC)).total_seconds()
    if remaining < 180:
        write_new(args.output / "deadline-stop.json", {"status": "not_started_before_deadline"})
        return 1
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        def event(record):
            events.write(json.dumps(store.encode(record), separators=(",", ":")) + "\n")

        result = search_coverage(
            tiling, case["k"], initial=initial, resume=resume,
            game_factory=partial(ResidualLocalGame, binary=args.native.resolve(),
                                 process_timeout=args.process_timeout),
            max_states=args.max_states, max_seconds=min(args.seconds, remaining - 180),
            max_rounds=args.max_rounds, minimize_states=args.minimize_states,
            seed=args.seed, on_local_limit="skip", local_seconds=args.local_seconds,
            share_attacks=True, candidate_mode="improve", exclude_setup=True,
            on_checkpoint=checkpoint, on_event=event)
    result.update(metadata)
    result_digest = store.write(args.output / "result.json.gz", result)
    summary = {key: result[key] for key in (
        "name", "frontier_case_index", "status", "upper_bound", "rounds", "local_calls",
        "local_states", "setup_seconds", "search_seconds", "upper_bound_basis")}
    summary.update(covered=result["coverage"]["covered"], total=result["coverage"]["total"],
                   unresolved=len(result["unresolved"]), attacks=len(result["attack_pool"]),
                   defenses=len(result["defense_pool"]), sha256=result_digest)
    # Reload the persisted objects for the one complete final replay. Releasing
    # transient search graphs first avoids simultaneously retaining two large pools.
    result, resume = None, None
    gc.collect()
    replay_started = monotonic()
    reconstructed = store.read(args.output / "result.json.gz")
    verify_partial(reconstructed)
    verification = {"verified": True, "result_sha256": result_digest,
                    "seconds": monotonic() - replay_started,
                    "object_files": len(list(store.directory.glob("*.json.gz"))),
                    "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write_new(args.output / "verification.json", verification)
    summary.update(verification_seconds=verification["seconds"],
                   whole_seconds=monotonic() - started, peak_rss_kib=verification["peak_rss_kib"])
    write_new(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
