"""Run an exact rational pricing round with fresh initial and negative-proof replay."""

import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic

from connectplay.local_capacity import digest
from connectplay.rational_weighted_capacity import (
    rational_weighted_report as weighted_report,
)
from connectplay.rational_weighted_capacity import (
    verify_rational_weighted_problem as verify_weighted_problem,
)
from tools.prepare_anchored_coverage import read_bound, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binding", type=Path)
    parser.add_argument("--binding-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--controls-only", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    binding, binding_sha = read_bound(args.binding, args.binding_sha256)
    search_seconds = binding.get("search_seconds", 1200)
    if (type(search_seconds) is not int or not 1 <= search_seconds <= 1200
            or binding.get("verification_seconds", 600) != 600):
        raise ValueError("pricing requires a bounded search and the full600-second final replay")
    if not args.controls_only:
        guard, guard_sha = read_bound(root / "guard-config.json")
        if not any(job["identity"]["session"] == os.getsid(0) for job in guard["jobs"]):
            raise ValueError("weighted task is outside its registered guarded session")
    else:
        guard_sha = None
    matrix_path = Path(binding["files"]["matrix"]["path"])
    matrix, matrix_sha = read_bound(matrix_path, binding["files"]["matrix"]["sha256"])
    base = matrix_path.parent
    files = {key: read_bound(base / entry["path"], entry["sha256"])[0]
             for key, entry in matrix["files"].items()}
    questions = {}
    for row in matrix["cases"]:
        question, _ = read_bound(base / row["problem"]["path"], row["problem"]["sha256"])
        verify_weighted_problem(question)
        if (question["problem_sha256"] != row["problem_sha256"]
                or question["threshold"] != row["threshold"]
                or question["source"]["kind"] != row["kind"]
                or question["periodic_weights"]["scale"] != row["weight_scale"]
                or question["weight_source"]["source_record_json"]
                != (base / matrix["files"]["periodic_weights"]["path"]).read_bytes().decode("utf-8")
                or question["weight_source"]["source_file_sha256"]
                != matrix["files"]["periodic_weights"]["sha256"]
                or weighted_report(question, files[row["initial"]]["certificates"][0]["targets"])
                != row["initial_capacity"]
                or row["raw_capacity_minimum"] is not None):
            raise ValueError("weighted matrix changed objective source or actual initial ability")
        questions[row["name"]] = question
    started = monotonic()
    output = root / binding.get("output_directory", "rational-weighted-output")
    output.mkdir()
    write_record(output / "binding.json", {"binding_sha256": binding_sha,
        "matrix_sha256": matrix_sha, "guard_config_sha256": guard_sha,
        "session": os.getsid(0), "cpu_affinity": sorted(os.sched_getaffinity(0))})

    def run(name, command, timeout):
        with (output / (name + ".log")).open("x") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                    timeout=timeout, check=False)
        if result.returncode:
            raise RuntimeError(f"weighted {name} exited {result.returncode}")

    control_summaries = []
    for row in matrix["controls"]:
        name = "control-" + row["name"]
        command = [sys.executable, "-m", "tools.search_rational_weighted_capacity",
            str(base / row["problem"]["path"]), str(output / name), "--problem-file-sha256",
            row["problem"]["sha256"], "--initial",
            str(base / matrix["files"]["control_initial"]["path"]), "--native", str(args.native),
            "--seconds", "10", "--local-seconds", "3", "--max-states", str(row["max_states"]),
            "--verification-seconds", "30", "--process-timeout", "15", "--initial-phase"]
        run(name, command, 60)
        summary, summary_sha = read_bound(output / name / "summary.json")
        result, _ = read_bound(output / name / "result.json.gz", summary["result_sha256"])
        if (summary["status"] != row["expected_status"] or not summary["independently_verified"]
                or summary["local_calls"] < 1):
            raise ValueError("weighted native control has not independently passed")
        if result["weight_scale"] != row["expected_weight_scale"]:
            raise ValueError("rational control scale differs")
        if row["name"] == "positive" and (result["best_capacity"]["weighted_total"]
                != row["expected_weighted_total"]
                or result["best_capacity"]["total"] >= 4):
            raise ValueError("weighted positive control imposed an unwanted raw capacity floor")
        if (row["name"] == "negative" and result["weighted_capacity_upper_bound"]
                != row["expected_upper_bound"]):
            raise ValueError("weighted negative control did not independently prove its optimum")
        if row["name"] == "unresolved" and (not result["unresolved"]
                or result["weighted_capacity_upper_bound"] is not None or result["attack_pool"]):
            raise ValueError("an unproved native answer entered the weighted proof domain")
        control_summaries.append({"name": name, "sha256": summary_sha, "summary": summary})
    write_record(output / "controls.json", control_summaries)
    if args.controls_only:
        print(json.dumps(control_summaries), flush=True)
        return
    source_ref, replay_ref = binding["files"]["predecessor"], binding["files"]["predecessor_replay"]
    predecessor, _ = read_bound(Path(source_ref["path"]), source_ref["sha256"])
    old_replay, _ = read_bound(Path(replay_ref["path"]), replay_ref["sha256"])
    release = files["predecessor_release"]
    if (not old_replay["verified"] or old_replay["result_sha256"] != source_ref["sha256"]
            or release["source_result"]["sha256"] != source_ref["sha256"]
            or release["source_verification"]["sha256"] != replay_ref["sha256"]
            or digest(predecessor["best_certificate"]) != release["certificate_semantic_sha256"]
            or predecessor["status"] != "safe" or predecessor["problem"]["size"] != 24):
        raise ValueError("weighted source attacks lack a complete bound predecessor")
    verifier = {
        "connectplay-local-capacity-search-v1": "tools.verify_local_capacity",
        "connectplay-local-weighted-capacity-search-v1": "tools.verify_weighted_capacity",
        "connectplay-local-rational-weighted-capacity-search-v1":
            "tools.verify_rational_weighted_capacity",
    }.get(predecessor.get("schema"))
    if verifier is None:
        raise ValueError("unsupported source proof schema in a new weighted round")
    run("source-replay", [sys.executable, "-m", verifier, source_ref["path"],
        str(output / "source-replay.json"), "--result-sha256", source_ref["sha256"],
        "--problem-sha256", predecessor["problem_sha256"]], 300)
    replay, replay_sha = read_bound(output / "source-replay.json")
    if not replay["verified"] or replay["result_sha256"] != source_ref["sha256"]:
        raise ValueError("fresh complete predecessor replay differs")
    pool_sha = write_record(output / "replayed-attacks.json.gz", {"size": 24,
        "attack_pool": predecessor["attack_pool"], "source_result_sha256": source_ref["sha256"],
        "source_verification_sha256": replay_sha})
    write_record(output / "preparation.json", {"source_replay": replay,
        "source_replay_sha256": replay_sha, "attack_pool_sha256": pool_sha,
        "attack_witnesses": len(predecessor["attack_pool"]), "seconds": monotonic() - started})

    def case(row):
        name = row["name"]
        run(name, [sys.executable, "-m", "tools.search_rational_weighted_capacity",
            str(base / row["problem"]["path"]), str(output / name), "--problem-file-sha256",
            row["problem"]["sha256"], "--initial",
            str(base / matrix["files"][row["initial"]]["path"]), "--attack-source",
            str(output / "replayed-attacks.json.gz"), "--native", str(args.native),
            "--initial-phase", "--checkpoint-seconds", "30", "--skip-unresolved",
            "--seconds", str(search_seconds), "--verification-seconds", "600",
            "--local-seconds", "45",
            "--max-states", "5000000", "--max-rounds", "100000", "--minimize-states", "100000",
            "--process-timeout", "120"], search_seconds + 900)
        summary, summary_sha = read_bound(output / name / "summary.json")
        if (not summary["independently_verified"]
                or summary["problem_sha256"] != questions[name]["problem_sha256"]):
            raise ValueError("weighted case lacks its own complete independent final replay")
        return {"name": name, "sha256": summary_sha, "summary": summary}

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(case, row) for row in matrix["cases"]]
        summaries = [future.result() for future in futures]
    result = {"schema": "connectplay-rational-weighted-capacity-batch-v1", "successful": True,
              "binding_sha256": binding_sha, "results": summaries,
              "seconds": round(monotonic() - started, 3)}
    write_record(output / "complete.json", result)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
