"""Replay a saved large-area result without repeating its original search."""

import argparse
import gzip
import hashlib
import json
import resource
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from connectplay.block_coverage import verify_partial
from connectplay.block_grouped import decode_tiling
from connectplay.block_proof_cache import LOCAL_PROOF_CACHE


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--index", type=int, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    started = monotonic()
    stages = {}
    stage = "source_binding"
    result = {"index": args.index, "started_utc": datetime.now(UTC).isoformat(),
              "input": str(args.input.resolve()), "verified": False,
              "new_search_performed": False, "failure_is_mathematical_exclusion": False}

    def event(name):
        with (args.output / "events.jsonl").open("a") as stream:
            stream.write(json.dumps({"stage": name, "seconds": monotonic() - started,
                                     "peak_rss_kib": resource.getrusage(
                                         resource.RUSAGE_SELF).ru_maxrss}) + "\n")

    event(stage)
    mark = monotonic()
    try:
        plan = json.loads(args.plan.read_text())
        rows = plan["validation_only"] + plan["resume_after_validation"]
        row = next(row for row in rows if row["index"] == args.index)
        expected = row["reusable_source"]
        actual = digest(args.input)
        if actual != expected["sha256"] or args.input.stat().st_size != expected["bytes"]:
            raise ValueError("saved record does not match the audited source")
        result.update(input_sha256=actual, plan_sha256=digest(args.plan),
                      source_status=row["status"])
        stages[stage] = monotonic() - mark
        stage, mark = "parse", monotonic()
        event(stage)
        with gzip.open(args.input, "rt") as stream:
            record = json.load(stream)
        if (record["frontier_case_index"] != args.index
                or record["parent_sha256"] != plan["frontier_sha256"]
                or record["native_sha256"] != plan["native_sha256"]
                or decode_tiling(record["tiling"]) != decode_tiling(row["tiling"])):
            raise ValueError("saved record belongs to another frozen case")
        stages[stage] = monotonic() - mark
        stage, mark = "independent_full_replay", monotonic()
        event(stage)
        verify_partial(record)
        stages[stage] = monotonic() - mark
        result.update(verified=True, coverage=record["coverage"],
                      prior_search_status=record["status"],
                      prior_upper_bound=record["upper_bound"],
                      proof_upper_bound_basis=record["upper_bound_basis"],
                      attacks=len(record.get("attack_pool", [])),
                      defenses=len(record.get("defense_pool", [])),
                      unresolved=len(record.get("unresolved", [])))
        # Detailed gaps remain in the source; this summary does not duplicate them.
        result["coverage"] = {key: record["coverage"][key] for key in ("covered", "total")}
    except Exception as error:
        stages[stage] = monotonic() - mark
        result.update(error_type=type(error).__name__, error=str(error), failed_stage=stage)
    result.update(stage_seconds=stages, seconds=monotonic() - started,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  proof_cache=LOCAL_PROOF_CACHE.stats)
    write_new(args.output / "verification.json", result)
    print(json.dumps(result), flush=True)
    return 0 if result["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
