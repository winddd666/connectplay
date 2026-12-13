"""Guarded independent replay and portable export of all completed strengthening safes."""

import gzip
import hashlib
import json
import multiprocessing
import os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from connectplay.target_export import audit_scope, maximal_targets
from connectplay.target_strengthening import physical_signature, read_json, verify_answer

MATRIX = None
OUTPUT = None


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, row):
    with Path(path).open("x") as stream:
        json.dump(row, stream, indent=2)
        stream.write("\n")


def initializer(matrix_path, output, cpu_queue):
    global MATRIX, OUTPUT
    os.sched_setaffinity(0, {cpu_queue.get()})
    MATRIX = read_json(matrix_path)
    OUTPUT = Path(output)


def checked_answer(entry, matrix, *, controls=False):
    started = monotonic()
    path = Path(entry["path"])
    if digest(path) != entry["sha256"]:
        raise ValueError("safe answer changed after the frozen snapshot")
    answer = read_json(path)
    seed = next(row for row in matrix["seeds"] if row["double_gap_index"] == entry["seed"])
    candidate = next(row for row in seed["candidates"] if row["id"] == entry["candidate_id"])
    if (answer["seed"] != entry["seed"] or answer["matrix_sha256"] != entry["matrix_sha256"]
            or answer["status"] != "safe"):
        raise ValueError("safe answer source identity changed")
    verify_answer(matrix, seed, candidate, answer)
    physical = physical_signature(matrix, seed, answer["certificate"]["targets"])
    if physical != answer["physical_coverage"]:
        raise ValueError("fresh complete physical signature differs from the answer")
    negative_controls = []
    if controls:
        for name, bad in (("candidate_identity", {**answer, "candidate_id": "tampered"}),
                          ("physical_signature", {**answer, "physical_coverage": []})):
            try:
                verify_answer(matrix, seed, candidate, bad)
            except ValueError:
                negative_controls.append(name)
            else:
                raise ValueError("a deliberately tampered export control was accepted")
    if digest(path) != entry["sha256"]:
        raise ValueError("safe answer changed during independent replay")
    return {**entry, "verified": True, "status": "independently_replayed_safe",
            "targets": answer["certificate"]["targets"],
            "checked_states": answer["certificate"]["checked_states"],
            "physical_coverage": physical,
            "eligible_modifications": answer["eligible_modifications"],
            "fixed_gap_targets": seed["fixed_gap_targets"],
            "normalized_added_targets": sorted(set(candidate["requested"]) - set(seed["targets"])),
            "normalized_removed_targets": sorted(
                set(seed["targets"]) - set(candidate["requested"])),
            "negative_controls_rejected": negative_controls,
            "seconds": monotonic() - started, "pid": os.getpid(),
            "cpu_affinity": sorted(os.sched_getaffinity(0))}


def replay_worker(entry):
    try:
        row = checked_answer(entry, MATRIX)
    except Exception as error:
        row = {**entry, "verified": False, "status": "replay_failed",
               "error_type": type(error).__name__, "error": str(error),
               "mathematical_exclusion": False}
    path = OUTPUT / "replays" / f"{entry['candidate_id']}.json"
    write_new(path, row)
    return {"candidate_id": entry["candidate_id"], "verified": row["verified"],
            "path": str(path), "sha256": digest(path)}


def freeze_completed_source(root, source, matrix, matrix_sha, source_sha):
    if digest(source / "source.tar.gz") != source_sha:
        raise ValueError("strengthening source archive changed")
    manifest = read_json(source / "source-manifest.json")
    for name, entry in manifest["files"].items():
        if digest(source / name) != entry["sha256"]:
            raise ValueError(f"strengthening source input changed: {name}")
    summary = read_json(source / "results/summary.json")
    exit_record = read_json(source / "exit.json")
    if (not exit_record["successful"] or exit_record["remaining_members"]
            or summary["matrix_sha256"] != matrix_sha):
        raise ValueError("source batch has not completed successfully with this matrix")
    if summary["sources"]["matrix"] != matrix_sha:
        raise ValueError("source summary matrix provenance changed")
    for name, expected in summary["sources"].items():
        if name in ("matrix", "binary"):
            continue
        if digest(source / name) != expected:
            raise ValueError("runtime source differs from the final result provenance")
    (root / "original-lifecycle").mkdir()
    for name in ("exit.json", "guard-config.json", "guard-events.jsonl", "preflight.json",
                 "launch-config.json", "results/launch.json", "results/summary.json"):
        path = root / "original-lifecycle" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write((source / name).read_bytes())
    summaries, answers = [], []
    for seed in matrix["seeds"]:
        number = seed["double_gap_index"]
        directory = source / "results" / f"seed-{number:03d}"
        current = read_json(directory / "summary.json")
        if current != next(row for row in summary["results"] if row["seed"] == number):
            raise ValueError("per-seed summary differs from the final batch summary")
        summaries.append(current)
        finished = {}
        with (directory / "events.jsonl").open() as stream:
            for line in stream:
                event = json.loads(line)
                if event["event"] == "candidate_finished":
                    if event["candidate_id"] in finished:
                        raise ValueError("duplicate candidate completion events")
                    finished[event["candidate_id"]] = event
        actual_paths = set((directory / "answers").glob("*.json.gz"))
        expected_paths = set()
        for candidate_id, status in current["candidate_statuses"].items():
            if status == "ineligible_by_attack_rule":
                if candidate_id in finished:
                    raise ValueError("ineligible candidate also has a finished answer")
                continue
            path = directory / "answers" / f"{candidate_id}.json.gz"
            expected_paths.add(path)
            sha = digest(path)
            event = finished[candidate_id]
            if event["status"] != status or event["sha256"] != sha:
                raise ValueError("answer differs from its completed event or summary")
            answers.append({"seed": number, "candidate_id": candidate_id, "status": status,
                            "path": str(path), "bytes": path.stat().st_size,
                            "sha256": sha, "matrix_sha256": matrix_sha})
        if actual_paths != expected_paths or set(finished) != {
                row["candidate_id"] for row in answers if row["seed"] == number}:
            raise ValueError("source answer directory differs from its final scope")
    audit = audit_scope(matrix, summaries)
    write_new(root / "scope-audit.json", audit)
    snapshot = {"schema": "connectplay-target-export-inputs-v1", "source_root": str(source),
                "source_archive_sha256": source_sha, "source_matrix_sha256": matrix_sha,
                "source_manifest_sha256": digest(source / "source-manifest.json"),
                "final_summary_sha256": digest(source / "results/summary.json"),
                "original_exit": exit_record, "answers": answers,
                "counts": dict(Counter(row["status"] for row in answers)),
                "utc": datetime.now(UTC).isoformat()}
    write_new(root / "answer-snapshot.json", snapshot)
    return snapshot, audit


def write_pool(path, policies, records, selected, snapshot_sha):
    metadata = {"schema": "connectplay-local-defense-pool-v1", "size": 24,
                "answer_snapshot_sha256": snapshot_sha,
                "policy_indices_in_full_library": selected,
                "sources": records,
                "policy_sources": [policies[i]["source_indices"] for i in selected]}
    # Stream complete proofs one at a time; do not hold the entire expanded DAG library in RAM.
    with path.open("xb") as raw, gzip.GzipFile(
            fileobj=raw, mode="wb", mtime=0, compresslevel=6) as stream:
        prefix = json.dumps(metadata, separators=(",", ":"))[:-1] + ',"certificates":['
        stream.write(prefix.encode())
        for ordinal, index in enumerate(selected):
            source = records[policies[index]["representative_source"]]
            if digest(source["path"]) != source["sha256"]:
                raise ValueError("a verified source changed before library serialization")
            cert = read_json(source["path"])["certificate"]
            if sorted(set(cert["targets"])) != policies[index]["target_identity"]:
                raise ValueError("representative target identity changed")
            if ordinal:
                stream.write(b",")
            stream.write(json.dumps(cert, separators=(",", ":")).encode())
        stream.write(b"]}\n")


def main():
    started = monotonic()
    root = Path.cwd().resolve()
    config = read_json(root / "export-plan.json")
    if str(root) != config["root"] or not root.is_relative_to("/home/amax/xzq"):
        raise ValueError("export must run in its own xzq directory")
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "":
        raise ValueError("target export is CPU-only")
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) > 4 or not set(cpus).issubset(range(32, 40)):
        raise ValueError("export CPU allocation is outside the authorized pool")
    for name, entry in read_json(root / "source-manifest.json")["files"].items():
        if digest(root / name) != entry["sha256"]:
            raise ValueError("frozen export source changed")
    matrix_path = root / "inputs/matrix.json"
    if digest(matrix_path) != config["matrix_sha256"]:
        raise ValueError("frozen strengthening matrix changed")
    matrix = read_json(matrix_path)
    (root / "replays").mkdir()

    def event(name, **fields):
        with (root / "export-events.jsonl").open("a") as stream:
            stream.write(json.dumps({"event": name, "utc": datetime.now(UTC).isoformat(),
                                     "seconds": monotonic() - started, **fields}) + "\n")

    event("export_started", pid=os.getpid(), cpus=cpus)
    snapshot, audit = freeze_completed_source(
        root, Path(config["source_root"]), matrix, config["matrix_sha256"],
        config["source_archive_sha256"])
    safe = sorted((row for row in snapshot["answers"] if row["status"] == "safe"),
                  key=lambda row: (row["bytes"], row["candidate_id"]))
    if not safe:
        raise ValueError("the frozen snapshot has no safe proof to export")
    event("snapshot_frozen", answers=len(snapshot["answers"]), safe=len(safe))
    os.sched_setaffinity(0, {cpus[0]})
    control = checked_answer(safe[0], matrix, controls=True)
    control_path = root / "replays" / f"{safe[0]['candidate_id']}.json"
    write_new(control_path, control)
    write_new(root / "acceptance.json", {"verified": True,
              "positive_candidate": safe[0]["candidate_id"], "positive_source": safe[0],
              "negative_controls_rejected": control["negative_controls_rejected"],
              "replay_report_sha256": digest(control_path)})
    os.sched_setaffinity(0, set(cpus))
    event("controls_passed", candidate_id=safe[0]["candidate_id"])
    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    for cpu in cpus:
        queue.put(cpu)
    failures = []
    with ProcessPoolExecutor(max_workers=len(cpus), mp_context=context,
                             initializer=initializer,
                             initargs=(str(matrix_path), str(root), queue)) as pool:
        pending = [pool.submit(replay_worker, entry) for entry in safe[1:]]
        for future in as_completed(pending):
            row = future.result()
            event("safe_replay_finished", **row)
            if not row["verified"]:
                failures.append(row)
    if failures:
        write_new(root / "export-failures.json", {"failed": failures, "complete": False})
        raise ValueError("not all selected safe proofs passed independent replay")
    records = [read_json(root / "replays" / f"{entry['candidate_id']}.json")
               for entry in sorted(safe, key=lambda row: (row["seed"], row["candidate_id"]))]
    identities, policies = {}, []
    for source_index, row in enumerate(records):
        key = tuple(sorted(set(row["targets"])))
        if key not in identities:
            identities[key] = len(policies)
            policies.append({"target_identity": list(key), "source_indices": [],
                             "representative_source": source_index})
        policy = policies[identities[key]]
        policy["source_indices"].append(source_index)
        current = policy["representative_source"]
        if (row["bytes"], source_index) < (records[current]["bytes"], current):
            policy["representative_source"] = source_index
    kept, witnesses = maximal_targets([row["target_identity"] for row in policies])
    write_new(root / "policy-index.json", {"policies": policies, "sources": records,
              "retained_policy_indices": kept, "dominance_witnesses": witnesses,
              "pruning_uses_source_geometry_scores": False})
    event("all_safe_proofs_verified", safe=len(records), unique=len(policies), maximal=len(kept))
    snapshot_sha = digest(root / "answer-snapshot.json")
    full_path = root / "defense-pool-full.json.gz"
    maximal_path = root / "defense-pool-maximal.json.gz"
    write_pool(full_path, policies, records, list(range(len(policies))), snapshot_sha)
    write_pool(maximal_path, policies, records, kept, snapshot_sha)
    examples = []
    for seed_number in (37, 486, 488, 518, 520, 118):
        candidates = [row for row in records if row["seed"] == seed_number and
                      (seed_number == 118 or any(p["gained_from_seed"] and not p["lost_from_seed"]
                                                for p in row["physical_coverage"]))]
        if not candidates:
            raise ValueError("a declared strengthening example did not survive independent replay")
        best = min(candidates, key=lambda row: (
            -max(p["covered"] for p in row["physical_coverage"]), row["candidate_id"]))
        examples.append(best)
    write_new(root / "strengthening-examples.json", {"examples": examples,
              "source_geometries_are_examples_only": True})
    result = {"verified": True, "safe_sources": len(records), "unique_policies": len(policies),
              "maximal_policies": len(kept), "all_safe_sources_replayed": True,
              "scope_audit": audit, "seconds": monotonic() - started,
              "libraries": {p.name: {"sha256": digest(p), "bytes": p.stat().st_size}
                            for p in (full_path, maximal_path)}, "optimality_claim": False}
    write_new(root / "export-result.json", result)
    event("export_completed", **{k: result[k] for k in (
        "safe_sources", "unique_policies", "maximal_policies", "seconds")})
    files = {str(p.relative_to(root)): {"sha256": digest(p), "bytes": p.stat().st_size}
             for p in sorted(root.rglob("*")) if p.is_file()
             and not set(p.relative_to(root).parts) & {"cache", "tmp", "cuda-cache", "torch-cache",
                                                      "triton-cache", "__pycache__"}}
    write_new(root / "artifact-manifest.json", {"files": files,
              "live_supervisor_logs_need_post_exit_snapshot": True})
    print(json.dumps({k: result[k] for k in (
        "verified", "safe_sources", "unique_policies", "maximal_policies", "seconds")}), flush=True)


if __name__ == "__main__":
    main()
