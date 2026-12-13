"""Cold-audit all results and source bindings in a paired-tile retry batch."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.probe_paired_tile_defenses import verify_probe
from tools.run_paired_tile_case import verify_problem

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("paired retry path escaped its root")
    return path


def verify_seed_source(problem):
    source = problem["seed_source"]
    prior, prior_sha = read_record(
        ROOT / source["prior_result"], source["prior_result_sha256"]
    )
    if (
        prior.get("schema") != "connectplay-paired-tile-cover-result-v1"
        or prior["search"]["status"] != source["prior_status"]
        or len(prior["search"]["cores"]) != source["prior_cores"]
    ):
        raise ValueError("paired retry prior result binding differs")
    continuation = source.get("continuation")
    if continuation is None:
        expected_cores = prior["search"]["cores"]
        continuation_sha = None
    else:
        continued, continuation_sha = read_record(
            ROOT / continuation["path"], continuation["sha256"]
        )
        if (
            continued.get("schema") != "connectplay-paired-tile-cover-result-v1"
            or continued["search"]["status"] != continuation["status"]
            or len(continued["search"]["cores"]) != continuation["cores"]
            or continued["problem"]["seed_cores"] != prior["search"]["cores"]
        ):
            raise ValueError("paired retry continuation binding differs")
        expected_cores = continued["search"]["cores"]
    if problem["seed_cores"] != expected_cores:
        raise ValueError("paired retry omitted learned attack cores")
    return prior_sha, continuation_sha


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
        raise ValueError("paired retry child lifecycle is incomplete")
    problem, problem_file_sha = read_record(
        safe_child(source / "prepared", case["problem"]), case["file_sha256"]
    )
    verify_problem(problem)
    prior_sha, continuation_sha = verify_seed_source(problem)
    if (
        problem["retry"]["retry_index"] != case["retry_index"]
        or problem["retry"]["seconds"] != 120
        or problem["retry"]["max_states"] != case["max_states"]
        or len(problem["seed_cores"]) != case["seed_cores"]
        or prior_sha != case["prior_result_sha256"]
    ):
        raise ValueError("paired retry problem metadata differs")
    result_dir = safe_child(run, name)
    summary_path = result_dir / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("paired retry lifecycle does not bind its summary")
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
        raise ValueError("paired retry result or seed-prefix binding differs")
    checked = verify_probe(problem["screen_row"], search)
    if (
        verification.get("verified") is not True
        or verification.get("status") != checked["status"]
        or verification.get("attack_states") != checked["attack_states"]
        or verification.get("defense_states") != checked["defense_states"]
    ):
        raise ValueError("paired retry verification differs from cold replay")
    return {
        "name": name,
        "retry_index": case["retry_index"],
        "priority": case["priority"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "pair_axis": case["pair_axis"],
        "status": search["status"],
        "max_states": case["max_states"],
        "rounds": search["rounds"],
        "cores": len(search["cores"]),
        "seed_cores": search["seed_cores"],
        "local_states": search["local_states"],
        "problem_file_sha256": problem_file_sha,
        "prior_result_sha256": prior_sha,
        "continuation_result_sha256": continuation_sha,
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
    if any(
        digest(safe_child(source, relative)) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen paired retry source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared = json.loads(prepared_path.read_text())
    cases = prepared["cases"]
    if (
        prepared.get("schema")
        != "connectplay-paired-tile-cover-retry-manifest-v1"
        or prepared.get("cases_count") != 161
        or len(cases) != 161
    ):
        raise ValueError("paired retry prepared scope differs")
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    if (
        batch.get("schema") != "connectplay-paired-tile-cover-retry-batch-v1"
        or batch.get("workers") != 8
        or batch.get("seconds_per_case") != 120
        or batch.get("all_exit_zero") is not True
        or batch.get("all_children_reaped") is not True
        or batch.get("no_hard_timeouts") is not True
        or batch.get("source_unchanged") is not True
        or batch.get("budget_counts") != prepared["budget_counts"]
        or len(batch.get("results", [])) != 161
    ):
        raise ValueError("paired retry batch lifecycle differs")
    lifecycles = {row["case"]: row for row in batch["results"]}
    if set(lifecycles) != {row["name"] for row in cases}:
        raise ValueError("paired retry lifecycles do not cover the manifest")
    tasks = [
        (str(source), str(run), case, lifecycles[case["name"]]) for case in cases
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_case, tasks, chunksize=1), 1):
            rows.append(row)
            if index % 20 == 0:
                print(json.dumps({"audited_cases": index}), flush=True)
    rows.sort(key=lambda row: row["retry_index"])
    statuses = Counter(row["status"] for row in rows)
    audit = {
        "schema": "connectplay-paired-tile-cover-retry-audit-v1",
        "verified": True,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": digest(prepared_path),
        "batch_summary_sha256": digest(batch_path),
        "cases": len(rows),
        "status_counts": dict(sorted(statuses.items())),
        "attack_states": sum(row["attack_states"] for row in rows),
        "defense_states": sum(row["defense_states"] for row in rows),
        "rows": rows,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "Unknown remains inconclusive; every exclusion or candidate is "
        "accepted only after cold certificate and coverage replay.",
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
