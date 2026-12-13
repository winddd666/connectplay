"""Guarded finite proof conversions and cold audits of closed boundary results."""

import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def worker(job, output):
    from connectplay.potential_compression import json_digest

    project = Path(__file__).resolve().parents[1]
    output.mkdir()
    started = monotonic()
    if digest(job["source"]) != job["source_sha256"]:
        raise ValueError("frozen proof or boundary result changed")
    write_new(output / "job.json", job)
    if job["kind"] == "boundary_cold_replay":
        from search_boundary_followup import verify_result

        from connectplay.boundary_evidence import BoundaryPolicyManager
        from connectplay.boundary_extension import read_record

        record = read_record(Path(job["source"]))
        if record["source_case"]["case_index"] != job["case_index"]:
            raise ValueError("boundary case label differs from its frozen input")
        manager = BoundaryPolicyManager()
        verify_result(record, manager=manager)
        report = {"verified": True, "kind": job["kind"], "name": job["name"],
                  "source": job["source"], "source_sha256": job["source_sha256"],
                  "case_index": job["case_index"], "status": record["status"],
                  "coverage": {key: record["best"]["coverage"][key]
                               for key in ("covered", "total")},
                  "required_gains_retained": record["coverage_changes"][
                      "required_gain_ids_retained"],
                  "cold_independent_policy_replays": len(manager.checked),
                  "checked_policy_states": sum(identity[-1] for identity in manager.checked),
                  "safe_pool": len(record["safe_pool"]), "attacks": len(record["attacks"]),
                  "checked_attack_states": sum(row["checked_states"] for row in record["attacks"]),
                  "unknown": len(record["unknown"]), "unknown_is_not_exclusion": True}
    elif job["kind"] == "negative_witness_chunk":
        from replay_boundary_witnesses import run_worker

        path = output / "witness-replays.json"
        run_worker(Path(job["source"]), path)
        results = json.loads(path.read_text())["records"]
        if any(not row["verified"] or row["defender"] is not False for row in results):
            raise ValueError("negative witness chunk contains an unverified or wrong-side proof")
        report = {"verified": True, "kind": job["kind"], "name": job["name"],
                  "source": job["source"], "source_sha256": job["source_sha256"],
                  "witness_count": len(results),
                  "checked_states": sum(row["checked_states"] for row in results),
                  "replay_report_sha256": digest(path)}
    elif job["kind"] == "compression_comparison":
        potential = output / "potential"
        command = [sys.executable, str(project / "tools/compress_residual_potential.py"),
                   job["source"], str(potential), "--input-sha256", job["source_sha256"],
                   "--selector", json.dumps(job["selector"]),
                   "--expected-states", str(job["expected_states"])]
        with (output / "potential.stdout").open("x") as stdout, (
                output / "potential.stderr").open("x") as stderr:
            subprocess.run(command, stdout=stdout, stderr=stderr, check=True)
        first = json.loads((potential / "result.json").read_text())
        if (not first["verified"] or first["size"] != job["size"]
                or first["source_targets_sha256"] != json_digest(job["targets"])):
            raise ValueError("compressed proof identity differs from frozen representative")
        pairing = output / "pairing"
        command = [sys.executable, str(project / "tools/compress_residual_pairing.py"),
                   str(potential / "certificate.json.gz"), str(pairing), "--source-sha256",
                   first["output_file_sha256"], "--source-verification",
                   str(potential / "result.json"), "--pairing-nodes", "128",
                   "--seconds", str(job.get("pairing_seconds", 600)),
                   "--max-states", "5000000"]
        with (output / "pairing.stdout").open("x") as stdout, (
                output / "pairing.stderr").open("x") as stderr:
            pairing_run = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
        report = {"verified": True, "kind": job["kind"], "name": job["name"],
                  "source": job["source"], "source_sha256": job["source_sha256"],
                  "potential": {key: value for key, value in first.items()
                                if key not in ("targets", "sources")},
                  "pairing_exit_code": pairing_run.returncode,
                  "pairing_verified": False, "game_search_calls": 0}
        if (pairing / "result.json").exists():
            second = json.loads((pairing / "result.json").read_text())
            if (not second.get("verified") or second["source_sha256"] != first[
                    "output_file_sha256"] or second["targets"] != job["targets"]):
                raise ValueError("pairing conversion lacks an exact verified source binding")
            report.update(pairing_verified=True, pairing={
                key: value for key, value in second.items() if key not in ("targets", "sources")})
        else:
            report["pairing_status"] = "conversion_unresolved_original_safe_proof_retained"
            if (pairing / "failure.json").exists():
                report["pairing_failure"] = json.loads((pairing / "failure.json").read_text())
    else:
        raise ValueError("unsupported finite proof task")
    if digest(job["source"]) != job["source_sha256"]:
        raise ValueError("source changed during cold verification or conversion")
    report.update(seconds=monotonic() - started,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  finished_utc=datetime.now(UTC).isoformat())
    write_new(output / "result.json", report)
    print(json.dumps(report), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--worker-index", type=int)
    args = parser.parse_args()
    matrix = json.loads(args.matrix.read_text())
    jobs = [matrix["control"], *matrix["jobs"]]
    if args.worker_index is not None:
        worker(jobs[args.worker_index], args.output)
        return 0
    if not 1 <= args.workers <= len(os.sched_getaffinity(0)):
        raise ValueError("workers exceed the guarded CPU allocation")
    args.output.mkdir(parents=True)
    started = monotonic()
    script = Path(__file__).resolve()
    names = [job["name"] for job in jobs]
    if len(names) != len(set(names)) or any(
            Path(name).name != name or name in (".", "..") for name in names):
        raise ValueError("matrix needs distinct simple job names")
    write_new(args.output / "launch.json", {"matrix_sha256": digest(args.matrix),
              "jobs": jobs, "workers": args.workers, "started_utc": datetime.now(UTC).isoformat()})

    def run(index):
        job = jobs[index]
        directory = args.output / job["name"]
        command = [sys.executable, str(script), str(args.matrix.resolve()), str(directory),
                   "--worker-index", str(index)]
        with (args.output / (job["name"] + ".stdout")).open("x") as stdout, (
                args.output / (job["name"] + ".stderr")).open("x") as stderr:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
        row = {"name": job["name"], "kind": job["kind"], "exit_code": result.returncode,
               "verified": False}
        if (directory / "result.json").exists():
            row.update(json.loads((directory / "result.json").read_text()))
            row["result_sha256"] = digest(directory / "result.json")
        return row

    control = run(0)
    write_new(args.output / "control.json", control)
    if (not control["verified"] or not control.get("pairing_verified")
            or control.get("pairing_exit_code") != 0
            or control["exit_code"] != 0):
        raise ValueError("known proof conversion and independent replay control failed")
    completed = [control]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(run, index): index for index in range(1, len(jobs))}
        for future in as_completed(pending):
            try:
                row = future.result()
            except Exception as error:
                job = jobs[pending[future]]
                row = {"name": job["name"], "kind": job["kind"], "verified": False,
                       "status": "worker_report_failure", "error": repr(error), "exit_code": None}
            completed.append(row)
            write_new(args.output / f"progress-{len(completed):03d}.json", {
                "completed": len(completed), "planned": len(jobs), "latest": row,
                "seconds": monotonic() - started})
            print(json.dumps(row), flush=True)
    report = {"planned": len(jobs), "completed": len(completed), "results": completed,
              "seconds": monotonic() - started,
              "all_pairing_comparisons_verified": all(row.get("pairing_verified") for row in
                  completed if row["kind"] == "compression_comparison"),
              "successful": all(row["verified"] and row["exit_code"] == 0 for row in completed)}
    write_new(args.output / "batch.json", report)
    return 0 if report["successful"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
