"""Cold-audit a completed frozen paired-tile batch and every learned proof."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.probe_paired_tile_defenses import verify_probe
from tools.run_paired_tile_case import verify_problem


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("paired batch path escaped its declared root")
    return path


def audit_case(task):
    source_text, run_text, case, lifecycle = task
    source = Path(source_text)
    run = Path(run_text)
    name = case["name"]
    if (
        lifecycle.get("case") != name
        or lifecycle.get("exit_code") != 0
        or lifecycle.get("hard_timeout")
        or lifecycle.get("direct_child_reaped") is not True
    ):
        raise ValueError("paired child lifecycle is incomplete")
    problem, problem_file_sha = read_record(
        safe_child(source / "prepared", case["problem"]), case["file_sha256"]
    )
    verify_problem(problem)
    result_dir = safe_child(run, name)
    summary_path = result_dir / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("paired lifecycle does not bind its summary")
    summary = json.loads(summary_path.read_text())
    result, result_sha = read_record(
        result_dir / "result.json.gz", summary["result_sha256"]
    )
    verification, verification_sha = read_record(
        result_dir / "verification.json", summary["verification_sha256"]
    )
    search = result["search"]
    if (
        result.get("schema") != "connectplay-paired-tile-cover-result-v1"
        or result.get("problem") != problem
        or result.get("problem_sha256") != case["problem_sha256"]
        or search.get("seed_cores") != len(problem["seed_cores"])
        or search.get("cores", [])[: search["seed_cores"]] != problem["seed_cores"]
        or summary["status"] != search["status"]
        or summary["result_sha256"] != result_sha
        or summary["verification_sha256"] != verification_sha
        or summary["independently_verified"] is not True
        or verification.get("result_sha256") != result_sha
        or verification.get("problem_sha256") != problem["problem_sha256"]
    ):
        raise ValueError("paired result, summary or seed binding differs")
    checked = verify_probe(problem["screen_row"], search)
    if (
        verification.get("schema")
        != "connectplay-paired-tile-cover-verification-v1"
        or verification.get("verified") is not True
        or verification.get("status") != checked["status"]
        or verification.get("attack_states") != checked["attack_states"]
        or verification.get("defense_states") != checked["defense_states"]
    ):
        raise ValueError("paired persisted verification differs from cold replay")
    return {
        "name": name,
        "priority": case["priority"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "pair_axis": case["pair_axis"],
        "status": search["status"],
        "rounds": search["rounds"],
        "cores": len(search["cores"]),
        "seed_cores": search["seed_cores"],
        "local_states": search["local_states"],
        "problem_file_sha256": problem_file_sha,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "attack_states": checked["attack_states"],
        "defense_states": checked["defense_states"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("new output and one to sixteen audit workers required")
    source = args.source.resolve(strict=True)
    run = args.run.resolve(strict=True)
    source_manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    for relative, expected in source_manifest.items():
        if digest(safe_child(source, relative)) != expected:
            raise ValueError("frozen paired source differs during cold audit")
    prepared = json.loads((source / "prepared/manifest.json").read_text())
    cases = prepared["cases"]
    if (
        prepared.get("schema") != "connectplay-paired-tile-cover-manifest-v1"
        or prepared.get("cases_count") != 233
        or len(cases) != 233
    ):
        raise ValueError("paired prepared scope differs")
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    if (
        batch.get("schema") != "connectplay-paired-tile-cover-batch-v1"
        or batch.get("workers") != 8
        or batch.get("seconds_per_case") != 15
        or batch.get("all_exit_zero") is not True
        or batch.get("all_children_reaped") is not True
        or batch.get("no_hard_timeouts") is not True
        or batch.get("source_unchanged") is not True
        or len(batch.get("results", [])) != 233
    ):
        raise ValueError("paired batch lifecycle summary differs")
    lifecycles = {row["case"]: row for row in batch["results"]}
    if set(lifecycles) != {row["name"] for row in cases}:
        raise ValueError("paired batch lifecycles do not cover the manifest")
    tasks = [
        (str(source), str(run), case, lifecycles[case["name"]]) for case in cases
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_case, tasks, chunksize=1), 1):
            rows.append(row)
            if index % 25 == 0:
                print(json.dumps({"audited_cases": index}), flush=True)
    rows.sort(key=lambda row: row["priority"])
    statuses = Counter(row["status"] for row in rows)
    audit = {
        "schema": "connectplay-paired-tile-cover-batch-audit-v1",
        "verified": True,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": digest(source / "prepared/manifest.json"),
        "batch_summary_sha256": digest(batch_path),
        "cases": len(rows),
        "status_counts": dict(sorted(statuses.items())),
        "attack_states": sum(row["attack_states"] for row in rows),
        "defense_states": sum(row["defense_states"] for row in rows),
        "rows": rows,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "Unknown is inconclusive. Candidate is positive only because its "
        "local defense and all 96 rooted coverage obligations were cold-replayed.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    audit_sha = write_record(args.output, audit)
    print(
        json.dumps(
            {"cases": len(rows), "status_counts": dict(statuses),
             "audit_sha256": audit_sha}
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
