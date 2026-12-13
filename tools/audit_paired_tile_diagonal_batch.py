"""Cold-audit a frozen m+n-even paired-tile batch and its source identities."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_tile_diagonal_coset import (
    audit_probe as independent_audit_probe,
)
from tools.audit_paired_tile_diagonal_coset import audit_skeleton, rebuild
from tools.probe_paired_tile_diagonal_coset import row_key, verify_probe
from tools.run_paired_tile_diagonal_case import verify_problem

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("diagonal batch path escaped its declared root")
    return path


def independent_result_view(problem, search):
    return {
        "schema": "connectplay-paired-tile-diagonal-probe-v1",
        "shape_class": problem["shape_class"],
        "source_lattice": problem["source_lattice"],
        "screen_row": problem["screen_row"],
        "verification": {"verified": True},
        "search": search,
    }


def verify_seed_source(problem):
    source = problem["seed_source"]
    if source is None:
        if problem["seed_cores"]:
            raise ValueError("unprobed diagonal problem contains seed cores")
        return None
    manifest_path = (ROOT / source["manifest"]).resolve(strict=True)
    if digest(manifest_path) != source["manifest_sha256"]:
        raise ValueError("diagonal seed probe manifest binding differs")
    manifest = json.loads(manifest_path.read_text())
    result_path = (ROOT / source["result"]).resolve(strict=True)
    result, result_sha = read_record(result_path, source["result_sha256"])
    key = row_key(problem["screen_row"])
    if (
        manifest.get("screen_sha256") != problem["screen_sha256"]
        or source["rank"] != problem["priority"]
        or source["shape_class"] != key[0]
        or source["source_lattice"] != list(key[1])
        or source["status"] != "unknown_template_time"
        or result["screen_row"] != problem["screen_row"]
        or result["search"]["status"] != source["status"]
        or result["search"]["cores"] != problem["seed_cores"]
        or len(problem["seed_cores"]) != source["cores"]
    ):
        raise ValueError("diagonal seed result binding differs")
    checked = verify_probe(problem["screen_row"], result["search"])
    status, _ = independent_audit_probe(result, problem["screen_row"])
    if checked != result["verification"] or status != source["status"]:
        raise ValueError("diagonal seed result replay differs")
    return result_sha


def audit_case(task):
    source_text, run_text, case, lifecycle = task
    source = Path(source_text)
    run = Path(run_text)
    name = case["name"]
    if (
        lifecycle.get("case") != name
        or lifecycle.get("exit_code") != 0
        or lifecycle.get("hard_timeout")
        or lifecycle.get("resource_stopped")
        or lifecycle.get("direct_child_reaped") is not True
    ):
        raise ValueError("diagonal child lifecycle is incomplete")
    problem, problem_file_sha = read_record(
        safe_child(source / "prepared", case["problem"]), case["file_sha256"]
    )
    verify_problem(problem)
    _, lines = rebuild(problem["screen_row"])
    audit_skeleton(problem["screen_row"], lines)
    prior_result_sha = verify_seed_source(problem)
    if (
        problem["pending_index"] != case["pending_index"]
        or problem["priority"] != case["priority"]
        or len(problem["seed_cores"]) != case["seed_cores"]
        or problem["run_budget"]["max_states"] != case["max_states"]
    ):
        raise ValueError("diagonal problem metadata differs")
    result_dir = safe_child(run, name)
    summary_path = result_dir / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("diagonal lifecycle does not bind its summary")
    summary = json.loads(summary_path.read_text())
    result, result_sha = read_record(
        result_dir / "result.json.gz", summary["result_sha256"]
    )
    verification, verification_sha = read_record(
        result_dir / "verification.json", summary["verification_sha256"]
    )
    search = result["search"]
    if (
        result.get("schema")
        != "connectplay-paired-tile-diagonal-cover-result-v1"
        or result.get("problem") != problem
        or result.get("problem_sha256") != case["problem_sha256"]
        or search.get("seed_cores") != len(problem["seed_cores"])
        or search.get("cores", [])[: search["seed_cores"]]
        != problem["seed_cores"]
        or summary["status"] != search["status"]
        or summary["result_sha256"] != result_sha
        or summary["verification_sha256"] != verification_sha
        or summary["independently_verified"] is not True
        or verification.get("result_sha256") != result_sha
        or verification.get("problem_sha256") != problem["problem_sha256"]
    ):
        raise ValueError("diagonal result, summary or seed binding differs")
    checked = verify_probe(problem["screen_row"], search)
    independent_status, independent_attack_states = independent_audit_probe(
        independent_result_view(problem, search), problem["screen_row"]
    )
    if (
        verification.get("schema")
        != "connectplay-paired-tile-diagonal-cover-verification-v1"
        or verification.get("verified") is not True
        or verification.get("status") != checked["status"]
        or verification.get("attack_states") != checked["attack_states"]
        or verification.get("defense_states") != checked["defense_states"]
        or independent_status != checked["status"]
        or independent_attack_states != checked["attack_states"]
    ):
        raise ValueError("diagonal persisted verification differs from cold replay")
    return {
        "name": name,
        "pending_index": case["pending_index"],
        "priority": case["priority"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "status": search["status"],
        "max_states": case["max_states"],
        "rounds": search["rounds"],
        "cores": len(search["cores"]),
        "seed_cores": search["seed_cores"],
        "local_states": search["local_states"],
        "problem_file_sha256": problem_file_sha,
        "prior_result_sha256": prior_result_sha,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "attack_states": checked["attack_states"],
        "defense_states": checked["defense_states"],
    }


def audit_prepared_sources(prepared):
    screen_path = (ROOT / prepared["screen"]).resolve(strict=True)
    screen, screen_sha = read_record(screen_path, prepared["screen_sha256"])
    audit_path = (ROOT / prepared["source_audit"]).resolve(strict=True)
    audit, audit_sha = read_record(
        audit_path, prepared["source_audit_sha256"]
    )
    if (
        screen.get("status_counts")
        != {"pair_skeleton_sat": 91, "pair_skeleton_unsat": 135}
        or audit.get("verified") is not True
        or audit.get("screen_sha256") != screen_sha
        or audit.get("probe_status_counts")
        != {"excluded_local_games": 12, "unknown_template_time": 1}
    ):
        raise ValueError("diagonal prepared source audit differs")
    rows = {row_key(row): row for row in screen["rows"]}
    observed_statuses = Counter()
    observed_keys = set()
    for source in prepared["probe_results"]:
        manifest_path = (ROOT / source["manifest"]).resolve(strict=True)
        if (
            digest(manifest_path) != source["manifest_sha256"]
            or prepared["probe_manifests"].get(source["manifest"])
            != source["manifest_sha256"]
        ):
            raise ValueError("diagonal prepared probe manifest differs")
        result_path = (ROOT / source["result"]).resolve(strict=True)
        result, result_sha = read_record(result_path, source["result_sha256"])
        key = row_key(result["screen_row"])
        if (
            key not in rows
            or key in observed_keys
            or result_sha != source["result_sha256"]
            or result["screen_row"] != rows[key]
            or result["rank"] != source["rank"]
            or result["search"]["status"] != source["status"]
            or len(result["search"]["cores"]) != source["cores"]
        ):
            raise ValueError("diagonal prepared probe result differs")
        status, _ = independent_audit_probe(result, rows[key])
        checked = verify_probe(rows[key], result["search"])
        if status != source["status"] or checked != result["verification"]:
            raise ValueError("diagonal prepared probe replay differs")
        observed_statuses[status] += 1
        observed_keys.add(key)
    if observed_statuses != {"excluded_local_games": 12, "unknown_template_time": 1}:
        raise ValueError("diagonal prepared probe totals differ")
    case_keys = {
        (row["shape_class"], tuple(row["source_lattice"]))
        for row in prepared["cases"]
    }
    excluded_keys = {
        (row["shape_class"], tuple(row["source_lattice"]))
        for row in prepared["probe_results"]
        if row["status"].startswith("excluded_")
    }
    sat_keys = {
        key for key, row in rows.items()
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    }
    if case_keys != sat_keys - excluded_keys or len(case_keys) != 79:
        raise ValueError("diagonal prepared pending scope differs")
    return screen_sha, audit_sha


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
        raise ValueError("frozen diagonal source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared = json.loads(prepared_path.read_text())
    cases = prepared.get("cases", [])
    if (
        prepared.get("schema")
        != "connectplay-paired-tile-diagonal-cover-manifest-v1"
        or prepared.get("cases_count") != 79
        or len(cases) != 79
    ):
        raise ValueError("diagonal prepared batch scope differs")
    source_screen_sha, source_audit_sha = audit_prepared_sources(prepared)
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    if (
        batch.get("schema")
        != "connectplay-paired-tile-diagonal-cover-batch-v1"
        or batch.get("workers") != 8
        or batch.get("seconds_per_case") != 120
        or batch.get("max_states") != 5_000_000
        or batch.get("all_exit_zero") is not True
        or batch.get("all_children_reaped") is not True
        or batch.get("no_hard_timeouts") is not True
        or batch.get("no_resource_stops") is not True
        or batch.get("source_unchanged") is not True
        or batch.get("source_manifest_sha256") != digest(source_manifest_path)
        or batch.get("prepared_manifest_sha256") != digest(prepared_path)
        or len(batch.get("results", [])) != 79
    ):
        raise ValueError("diagonal batch lifecycle differs")
    lifecycles = {row["case"]: row for row in batch["results"]}
    if set(lifecycles) != {row["name"] for row in cases}:
        raise ValueError("diagonal lifecycles do not cover the manifest")
    tasks = [
        (str(source), str(run), case, lifecycles[case["name"]])
        for case in cases
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_case, tasks, chunksize=1), 1):
            rows.append(row)
            if index % 20 == 0:
                print(json.dumps({"audited_cases": index}), flush=True)
    rows.sort(key=lambda row: row["pending_index"])
    statuses = Counter(row["status"] for row in rows)
    audit = {
        "schema": "connectplay-paired-tile-diagonal-cover-batch-audit-v1",
        "verified": True,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": digest(prepared_path),
        "batch_summary_sha256": digest(batch_path),
        "source_screen_sha256": source_screen_sha,
        "source_audit_sha256": source_audit_sha,
        "cases": len(rows),
        "status_counts": dict(sorted(statuses.items())),
        "attack_states": sum(row["attack_states"] for row in rows),
        "defense_states": sum(row["defense_states"] for row in rows),
        "rows": rows,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "Unknown remains inconclusive. Every exclusion or candidate is "
        "accepted only after independent geometry and certificate replay.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    audit_sha = write_record(args.output, audit)
    print(
        json.dumps(
            {
                "cases": len(rows),
                "status_counts": dict(statuses),
                "audit_sha256": audit_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
