"""Record the first completed lifecycle from an immutable screen run."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> dict:
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--deadline-epoch", type=float, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.run.parent != Path("/home/amax/xzq"):
        raise RuntimeError("watcher output or run root differs")
    launch = read(args.run / "launch.json")
    if launch.get("job_sha256") != args.job_sha256:
        raise ValueError("watcher launch job differs")
    lifecycles = args.run / "screen-v1/lifecycles"
    while time.time() < args.deadline_epoch:
        paths = sorted(lifecycles.glob("*.json.gz"))
        if paths:
            lifecycle_path = paths[0]
            lifecycle = read(lifecycle_path)
            if lifecycle.get("schema") != "connectplay-four-batch-incremental-lifecycle-v1":
                raise ValueError("first lifecycle schema differs")
            proof_path = args.run / "screen-v1" / lifecycle["proof"]
            proof_sha = digest(proof_path)
            if proof_sha != lifecycle.get("proof_sha256"):
                raise ValueError("first proof hash differs")
            record = {
                "schema": "connectplay-four-batch-incremental-first-result-observation-v1",
                "observed_utc": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                "run": str(args.run),
                "job_sha256": args.job_sha256,
                "launch_pid": launch["pid"],
                "launch_pid_start_ticks": launch["pid_start_ticks"],
                "lifecycle": str(lifecycle_path),
                "lifecycle_sha256": digest(lifecycle_path),
                "proof": str(proof_path),
                "proof_sha256": proof_sha,
                "task_index": lifecycle["task_index"],
                "name": lifecycle["name"],
                "domain": lifecycle["domain"],
                "result_status": lifecycle["result_status"],
                "new_clauses": lifecycle["new_clauses"],
                "separation_rounds": lifecycle["separation_rounds"],
            }
            raw = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
            with args.output.open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            return
        time.sleep(10)


if __name__ == "__main__":
    main()
