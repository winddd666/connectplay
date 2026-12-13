"""Run the nine frozen boundary experiments inside one guarded research session."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

ORDER = (2, 5, 8, 1, 0, 3, 6, 4, 7)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")


def resource_state(root):
    memory = next(int(line.split()[1]) * 1024
                  for line in Path("/proc/meminfo").read_text().splitlines()
                  if line.startswith("MemAvailable:"))
    disk = os.statvfs(root)
    return {"memory_available": memory, "disk_available": disk.f_bavail * disk.f_frsize}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--seconds", type=float, default=900)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--local-seconds", type=float, default=45)
    parser.add_argument("--process-timeout", type=float, default=90)
    parser.add_argument("--stop-at-utc", default="2026-09-06T00:59:00+00:00")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if (not root.is_relative_to("/home/amax/xzq") or args.workers != 6
            or args.seconds <= 0 or args.max_states < 0):
        parser.error("this frozen batch requires its xzq root, six workers and valid limits")
    stop_at = datetime.fromisoformat(args.stop_at_utc)
    if stop_at.tzinfo is None or datetime.now(UTC) >= stop_at:
        parser.error("authorized computation interval has ended")
    source_manifest = json.loads((root / "deployment-manifest.json").read_text())
    verified = []
    for row in source_manifest["files"]:
        path = (root / row["path"]).resolve(strict=True)
        if not path.is_relative_to(root) or sha256_file(path) != row["sha256"]:
            raise ValueError("frozen deployment file hash mismatch")
        verified.append(row["path"])
    extra_manifest = json.loads((root / "launch-files.json").read_text())
    for row in extra_manifest["files"]:
        path = (root / row["path"]).resolve(strict=True)
        if not path.is_relative_to(root) or sha256_file(path) != row["sha256"]:
            raise ValueError("guarded launch file hash mismatch")
    frontier = root / "certificates/defense-boundary-extension-v1/frontier.json"
    manifest = json.loads(frontier.read_text())
    if (manifest["schema"] != "connectplay-boundary-extension-frontier-v1"
            or len(manifest["cases"]) != len(ORDER)):
        raise ValueError("batch frontier differs from the declared nine cases")
    output = root / "results"
    output.mkdir()
    write_new(output / "batch-config.json", {
        "order": list(ORDER), "workers": args.workers, "limits": vars(args),
        "pid": os.getpid(), "session": os.getsid(0), "process_group": os.getpgrp(),
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "source_archive_sha256": source_manifest["sha256"],
        "launch_files_sha256": sha256_file(root / "launch-files.json"),
        "verified_source_files": verified, "frontier_sha256": sha256_file(frontier),
        "native_sha256": sha256_file(root / "native/local_game_residual"),
        "initial_resources": resource_state(root),
    })
    mutex = threading.Lock()
    started = monotonic()
    completed = []
    with (output / "batch-events.jsonl").open("x", buffering=1) as events:
        def emit(row):
            with mutex:
                events.write(json.dumps({"utc": datetime.now(UTC).isoformat(), **row},
                                        separators=(",", ":")) + "\n")

        def run_case(index):
            row = manifest["cases"][index]
            resources = resource_state(root)
            if (datetime.now(UTC) >= stop_at or resources["memory_available"] < 64 * 1024**3
                    or resources["disk_available"] < 8 * 1024**3):
                result = {"case_index": index, "name": row["name"], "status": "resource_stop",
                          "mathematical_conclusion": False, "resources": resources}
                emit({"event": "case_not_started", **result})
                return result
            path = frontier.parent / row["path"]
            if sha256_file(path) != row["sha256"]:
                raise ValueError("case changed after source verification")
            case_output = output / f"case-{index:02d}"
            command = [sys.executable, str(root / "tools/search_boundary_extension.py"),
                       str(frontier), str(case_output), "--case-index", str(index),
                       "--native", str(root / "native/local_game_residual"),
                       "--seconds", str(args.seconds), "--max-states", str(args.max_states),
                       "--local-seconds", str(args.local_seconds),
                       "--process-timeout", str(args.process_timeout),
                       "--max-rounds", "1000", "--preserve", "gains",
                       "--stop-at-utc", args.stop_at_utc]
            stdout_path = root / f"logs/case-{index:02d}.stdout"
            stderr_path = root / f"logs/case-{index:02d}.stderr"
            tick = monotonic()
            with stdout_path.open("x") as stdout, stderr_path.open("x") as stderr:
                # Keep the child in the registered session so the guard sees every descendant.
                process = subprocess.Popen(command, cwd=root, stdin=subprocess.DEVNULL,
                                           stdout=stdout, stderr=stderr)
                emit({"event": "case_started", "case_index": index, "name": row["name"],
                      "pid": process.pid, "session": os.getsid(process.pid), "command": command,
                      "stdout": str(stdout_path.relative_to(root)),
                      "stderr": str(stderr_path.relative_to(root)), "resources": resources})
                returncode = process.wait()
            result = {"case_index": index, "name": row["name"], "returncode": returncode,
                      "wall_seconds": round(monotonic() - tick, 6),
                      "status": "process_failed", "independently_verified": False}
            summary_path = case_output / "summary.json"
            verification_path = case_output / "verification.json"
            if returncode == 0 and summary_path.exists() and verification_path.exists():
                summary = json.loads(summary_path.read_text())
                verification = json.loads(verification_path.read_text())
                digest = sha256_file(case_output / "result.json.gz")
                if (verification.get("verified") is not True
                        or verification["sha256"] != digest or summary["sha256"] != digest):
                    raise ValueError("final boundary proof replay is not bound to its result")
                result.update(status=summary["status"], independently_verified=True,
                              summary=summary, result_sha256=digest,
                              verification_sha256=sha256_file(verification_path))
            emit({"event": "case_finished", **result})
            return result

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            pending = {pool.submit(run_case, index): index for index in ORDER}
            for future in as_completed(pending):
                index = pending[future]
                try:
                    result = future.result()
                except Exception as error:
                    result = {"case_index": index, "status": "driver_exception",
                              "independently_verified": False,
                              "error": f"{type(error).__name__}: {error}"}
                    emit({"event": "case_driver_exception", **result})
                completed.append(result)
                write_new(output / f"completed-{len(completed):02d}.json", {
                    "results": sorted(completed, key=lambda row: row["case_index"]),
                    "completed": len(completed), "total": len(ORDER),
                    "elapsed_seconds": round(monotonic() - started, 6)})
                print(json.dumps(result), flush=True)
    report = {"schema": "connectplay-boundary-batch-v1", "results": sorted(
        completed, key=lambda row: row["case_index"]), "submitted_order": list(ORDER),
        "counts": dict(Counter(row["status"] for row in completed)),
        "independently_verified": sum(row.get("independently_verified", False)
                                      for row in completed),
        "elapsed_seconds": round(monotonic() - started, 6)}
    write_new(output / "batch.json", report)
    return 0 if report["independently_verified"] == len(ORDER) else 1


if __name__ == "__main__":
    sys.exit(main())
