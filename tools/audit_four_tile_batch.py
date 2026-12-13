"""Cold-audit a frozen 887-case four-tile batch and all source bindings."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_four_tile_probes import audit_probe_result
from tools.audit_four_tile_screen import audit_skeleton, rebuild
from tools.run_four_tile_case import EVIDENCE_SHA256, RUN_BUDGET, value_digest
from tools.verify_four_tile_case import audit_search

WIDE_SOURCE_SHA256 = (
    "d4ccf2d2a69a3773f36f6c677876a52f0f11a9b723d2f1d1a04393ff0eccd3b8"
)
RESERVED_CPUS = {0, 1, 4, 5}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("four-tile batch path escaped its declared root")
    return path


def audit_problem(source, problem):
    if (
        problem.get("schema") != "connectplay-four-tile-cover-problem-v1"
        or problem.get("problem_sha256")
        != value_digest(
            {key: value for key, value in problem.items() if key != "problem_sha256"}
        )
        or problem.get("run_budget") != RUN_BUDGET
        or problem.get("evidence_sha256") != EVIDENCE_SHA256
        or problem.get("native_format")
        != "residual-hypergraph-potential64-v1"
    ):
        raise ValueError("four-tile batch problem identity differs")
    if any(
        digest(safe_child(source, relative)) != expected
        for relative, expected in problem["required_tool_sha256"].items()
    ):
        raise ValueError("four-tile batch problem tool binding differs")
    _, lines = rebuild(problem["screen_row"])
    audit_skeleton(problem["screen_row"], lines)
    if (
        len(lines) != 192
        or problem["raw_rooted_line_orbits"] != 192
        or problem["unique_line_classes"] != len(set(lines))
        or problem["target_variables"]
        != len({item for line in lines for item in line})
        or problem["screen_row"]["skeleton"]["status"] != "pair_skeleton_sat"
        or problem["four_tile_cells"] != problem["screen_row"]["four_tile_cells"]
        or problem["four_tile_lattice"]
        != problem["screen_row"]["four_tile_lattice"]
    ):
        raise ValueError("four-tile batch problem independent geometry differs")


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
        or lifecycle.get("signal_stopped")
        or lifecycle.get("supervisor_stopped")
        or lifecycle.get("direct_child_reaped") is not True
    ):
        raise ValueError("four-tile child lifecycle is incomplete")
    problem, problem_file_sha = read_record(
        safe_child(source / "prepared", case["problem"]), case["file_sha256"]
    )
    audit_problem(source, problem)
    if (
        problem["pending_index"] != case["pending_index"]
        or problem["rank"] != case["rank"]
        or problem["problem_sha256"] != case["problem_sha256"]
    ):
        raise ValueError("four-tile batch problem metadata differs")
    result_dir = safe_child(run, name)
    summary_path = result_dir / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("four-tile lifecycle does not bind its summary")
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
        result.get("schema") != "connectplay-four-tile-cover-result-v1"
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
        or configuration.get("evidence_sha256") != EVIDENCE_SHA256
        or configuration.get("required_tool_sha256")
        != problem["required_tool_sha256"]
    ):
        raise ValueError("four-tile result, summary or configuration binding differs")
    checked = audit_search(problem, search)
    if (
        checked != result.get("producer_verification")
        or verification.get("schema")
        != "connectplay-four-tile-cover-verification-v1"
        or verification.get("verified") is not True
        or verification.get("status") != checked["status"]
        or verification.get("attack_states") != checked["attack_states"]
        or verification.get("defense_states") != checked["defense_states"]
    ):
        raise ValueError("four-tile persisted verification differs from cold replay")
    return {
        "name": name,
        "pending_index": case["pending_index"],
        "rank": case["rank"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "abstract_index_four_hnf": case["abstract_index_four_hnf"],
        "status": search["status"],
        "rounds": search["rounds"],
        "cores": len(search["cores"]),
        "local_states": search["local_states"],
        "problem_file_sha256": problem_file_sha,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "attack_states": checked["attack_states"],
        "defense_states": checked["defense_states"],
    }


def audit_prepared_sources(source, prepared):
    paths = {
        "screen": prepared["screen"],
        "screen_audit": prepared["screen_audit"],
        "top12_manifest": prepared["top12_manifest"],
        "top12_audit": prepared["top12_audit"],
        "portable_native_audit": prepared["portable_native_audit"],
    }
    loaded = {
        name: read_record(safe_child(source, path), EVIDENCE_SHA256[name])[0]
        for name, path in paths.items()
    }
    native_hashes = {
        row.get("sha256")
        for row in loaded["portable_native_audit"].get("source_hashes", [])
    }
    if (
        loaded["screen"].get("schema")
        != "connectplay-four-tile-defense-screen-v1"
        or loaded["screen"].get("status_counts")
        != {"pair_skeleton_sat": 899, "pair_skeleton_unsat": 683}
        or len(loaded["screen"].get("ranking", [])) != 899
        or loaded["screen_audit"].get("schema")
        != "connectplay-four-tile-defense-audit-v1"
        or loaded["screen_audit"].get("verified") is not True
        or loaded["screen_audit"].get("failures") != 0
        or loaded["screen_audit"].get("errors") != 0
        or loaded["screen_audit"].get("core_files_unchanged") is not True
        or loaded["screen_audit"].get("screen_sha256")
        != EVIDENCE_SHA256["screen"]
        or loaded["top12_manifest"].get("schema")
        != "connectplay-four-tile-defense-probe-manifest-v1"
        or loaded["top12_manifest"].get("screen_sha256")
        != EVIDENCE_SHA256["screen"]
        or loaded["top12_manifest"].get("native_sha256")
        != prepared.get("native_sha256")
        or loaded["top12_manifest"].get("status_counts")
        != {"excluded_local_games": 8, "unknown_template_time": 4}
        or len(loaded["top12_manifest"].get("cases", [])) != 12
        or loaded["top12_audit"].get("schema")
        != "connectplay-four-tile-defense-probe-audit-v1"
        or loaded["top12_audit"].get("verified") is not True
        or loaded["top12_audit"].get("failures") != 0
        or loaded["top12_audit"].get("errors") != 0
        or loaded["top12_audit"].get("core_files_unchanged") is not True
        or loaded["top12_audit"].get("status_counts")
        != {"excluded_local_games": 8, "unknown_template_time": 4}
        or loaded["top12_audit"].get("screen_sha256")
        != EVIDENCE_SHA256["screen"]
        or loaded["top12_audit"].get("screen_audit_sha256")
        != EVIDENCE_SHA256["screen_audit"]
        or loaded["top12_audit"].get("probe_manifest_sha256")
        != EVIDENCE_SHA256["top12_manifest"]
        or loaded["top12_audit"].get("native_sha256")
        != prepared.get("native_sha256")
        or loaded["top12_audit"].get("native_audit_sha256")
        != EVIDENCE_SHA256["portable_native_audit"]
        or loaded["portable_native_audit"].get("schema")
        != "connectplay-wide-residual-amax77-portable-audit-v1"
        or loaded["portable_native_audit"].get("verified") is not True
        or loaded["portable_native_audit"].get("failures") != 0
        or loaded["portable_native_audit"].get("errors") != 0
        or loaded["portable_native_audit"].get("core_files_unchanged") is not True
        or loaded["portable_native_audit"].get("protocol")
        != "residual-hypergraph-potential64-v1"
        or prepared.get("native_sha256") not in native_hashes
        or WIDE_SOURCE_SHA256 not in native_hashes
        or prepared.get("evidence_sha256") != EVIDENCE_SHA256
    ):
        raise ValueError("four-tile prepared evidence semantics differ")
    screen = loaded["screen"]
    rows = {
        (
            row["shape_class"],
            tuple(row["source_lattice"]),
            tuple(row["abstract_index_four_hnf"]),
        ): row
        for row in screen["rows"]
    }
    statuses = Counter()
    attack_states = 0
    for rank, (ranked, manifest_row, source_row) in enumerate(
        zip(
            screen["ranking"][:12],
            loaded["top12_manifest"]["cases"],
            prepared["prior_probe_results"],
            strict=True,
        ),
        1,
    ):
        result_path = safe_child(source, source_row["result"])
        result, result_sha = read_record(result_path, source_row["result_sha256"])
        key = (
            result["shape_class"],
            tuple(result["source_lattice"]),
            tuple(result["abstract_index_four_hnf"]),
        )
        ranked_key = (
            ranked["shape_class"],
            tuple(ranked["source_lattice"]),
            tuple(ranked["abstract_index_four_hnf"]),
        )
        checked = audit_probe_result(result, rows[key])
        if (
            key != ranked_key
            or result_sha != source_row["result_sha256"]
            or source_row["rank"] != rank
            or result["rank"] != source_row["rank"]
            or checked["status"] != source_row["status"]
            or checked["cores"] != source_row["cores"]
            or manifest_row["rank"] != rank
            or manifest_row["result_sha256"] != result_sha
            or manifest_row["status"] != checked["status"]
            or manifest_row["cores"] != checked["cores"]
        ):
            raise ValueError("four-tile prepared top12 result differs")
        statuses[checked["status"]] += 1
        attack_states += checked["attack_states"]
    if (
        [row["rank"] for row in prepared["prior_probe_results"]]
        != list(range(1, 13))
        or dict(sorted(statuses.items())) != prepared["prior_probe_status_counts"]
        or [row["rank"] for row in prepared["cases"]] != list(range(13, 900))
    ):
        raise ValueError("four-tile prepared rank partition differs")
    return {
        "prior_probe_status_counts": dict(sorted(statuses.items())),
        "prior_probe_attack_states": attack_states,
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
        raise ValueError("frozen four-tile source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared = json.loads(prepared_path.read_text())
    cases = prepared.get("cases", [])
    if (
        prepared.get("schema") != "connectplay-four-tile-cover-manifest-v1"
        or prepared.get("cases_count") != 887
        or len(cases) != 887
        or prepared.get("evidence_sha256") != EVIDENCE_SHA256
    ):
        raise ValueError("four-tile prepared batch scope differs")
    source_evidence = audit_prepared_sources(source, prepared)
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lane_cpus = batch.get("lane_cpus", [])
    lane_busy = batch.get("lane_cpu_busy_fraction", {})
    if (
        batch.get("schema") != "connectplay-four-tile-cover-batch-v1"
        or batch.get("workers") != 8
        or batch.get("seconds_per_case") != 15
        or batch.get("max_states") != 5_000_000
        or batch.get("minimize_states") != 100_000
        or batch.get("completed_cases") != 887
        or batch.get("all_exit_zero") is not True
        or batch.get("all_children_reaped") is not True
        or batch.get("no_hard_timeouts") is not True
        or batch.get("no_resource_stops") is not True
        or batch.get("no_signal_stops") is not True
        or batch.get("no_supervisor_stops") is not True
        or batch.get("received_signals") != []
        or batch.get("reserved_cpus") != sorted(RESERVED_CPUS)
        or len(lane_cpus) != 8
        or len(set(lane_cpus)) != 8
        or any(cpu in RESERVED_CPUS for cpu in lane_cpus)
        or set(lane_busy) != {str(cpu) for cpu in lane_cpus}
        or any(not 0 <= value <= 0.2 for value in lane_busy.values())
        or batch.get("source_unchanged") is not True
        or batch.get("source_manifest_sha256") != digest(source_manifest_path)
        or batch.get("prepared_manifest_sha256") != digest(prepared_path)
        or batch.get("evidence_sha256") != EVIDENCE_SHA256
        or batch.get("native_sha256") != prepared["native_sha256"]
        or digest(safe_child(source, "native/wide-residual-static"))
        != prepared["native_sha256"]
        or len(batch.get("results", [])) != 887
    ):
        raise ValueError("four-tile batch lifecycle differs")
    lifecycles = {row["case"]: row for row in batch["results"]}
    if set(lifecycles) != {row["name"] for row in cases}:
        raise ValueError("four-tile lifecycles do not cover the manifest")
    if {row.get("cpu") for row in lifecycles.values()} != set(lane_cpus):
        raise ValueError("four-tile lifecycles differ from idle CPU lanes")
    tasks = [
        (str(source), str(run), case, lifecycles[case["name"]])
        for case in cases
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_case, tasks, chunksize=1), 1):
            rows.append(row)
            if index % 50 == 0:
                print(json.dumps({"audited_cases": index}), flush=True)
    rows.sort(key=lambda row: row["rank"])
    statuses = Counter(row["status"] for row in rows)
    audit = {
        "schema": "connectplay-four-tile-cover-batch-audit-v1",
        "verified": True,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": digest(prepared_path),
        "batch_summary_sha256": digest(batch_path),
        "evidence_sha256": EVIDENCE_SHA256,
        **source_evidence,
        "cases": len(rows),
        "ranks": [row["rank"] for row in rows],
        "status_counts": dict(sorted(statuses.items())),
        "attack_states": sum(row["attack_states"] for row in rows),
        "defense_states": sum(row["defense_states"] for row in rows),
        "rows": rows,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "Unknown remains inconclusive; exclusions and candidates "
        "require independent certificate replay.",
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
