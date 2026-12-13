"""Mine a disjoint interval of the frozen 739-class paired large-type frontier.

Reads the existing 750 screen records without modifying them. Every shard must
have a fresh output directory; a resume must match all hashes and the interval.
This deliberately emits only a partial summary, never a complete catalog.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from connectplay.immutable_records import read_record
from tools import mine_paired_large_forcing_survivors as miner

EXPECTED_MINER_SHA = "d2b830415c88eafc4301a91ea39df525eb64350775708f4076506724102de890"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("survivors", type=Path)
    parser.add_argument("screen_snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--stop", type=int, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.start < args.stop <= 739 or not 1 <= args.workers <= 8:
        parser.error("require 0 <= start < stop <= 739 and workers in 1..8")
    base_sha = miner.digest(Path(miner.__file__))
    if base_sha != EXPECTED_MINER_SHA:
        raise ValueError("frozen underlying miner source differs")
    source_run, source_run_sha = read_record(args.screen_snapshot / "run.json")
    manifest_sha, _, catalog_sha, source_audit_sha, _, survivor_sha, models, candidates = (
        miner.load_inputs(
            args.snapshot.resolve(strict=True),
            args.survivors.resolve(strict=True),
            miner.EXPECTED_SURVIVORS_SHA256,
        )
    )
    if (
        source_run["current_tool_sha256"] != base_sha
        or source_run["retry_manifest_sha256"] != manifest_sha
        or source_run["retry_catalog_sha256"] != catalog_sha
        or source_run["retry_source_audit_sha256"] != source_audit_sha
        or source_run["survivors_sha256"] != survivor_sha
    ):
        raise ValueError("source screen run differs")
    by_key = defaultdict(list)
    screens = {}
    screen_hashes = []
    for candidate in candidates:
        path = args.screen_snapshot / "screens" / f"screen-{candidate['task_index']:03d}.json.gz"
        row = miner.existing_screen(path, candidate)
        screens[candidate["task_index"]] = row
        screen_hashes.append(miner.digest(path))
        by_key[tuple(row["refined_incidence_key"])].append(candidate)
    tasks = []
    for key in sorted(
        by_key,
        key=lambda key: (
            not any(screens[row["task_index"]]["survivor_hits"] for row in by_key[key]),
            key,
        ),
    ):
        observations = by_key[key]
        hits = {tuple(screens[row["task_index"]]["survivor_hit_indices"]) for row in observations}
        if len(hits) != 1:
            raise ValueError("isomorphic raw classes have differing hit sets")
        representative = min(
            observations,
            key=lambda row: (
                row["checked_states"],
                row["attack_json_bytes"],
                row["result_file"],
                row["core_index"],
            ),
        )
        tasks.append(
            {
                **representative,
                "raw_key_sha256": miner.value_digest(list(key)),
                "raw_observations": len(observations),
                "survivor_hit_indices": list(next(iter(hits))),
                "maximum_maker_moves": source_run["maximum_maker_moves"],
            }
        )
    if len(tasks) != 739:
        raise ValueError("frozen task count differs")
    identity = {
        "schema": "connectplay-paired-large-forcing-shard-run-v1",
        "source_run_sha256": source_run_sha,
        "screen_hashes_sha256": miner.value_digest(screen_hashes),
        "base_miner_sha256": base_sha,
        "shard_tool_sha256": miner.digest(Path(__file__)),
        "start_inclusive": args.start,
        "stop_exclusive": args.stop,
        "tasks_sha256": miner.value_digest(tasks),
        "total_raw_classes": 739,
        "scope": "partial independent interval; not a complete catalog",
    }
    args.output.mkdir(exist_ok=True)
    minimized = args.output / "minimized"
    minimized.mkdir(exist_ok=True)
    run_path = args.output / "run.json"
    if run_path.exists():
        old, run_sha = read_record(run_path)
        if old != identity:
            raise ValueError("shard resume identity differs")
    else:
        run_sha = miner.write_new_durable(run_path, identity)
    if args.plan_only:
        print({"run_sha256": run_sha, "identity": identity}, flush=True)
        return
    rows = {}
    pending = []
    for index in range(args.start, args.stop):
        path = minimized / f"minimize-{index:03d}.json.gz"
        if path.exists():
            miner.existing_minimization(path, tasks[index])
            rows[index] = miner.digest(path)
        else:
            pending.append(index)
    with ProcessPoolExecutor(
        max_workers=args.workers, initializer=miner.initialize_screen, initargs=(models,)
    ) as executor:
        futures = {
            executor.submit(miner.minimize_candidate, tasks[index]): index for index in pending
        }
        for future in as_completed(futures):
            index = futures[future]
            row = future.result()
            path = minimized / f"minimize-{index:03d}.json.gz"
            rows[index] = miner.write_new_durable(path, row)
            print(
                {
                    "index": index,
                    "status": row["status"],
                    "sha256": rows[index],
                    "completed": len(rows),
                    "shard_size": args.stop - args.start,
                },
                flush=True,
            )
    summary = {
        "schema": "connectplay-paired-large-forcing-shard-summary-v1",
        "shard_run_sha256": run_sha,
        "complete_interval_only": True,
        "rows": [{"index": index, "sha256": rows[index]} for index in sorted(rows)],
        "scope": identity["scope"],
    }
    path = args.output / "partial-summary.json"
    if path.exists():
        old, _ = read_record(path)
        if old != summary:
            raise ValueError("existing shard summary differs")
    else:
        miner.write_new_durable(path, summary)


if __name__ == "__main__":
    main()
