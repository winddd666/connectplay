"""Wait for a domain full-union run and seal its committed triplets.

The finalizer is intentionally read-only with respect to the producer tree.  It
writes one new manifest after the producer exits, or a clearly labelled partial
manifest at the soft deadline.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import time
from pathlib import Path
from typing import Any


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def load_gzip_json(path: Path) -> dict[str, Any]:
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"expected gzip JSON object: {path}")
    return value


def process_matches(pid: int, start_ticks: int) -> bool:
    path = Path("/proc") / str(pid) / "stat"
    try:
        stat = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    fields = stat[stat.rfind(")") + 2 :].split()
    return fields[0] != "Z" and int(fields[19]) == start_ticks


def committed_triplet(
    run_root: Path, index: int, job_sha256: str
) -> tuple[dict[str, Any] | None, list[str]]:
    paths = {
        "proof": run_root / "results" / f"{index:03d}.json.gz",
        "audit": run_root / "audits" / f"{index:03d}.json",
        "lifecycle": run_root / "lifecycles" / f"{index:03d}.json",
    }
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        return None, missing

    proof = load_gzip_json(paths["proof"])
    audit = load_json(paths["audit"])
    lifecycle = load_json(paths["lifecycle"])
    hashes = {name: digest(path) for name, path in paths.items()}

    if proof.get("task_index") != index:
        raise ValueError(f"proof task mismatch at {index}")
    if proof.get("job_sha256") != job_sha256:
        raise ValueError(f"proof job mismatch at {index}")
    if audit.get("verified") is not True or audit.get("job_sha256") != job_sha256:
        raise ValueError(f"audit binding mismatch at {index}")
    if audit.get("proof_sha256") != hashes["proof"]:
        raise ValueError(f"audit proof hash mismatch at {index}")
    replay = audit.get("replay", {})
    if replay.get("task_index") != index or replay.get("status") != proof.get("status"):
        raise ValueError(f"audit replay mismatch at {index}")
    if lifecycle.get("task_index") != index:
        raise ValueError(f"lifecycle task mismatch at {index}")
    if lifecycle.get("status") != proof.get("status"):
        raise ValueError(f"lifecycle status mismatch at {index}")
    if lifecycle.get("proof_sha256") != hashes["proof"]:
        raise ValueError(f"lifecycle proof hash mismatch at {index}")
    if lifecycle.get("audit_sha256") != hashes["audit"]:
        raise ValueError(f"lifecycle audit hash mismatch at {index}")

    return (
        {
            "task_index": index,
            "domain": proof.get("domain"),
            "name": proof.get("name"),
            "status": proof.get("status"),
            "proof_path": str(paths["proof"]),
            "proof_sha256": hashes["proof"],
            "audit_path": str(paths["audit"]),
            "audit_sha256": hashes["audit"],
            "lifecycle_path": str(paths["lifecycle"]),
            "lifecycle_sha256": hashes["lifecycle"],
            "independent_terminal_full_union_rescan": audit.get(
                "independent_terminal_full_union_rescan"
            ),
        },
        [],
    )


def seal(args: argparse.Namespace, producer_state: str) -> dict[str, Any]:
    if digest(args.job) != args.job_sha256:
        raise ValueError("job SHA-256 mismatch")
    job = load_gzip_json(args.job)
    tasks = job.get("tasks")
    if not isinstance(tasks, list) or len(tasks) != args.expected_tasks:
        raise ValueError("unexpected job task count")
    if [task.get("task_index") for task in tasks] != list(range(len(tasks))):
        raise ValueError("job task indices are not contiguous")

    rows: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    for index in range(args.expected_tasks):
        row, absent = committed_triplet(args.run_root, index, args.job_sha256)
        if row is None:
            missing.append({"task_index": index, "missing": absent})
        else:
            rows.append(row)

    complete = len(rows) == args.expected_tasks
    if not complete and producer_state == "exited":
        producer_state = "exited_with_incomplete_triplets"
    status_counts: dict[str, int] = {}
    domain_counts: dict[str, int] = {}
    for row in rows:
        status = str(row["status"])
        domain = str(row["domain"])
        status_counts[status] = status_counts.get(status, 0) + 1
        domain_counts[domain] = domain_counts.get(domain, 0) + 1

    return {
        "schema": "connectplay-domain-full-union-repair-final-manifest-v1",
        "recorded_utc": dt.datetime.now(dt.UTC).isoformat().replace(
            "+00:00", "Z"
        ),
        "status": "complete" if complete else "partial",
        "producer_state": producer_state,
        "job_path": str(args.job),
        "job_sha256": args.job_sha256,
        "run_root": str(args.run_root),
        "expected_tasks": args.expected_tasks,
        "committed_triplets": len(rows),
        "status_counts": status_counts,
        "domain_counts": domain_counts,
        "rows": rows,
        "missing": missing,
        "all_committed_triplets_verified": True,
        "boundary": (
            "A complete manifest closes this finite 785-type structural-library run. "
            "SAT is not LocalGame safety. UNSAT is monotonic-valid and remains subject "
            "to the source-library cold-audit bindings recorded by each case audit. "
            "A partial manifest makes no claim about missing tasks."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--expected-tasks", type=int, required=True)
    parser.add_argument("--wait-pid", type=int, required=True)
    parser.add_argument("--wait-start-ticks", type=int, required=True)
    parser.add_argument("--soft-deadline-utc", required=True)
    args = parser.parse_args()

    deadline = dt.datetime.fromisoformat(args.soft_deadline_utc.replace("Z", "+00:00"))
    producer_state = "exited"
    while process_matches(args.wait_pid, args.wait_start_ticks):
        remaining = deadline.timestamp() - time.time()
        if remaining <= 0:
            producer_state = "running_at_soft_deadline"
            break
        time.sleep(min(20.0, remaining))

    manifest = seal(args, producer_state)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "output_sha256": digest(args.output),
                "status": manifest["status"],
                "committed_triplets": manifest["committed_triplets"],
            },
            sort_keys=True,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
