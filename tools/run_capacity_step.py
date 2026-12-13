"""Raise one physical capacity threshold using a fully bound checked predecessor."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic

from connectplay.local_capacity import capacity_report, digest, make_capacity_problem
from tools.prepare_anchored_coverage import read_bound, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binding", type=Path)
    parser.add_argument("--binding-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    args = parser.parse_args()
    root = Path.cwd()
    guard, guard_sha = read_bound(root / "guard-config.json")
    if not any(job["identity"]["session"] == os.getsid(0) for job in guard["jobs"]):
        raise ValueError("capacity step is outside its registered research session")
    binding, binding_sha = read_bound(args.binding, args.binding_sha256)
    inputs = {key: read_bound(Path(entry["path"]), entry["sha256"])[0]
              for key, entry in binding["files"].items()}
    predecessor, policy = inputs["predecessor"], inputs["initial"]
    prior_replay, problem = inputs["predecessor_replay"], inputs["problem"]
    if (predecessor["status"] != "safe" or not prior_replay["verified"]
            or prior_replay["result_sha256"] != binding["files"]["predecessor"]["sha256"]
            or prior_replay["problem_sha256"] != predecessor["problem_sha256"]
            or policy["certificates"] != [predecessor["best_certificate"]]
            or policy["size"] != predecessor["problem"]["size"]
            or digest(policy["certificates"][0]) != binding["initial_certificate_sha256"]):
        raise ValueError("capacity predecessor, actual policy and complete replay differ")
    old = predecessor["problem"]
    if (problem != make_capacity_problem(old["cells"], old["k"], binding["threshold"],
                                         source=old["source"])
            or capacity_report(problem, policy["certificates"][0]["targets"])["total"]
            != binding["initial_capacity"]
            or binding["threshold"] != binding["initial_capacity"] + 1):
        raise ValueError("capacity step changed its physical geometry or predecessor threshold")
    started = monotonic()
    write_record(root / "pipeline-binding.json", {
        "binding_sha256": binding_sha, "guard_config_sha256": guard_sha,
        "problem_sha256": problem["problem_sha256"], "pid": os.getpid(),
        "session": os.getsid(0), "cpu_affinity": sorted(os.sched_getaffinity(0))})

    def run(name, command, timeout):
        with (root / (name + ".log")).open("x") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                    timeout=timeout, check=False)
        if result.returncode:
            raise RuntimeError(f"capacity {name} exited {result.returncode}")

    controls = binding["files"]["controls_matrix"]
    run("controls", [sys.executable, "-m", "tools.run_local_capacity_batch", controls["path"],
        str(root / "controls"), "--matrix-sha256", controls["sha256"], "--native",
        str(args.native), "--controls-only"], 120)
    run("source-replay", [sys.executable, "-m", "tools.verify_local_capacity",
        binding["files"]["predecessor"]["path"], str(root / "source-verification.json"),
        "--result-sha256", binding["files"]["predecessor"]["sha256"],
        "--problem-sha256", predecessor["problem_sha256"]], 300)
    replay, replay_sha = read_bound(root / "source-verification.json")
    if not replay["verified"] or replay["result_sha256"] != (
            binding["files"]["predecessor"]["sha256"]):
        raise ValueError("fresh source replay differs")
    pool_sha = write_record(root / "replayed-attacks.json.gz", {
        "size": old["size"], "attack_pool": predecessor["attack_pool"],
        "source_result_sha256": binding["files"]["predecessor"]["sha256"],
        "source_verification_sha256": replay_sha})
    write_record(root / "preparation.json", {
        "problem_sha256": problem["problem_sha256"], "source_replay": replay,
        "source_replay_sha256": replay_sha, "attack_pool_sha256": pool_sha,
        "attack_witnesses": len(predecessor["attack_pool"]),
        "initial_capacity": binding["initial_capacity"], "threshold": binding["threshold"],
        "seconds": round(monotonic() - started, 3)})
    run("search", [sys.executable, "-m", "tools.search_local_capacity",
        binding["files"]["problem"]["path"], str(root / "result"), "--problem-file-sha256",
        binding["files"]["problem"]["sha256"], "--initial", binding["files"]["initial"]["path"],
        "--attack-source", str(root / "replayed-attacks.json.gz"), "--native", str(args.native),
        "--initial-phase", "--checkpoint-seconds", "30", "--skip-unresolved", "--seconds",
        "1200", "--verification-seconds", "600", "--local-seconds", "45", "--max-states",
        "5000000", "--max-rounds", "100000", "--minimize-states", "100000",
        "--process-timeout", "120"], 1900)
    summary, summary_sha = read_bound(root / "result/summary.json")
    if not summary["independently_verified"] or summary["problem_sha256"] != (
            problem["problem_sha256"]):
        raise ValueError("capacity step does not have its own complete final replay")
    report = {"schema": "connectplay-capacity-step-pipeline-v1", "successful": True,
              "binding_sha256": binding_sha, "problem_sha256": problem["problem_sha256"],
              "summary_sha256": summary_sha, "summary": summary,
              "seconds": round(monotonic() - started, 3)}
    write_record(root / "pipeline-exit.json", report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
