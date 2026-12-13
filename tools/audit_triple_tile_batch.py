"""Cold-audit a frozen 430-case triple-tile batch and source identities."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.wide_residual import FORMAT as WIDE_FORMAT
from tools.audit_triple_tile_screen import audit_probe, audit_skeleton, rebuild
from tools.probe_triple_tile_defenses import row_key, verify_probe
from tools.run_triple_tile_case import RUN_BUDGET, value_digest

REFERENCE_NATIVE_SHA256 = (
    "e1890faf0b88d2ba9f25dea567a81122b8c1b145ce8b2bc81b35c550083fe6a4"
)
WIDE_SOURCE_SHA256 = (
    "d4ccf2d2a69a3773f36f6c677876a52f0f11a9b723d2f1d1a04393ff0eccd3b8"
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("triple batch path escaped its declared root")
    return path


def independent_view(problem, search):
    return {
        "schema": "connectplay-triple-tile-defense-probe-v1",
        "shape_class": problem["shape_class"],
        "source_lattice": problem["source_lattice"],
        "triple_subgroup_mod3_kernel": problem[
            "triple_subgroup_mod3_kernel"
        ],
        "screen_row": problem["screen_row"],
        "verification": {"verified": True},
        "search": search,
    }


def audit_problem(source, problem):
    if (
        problem.get("schema") != "connectplay-triple-tile-cover-problem-v1"
        or problem.get("problem_sha256")
        != value_digest(
            {key: value for key, value in problem.items() if key != "problem_sha256"}
        )
        or problem.get("run_budget") != RUN_BUDGET
        or problem.get("native_format") != WIDE_FORMAT
    ):
        raise ValueError("triple problem identity differs")
    if any(
        digest(safe_child(source, relative)) != expected
        for relative, expected in problem["required_tool_sha256"].items()
    ):
        raise ValueError("triple problem tool binding differs")
    _, lines = rebuild(problem["screen_row"])
    audit_skeleton(problem["screen_row"], lines)
    if (
        len(lines) != 144
        or problem["raw_rooted_line_orbits"] != 144
        or problem["unique_line_classes"] != len(set(lines))
        or problem["target_variables"]
        != len({item for line in lines for item in line})
        or problem["screen_row"]["skeleton"]["status"] != "pair_skeleton_sat"
    ):
        raise ValueError("triple problem independent geometry differs")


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
        raise ValueError("triple child lifecycle is incomplete")
    problem, problem_file_sha = read_record(
        safe_child(source / "prepared", case["problem"]), case["file_sha256"]
    )
    audit_problem(source, problem)
    if (
        problem["pending_index"] != case["pending_index"]
        or problem["rank"] != case["rank"]
        or problem["problem_sha256"] != case["problem_sha256"]
        or problem["screen_sha256"]
        != json.loads((source / "prepared/manifest.json").read_text())["screen_sha256"]
    ):
        raise ValueError("triple problem metadata differs")
    result_dir = safe_child(run, name)
    summary_path = result_dir / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("triple lifecycle does not bind its summary")
    summary = json.loads(summary_path.read_text())
    result, result_sha = read_record(
        result_dir / "result.json.gz", summary["result_sha256"]
    )
    verification, verification_sha = read_record(
        result_dir / "verification.json", summary["verification_sha256"]
    )
    configuration = json.loads((result_dir / "configuration.json").read_text())
    search = result["search"]
    if (
        result.get("schema") != "connectplay-triple-tile-cover-result-v1"
        or result.get("problem") != problem
        or result.get("problem_sha256") != case["problem_sha256"]
        or summary["status"] != search["status"]
        or summary["result_sha256"] != result_sha
        or summary["verification_sha256"] != verification_sha
        or summary["independently_verified"] is not True
        or verification.get("result_sha256") != result_sha
        or verification.get("problem_sha256") != problem["problem_sha256"]
        or configuration.get("problem_file_sha256") != problem_file_sha
        or configuration.get("problem_sha256") != problem["problem_sha256"]
        or configuration.get("native_sha256") != problem["native_sha256"]
        or configuration.get("native_format") != WIDE_FORMAT
        or configuration.get("required_tool_sha256")
        != problem["required_tool_sha256"]
    ):
        raise ValueError("triple result, summary or configuration binding differs")
    checked = verify_probe(problem["screen_row"], search)
    status, attack_states, defense_states = audit_probe(
        independent_view(problem, search), problem["screen_row"]
    )
    if (
        checked != result.get("producer_verification")
        or verification.get("schema")
        != "connectplay-triple-tile-cover-verification-v1"
        or verification.get("verified") is not True
        or verification.get("status") != checked["status"]
        or verification.get("attack_states") != checked["attack_states"]
        or verification.get("defense_states") != checked["defense_states"]
        or status != checked["status"]
        or attack_states != checked["attack_states"]
        or defense_states != checked["defense_states"]
    ):
        raise ValueError("triple persisted verification differs from cold replay")
    return {
        "name": name,
        "pending_index": case["pending_index"],
        "rank": case["rank"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "triple_subgroup_mod3_kernel": case[
            "triple_subgroup_mod3_kernel"
        ],
        "status": search["status"],
        "rounds": search["rounds"],
        "cores": len(search["cores"]),
        "local_states": search["local_states"],
        "problem_file_sha256": problem_file_sha,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "attack_states": attack_states,
        "defense_states": defense_states,
    }


def audit_prepared_sources(source, prepared):
    screen_path = safe_child(source, prepared["screen"])
    screen, screen_sha = read_record(screen_path, prepared["screen_sha256"])
    source_audit_path = safe_child(source, prepared["source_audit"])
    source_audit, source_audit_sha = read_record(
        source_audit_path, prepared["source_audit_sha256"]
    )
    native_path = safe_child(source, "native/wide-residual-control")
    native_audit_path = safe_child(source, prepared["native_audit"])
    native_audit, native_audit_sha = read_record(
        native_audit_path, prepared["native_audit_sha256"]
    )
    native_audit_hashes = {
        row["sha256"] for row in native_audit.get("source_hashes", [])
    }
    if (
        screen.get("status_counts")
        != {"pair_skeleton_sat": 470, "pair_skeleton_unsat": 434}
        or source_audit.get("verified") is not True
        or source_audit.get("screen_sha256") != screen_sha
        or source_audit.get("probe_ranks") != list(range(1, 41))
        or digest(native_path) != prepared["native_sha256"]
        or prepared["native_format"] != WIDE_FORMAT
        or native_audit.get("failures") != 0
        or native_audit.get("errors") != 0
        or native_audit.get("core_files_unchanged") is not True
        or prepared["native_sha256"] not in native_audit_hashes
        or WIDE_SOURCE_SHA256 not in native_audit_hashes
        or prepared.get("prior_probe_native_sha256")
        != [REFERENCE_NATIVE_SHA256]
    ):
        raise ValueError("triple prepared source evidence differs")
    rows = {row_key(row): row for row in screen["rows"]}
    ranks = set()
    statuses = Counter()
    attack_states = 0
    wide_certificates = 0
    for item in prepared["prior_probe_results"]:
        manifest_path = safe_child(source, item["manifest"])
        if (
            digest(manifest_path) != item["manifest_sha256"]
            or prepared["prior_probe_manifests"].get(item["manifest"])
            != item["manifest_sha256"]
        ):
            raise ValueError("triple prior manifest binding differs")
        manifest = json.loads(manifest_path.read_text())
        result_path = safe_child(source, item["result"])
        result, result_sha = read_record(result_path, item["result_sha256"])
        key = row_key(result["screen_row"])
        if (
            result_sha != item["result_sha256"]
            or key not in rows
            or result["screen_row"] != rows[key]
            or result["rank"] != item["rank"]
            or result["rank"] in ranks
            or result["search"]["status"] != item["status"]
            or manifest.get("screen_sha256") != screen_sha
            or manifest.get("native_sha256")
            not in prepared["prior_probe_native_sha256"]
        ):
            raise ValueError("triple prior result binding differs")
        status, states, defense_states = audit_probe(result, rows[key])
        checked = verify_probe(rows[key], result["search"])
        if (
            status != item["status"]
            or checked != result["verification"]
            or states != checked["attack_states"]
            or defense_states != checked["defense_states"]
        ):
            raise ValueError("triple prior result replay differs")
        for core in result["search"]["cores"]:
            if core["attack"].get("format") != WIDE_FORMAT:
                raise ValueError("prior 36-cell attack is not a wide certificate")
            wide_certificates += 1
        ranks.add(item["rank"])
        statuses[status] += 1
        attack_states += states
    if (
        ranks != set(range(1, 41))
        or dict(sorted(statuses.items())) != prepared["prior_probe_status_counts"]
        or wide_certificates < 1
        or attack_states < 1
    ):
        raise ValueError("triple prior source scope or wide replay differs")
    ranking_keys = {
        (
            row["shape_class"],
            tuple(row["source_lattice"]),
            tuple(row["triple_subgroup_mod3_kernel"]),
        )
        for row in screen["ranking"][40:]
    }
    case_keys = {
        (
            row["shape_class"],
            tuple(row["source_lattice"]),
            tuple(row["triple_subgroup_mod3_kernel"]),
        )
        for row in prepared["cases"]
    }
    if ranking_keys != case_keys or len(case_keys) != 430:
        raise ValueError("triple prepared pending scope differs")
    return {
        "screen_sha256": screen_sha,
        "source_audit_sha256": source_audit_sha,
        "native_audit_sha256": native_audit_sha,
        "prior_attack_states": attack_states,
        "prior_wide_certificates": wide_certificates,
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
        raise ValueError("frozen triple source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared = json.loads(prepared_path.read_text())
    cases = prepared.get("cases", [])
    if (
        prepared.get("schema") != "connectplay-triple-tile-cover-manifest-v1"
        or prepared.get("cases_count") != 430
        or len(cases) != 430
    ):
        raise ValueError("triple prepared batch scope differs")
    source_evidence = audit_prepared_sources(source, prepared)
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    if (
        batch.get("schema") != "connectplay-triple-tile-cover-batch-v1"
        or batch.get("workers") != 8
        or batch.get("seconds_per_case") != 15
        or batch.get("max_states") != 5_000_000
        or batch.get("minimize_states") != 100_000
        or batch.get("completed_cases") != 430
        or batch.get("all_exit_zero") is not True
        or batch.get("all_children_reaped") is not True
        or batch.get("no_hard_timeouts") is not True
        or batch.get("no_resource_stops") is not True
        or batch.get("source_unchanged") is not True
        or batch.get("source_manifest_sha256") != digest(source_manifest_path)
        or batch.get("prepared_manifest_sha256") != digest(prepared_path)
        or batch.get("native_sha256") != prepared["native_sha256"]
        or len(batch.get("results", [])) != 430
    ):
        raise ValueError("triple batch lifecycle differs")
    lifecycles = {row["case"]: row for row in batch["results"]}
    if set(lifecycles) != {row["name"] for row in cases}:
        raise ValueError("triple lifecycles do not cover the manifest")
    tasks = [
        (str(source), str(run), case, lifecycles[case["name"]])
        for case in cases
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_case, tasks, chunksize=1), 1):
            rows.append(row)
            if index % 40 == 0:
                print(json.dumps({"audited_cases": index}), flush=True)
    rows.sort(key=lambda row: row["rank"])
    statuses = Counter(row["status"] for row in rows)
    audit = {
        "schema": "connectplay-triple-tile-cover-batch-audit-v1",
        "verified": True,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": digest(prepared_path),
        "batch_summary_sha256": digest(batch_path),
        **source_evidence,
        "cases": len(rows),
        "ranks": [row["rank"] for row in rows],
        "status_counts": dict(sorted(statuses.items())),
        "attack_states": sum(row["attack_states"] for row in rows),
        "defense_states": sum(row["defense_states"] for row in rows),
        "rows": rows,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "Unknown remains inconclusive; exclusions and candidates "
        "require cold certificate replay.",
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
