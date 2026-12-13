"""Recover closed boundary evidence using fresh processes for every large proof."""

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

from connectplay.block_coverage import verify_partial
from connectplay.block_residual import replay_residual
from connectplay.block_search import BandTiling
from connectplay.boundary_extension import (
    covered_ids,
    physical_lines,
    read_record,
    write_new_record,
)


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(data)
    return value.hexdigest()


def run_worker(job_path, output):
    job = read_record(job_path)
    started = monotonic()
    rows = []
    for spec in job["records"]:
        path = Path(spec["path"])
        if digest(path) != spec["sha256"]:
            raise ValueError("frozen boundary evidence changed before replay")
        record = read_record(path)
        tick = monotonic()
        if spec["type"] == "witness":
            # Directly use the existing independent set-based checker. Avoid the
            # full-payload cache and keep only this one large proof resident.
            count = replay_residual(record["size"], record["targets"], record["proof"],
                                    record["defender"])
            if count != record["checked_states"]:
                raise ValueError("isolated boundary witness replay count mismatch")
            result = {"targets": record["targets"], "size": record["size"],
                      "defender": record["defender"], "kind": record["kind"],
                      "checked_states": count, "round": record["round"]}
        else:
            verify_partial(record)
            tiling = BandTiling.from_dict(record["tiling"])
            if record["tiling"] != spec["tiling"] or record["k"] != 7:
                raise ValueError("recovered lower-bound geometry mismatch")
            actual = covered_ids(physical_lines(tiling, 7), record["certificates"])
            if not set(spec["required_gains"]) <= actual:
                raise ValueError("recovered lower bound lost its seed's required gains")
            result = {"coverage": record["coverage"], "required_gains": spec["required_gains"]}
        rows.append({**spec, **result, "verified": True, "seconds": monotonic() - tick})
    write_new_record(output, {"schema": "connectplay-boundary-isolated-replay-v1",
                              "job": str(job_path), "records": rows,
                              "seconds": monotonic() - started})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--job", type=Path)
    parser.add_argument("--job-output", type=Path)
    args = parser.parse_args()
    if args.job:
        run_worker(args.job, args.job_output)
        return
    if args.source is None or args.output is None or args.output.exists() or args.workers != 6:
        parser.error("a new output directory, closed source batch and six workers are required")
    source = args.source.resolve(strict=True)
    exit_record = read_record(source / "exit.json")
    if exit_record["remaining_members"] != 0:
        parser.error("source batch still has live registered members")
    frontier = read_record(source / "certificates/defense-boundary-extension-v1/frontier.json")
    batch = read_record(source / "results/batch.json")
    args.output.mkdir(parents=True)
    jobs_dir = args.output / "jobs"
    jobs_dir.mkdir()
    reports_dir = args.output / "reports"
    reports_dir.mkdir()
    logs = args.output / "logs"
    logs.mkdir()
    cases, jobs = [], []
    for row in frontier["cases"]:
        case_path = source / "certificates/defense-boundary-extension-v1" / row["path"]
        if digest(case_path) != row["sha256"]:
            raise ValueError("source boundary parent hash mismatch")
        case = read_record(case_path)
        directory = source / "results" / f"case-{row['case_index']:02d}"
        events = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()
                  if line.strip()]
        specs = []
        positives, negatives = [], []
        for event in events:
            if event["event"] != "verified_witness_saved":
                continue
            path = directory / event["path"]
            if not path.resolve(strict=True).is_relative_to(directory):
                raise ValueError("witness path escapes its frozen source case")
            spec = {"type": "witness", "case_index": row["case_index"],
                    "path": str(path), "sha256": event["sha256"],
                    "bytes": path.stat().st_size}
            specs.append(spec)
            (positives if event["defender"] else negatives).append(spec)
        for spec in sorted(positives, key=lambda spec: -spec["bytes"]):
            jobs.append({"records": [spec], "kind": "single_positive"})
        for index in range(0, len(negatives), 64):
            jobs.append({"records": negatives[index:index + 64], "kind": "small_attack_chunk"})
        best_path = max(directory.glob("best-*.json.gz"))
        jobs.append({"kind": "lower_bound", "records": [{
            "type": "best", "case_index": row["case_index"], "path": str(best_path),
            "sha256": digest(best_path), "tiling": case["tiling"],
            "required_gains": case["comparison"]["core_gained_ids"]}]})
        cases.append({"case_index": row["case_index"], "area": row["area"], "name": row["name"],
                      "parent": str(case_path), "parent_sha256": row["sha256"],
                      "event_sha256": digest(directory / "events.jsonl"),
                      "witnesses": specs, "best_path": str(best_path),
                      "best_sha256": digest(best_path),
                      "original_result": str(directory / "result.json.gz")
                      if (directory / "result.json.gz").exists() else None,
                      "original_result_sha256": digest(directory / "result.json.gz")
                      if (directory / "result.json.gz").exists() else None,
                      "original_final_verified": (directory / "verification.json").exists(),
                      "unknown": [event for event in events if event["event"] == "unknown"]})
    # Replay the largest positive witnesses first while all six slots are free.
    jobs.sort(key=lambda job: (job["kind"] != "single_positive",
                              -max(spec.get("bytes", 0) for spec in job["records"])))
    manifest = {"schema": "connectplay-boundary-recovery-input-v1", "source": str(source),
                "source_exit": exit_record, "source_exit_sha256": digest(source / "exit.json"),
                "source_batch_sha256": digest(source / "results/batch.json"),
                "source_batch_counts": batch["counts"], "cases": cases, "jobs": len(jobs)}
    write_new_record(args.output / "input-manifest.json", manifest)
    job_paths = []
    for index, job in enumerate(jobs):
        path = jobs_dir / f"job-{index:04d}.json"
        write_new_record(path, job)
        job_paths.append(path)
    started = monotonic()
    completed = []

    def launch(index):
        path = job_paths[index]
        report = reports_dir / f"job-{index:04d}.json"
        with (logs / f"job-{index:04d}.stdout").open("x") as stdout, (
                logs / f"job-{index:04d}.stderr").open("x") as stderr:
            process = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                                      "--job", str(path), "--job-output", str(report)],
                                     cwd=Path.cwd(), stdout=stdout, stderr=stderr,
                                     stdin=subprocess.DEVNULL, check=False)
        result = {"job_index": index, "returncode": process.returncode,
                  "verified": process.returncode == 0 and report.exists()}
        if result["verified"]:
            result.update(report=str(report), report_sha256=digest(report))
        return result

    with ((args.output / "events.jsonl").open("x", buffering=1) as events,
          ThreadPoolExecutor(max_workers=args.workers) as pool):
        pending = [pool.submit(launch, index) for index in range(len(jobs))]
        for future in as_completed(pending):
            result = future.result()
            completed.append(result)
            events.write(json.dumps(result) + "\n")
            print(json.dumps({**result, "completed": len(completed), "total": len(jobs)}),
                  flush=True)
    if not all(row["verified"] for row in completed):
        write_new_record(args.output / "incomplete.json", {
            "jobs": completed, "seconds": monotonic() - started})
        return 1
    records = [record for row in completed
               for record in read_record(Path(row["report"]))["records"]]
    expected = {(spec["path"], spec["sha256"]) for job in jobs for spec in job["records"]}
    actual = {(record["path"], record["sha256"]) for record in records}
    if actual != expected or len(records) != len(expected):
        raise ValueError("isolated replay reports do not cover the frozen evidence exactly once")
    recovered = []
    for case in cases:
        selected = [record for record in records if record["case_index"] == case["case_index"]]
        best = next(record for record in selected if record["type"] == "best")
        witnesses = [record for record in selected if record["type"] == "witness"]
        recovered.append({**case, "verified_best": best, "verified_witnesses": witnesses,
                          "counts": dict(Counter(record["defender"] for record in witnesses))})
    result = {"schema": "connectplay-boundary-recovered-evidence-v1", "cases": recovered,
              "source": str(source), "source_batch_counts": batch["counts"],
              "independently_verified_cases": len(recovered), "independently_verified_witnesses":
              len([record for record in records if record["type"] == "witness"]),
              "job_reports": completed, "seconds": monotonic() - started,
              "search_status_reconstruction": False,
              "meaning": ("complete recovered witness pools and certified lower bounds; "
                          "no new exclusion")}
    write_new_record(args.output / "recovered.json", result)
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("cases", "job_reports")}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
