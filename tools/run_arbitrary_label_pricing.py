"""Eight finite native label-swap cases under the shared research guardian."""

import gzip
import hashlib
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic

from connectplay.swap_transport import (
    native_input,
    sha,
    source_identity,
    verify_proposal,
    verify_question,
)


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, row):
    with path.open("x") as stream:
        json.dump(row, stream, indent=2)
        stream.write("\n")


def main():
    root = Path.cwd().resolve()
    if not root.is_relative_to("/home/amax/xzq") or root != Path(__file__).resolve().parents[1]:
        raise ValueError("a frozen xzq work root is required")
    started = monotonic()
    manifest_path = root / "source-manifest.json"
    manifest_sha = file_sha(manifest_path)
    manifest = json.loads(manifest_path.read_bytes())

    def unchanged():
        if file_sha(manifest_path) != manifest_sha:
            raise ValueError("frozen manifest changed")
        for name, row in manifest["files"].items():
            if file_sha(root / name) != row["sha256"]:
                raise ValueError("frozen source/input changed: " + name)

    unchanged()
    matrix = json.loads((root / "matrix.json").read_bytes())
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != matrix["workers"] or not set(cpus) <= set(range(32, 40)):
        raise ValueError("four currently idle authorized CPUs are required")
    results_root = root / "results"
    results_root.mkdir()

    def read(ref):
        raw = (root / ref["path"]).read_bytes()
        if sha(raw) != ref["sha256"]:
            raise ValueError("frozen question/source byte identity changed")
        return raw

    sources = [
        source_identity(
            *(read(row[role]) for role in ("release", "pool", "verification")), row["expected"]
        )
        for row in matrix["sources"]
    ]
    bound = read(matrix["bound"])
    questions = {}
    for case in matrix["cases"]:
        question = json.loads(read(case["question"]))
        verify_question(question, bound, sources[case["source_index"]]["source_targets"])
        if question["threshold"] != case["threshold"]:
            raise ValueError("native target threshold differs from its exact source")
        questions[case["name"]] = question
    # Actual guarded runtime acceptance: score three complete permutations
    # with native and independent Python bbox/interval geometry.
    case = matrix["cases"][0]
    question = questions[case["name"]]
    p = list(range(24))
    p[0], p[23] = p[23], p[0]
    initial = native_input(
        24,
        question["source_targets"],
        question["lines"],
        [list(range(24)), list(reversed(range(24))), p],
    )
    control = subprocess.run(
        ["taskset", "-c", str(cpus[0]), str(root / "native"), "--score-batch"],
        input=initial,
        capture_output=True,
        timeout=10,
        check=True,
    )
    control_records = [json.loads(line) for line in control.stdout.splitlines()]
    if len(control_records) != 3:
        raise ValueError("runtime control lost a proposed mapping")
    for row in control_records:
        verify_proposal(question, row, sources[case["source_index"]])
    write(
        root / "runtime-acceptance.json",
        {
            "verified": True,
            "native_python_bbox_controls": 3,
            "complete_original_source_identities": len(sources),
            "complete_physical_questions": len(questions),
            "full_original_games_replayed_here": False,
            "source_manifest_sha256": manifest_sha,
        },
    )

    def worker(worker_number):
        records = []
        for case in matrix["cases"][worker_number :: matrix["workers"]]:
            before = monotonic()
            output = results_root / case["name"]
            output.mkdir()
            command = [
                "taskset",
                "-c",
                str(cpus[worker_number]),
                str(root / "native"),
                "--search",
                str(root / case["native_input"]["path"]),
                str(case["seconds"]),
                str(case["max_evaluations"]),
                str(case["random_seed"]),
                str(case["threshold"]),
            ]
            timed_out = False
            with (
                (output / "native.jsonl").open("x") as stdout,
                (output / "native.stderr").open("x") as stderr,
            ):
                process = subprocess.Popen(
                    command, stdout=stdout, stderr=stderr, stdin=subprocess.DEVNULL, cwd=root
                )
                try:
                    process.wait(timeout=matrix["max_process_seconds"])
                except subprocess.TimeoutExpired:
                    timed_out = True
                    process.kill()
                    process.wait()
            record = {
                "name": case["name"],
                "source_index": case["source_index"],
                "kind": case["kind"],
                "cpu": cpus[worker_number],
                "exit_code": process.returncode,
                "timed_out": timed_out,
                "wall_seconds": monotonic() - before,
                "status": "unknown_worker_failure",
                "no_threshold_is_not_an_exclusion": True,
            }
            if process.returncode == 0:
                proposals = [
                    json.loads(line) for line in (output / "native.jsonl").read_text().splitlines()
                ]
                if not proposals or proposals[-1]["event"] not in (
                    "threshold_proposal",
                    "budget_exhausted",
                ):
                    raise ValueError("native output has no complete bounded termination record")
                reports = [
                    verify_proposal(
                        questions[case["name"]], proposal, sources[case["source_index"]]
                    )
                    for proposal in proposals
                ]
                final = reports[-1]
                write(
                    output / "verification.json",
                    {
                        "verified": True,
                        "proposals": reports,
                        "native_log_sha256": file_sha(output / "native.jsonl"),
                        "question": case["question"],
                        "source_files": matrix["sources"][case["source_index"]],
                        "bound_file": matrix["bound"],
                        "native_sha256": file_sha(root / "native"),
                    },
                )
                write(
                    output / "transport-ability.json",
                    {
                        "schema": "connectplay-prior-proof-transport-ability-v1",
                        "size": 24,
                        "targets": final["targets"],
                        "permutation": final["permutation"],
                        "verification_kind": final["verification_kind"],
                        "source_verification": {
                            "path": str(output / "verification.json"),
                            "sha256": file_sha(output / "verification.json"),
                            "full_report": final,
                        },
                        "source_files": matrix["sources"][case["source_index"]],
                        "bound_file": matrix["bound"],
                        "question": case["question"],
                        "ordinary_same_label_checker_format": False,
                    },
                )
                record.update(
                    status="safe_transport_threshold_reached"
                    if final["threshold_reached"]
                    else "bounded_search_no_threshold",
                    final_score=proposals[-1]["score"],
                    initial_score=proposals[0]["score"],
                    raw=proposals[-1]["raw"],
                    threshold=case["threshold"],
                    evaluations=proposals[-1]["evaluations"],
                    native_seconds=proposals[-1]["seconds"],
                    independent_verified_proposals=len(reports),
                    maximum_raw_seen=max(proposal["raw"] for proposal in proposals),
                    verification_sha256=file_sha(output / "verification.json"),
                    ability_sha256=file_sha(output / "transport-ability.json"),
                )
            write(output / "lifecycle.json", record)
            print(json.dumps(record), flush=True)
            records.append(record)
        return records

    with ThreadPoolExecutor(max_workers=matrix["workers"]) as pool:
        records = [row for batch in pool.map(worker, range(matrix["workers"])) for row in batch]
    unchanged()
    write(
        results_root / "batch.json",
        {
            "results": records,
            "completed": len(records),
            "planned": len(matrix["cases"]),
            "seconds": monotonic() - started,
            "source_manifest_sha256": manifest_sha,
            "full_game_replayed_here": False,
        },
    )
    policies = {}
    for row in records:
        path = results_root / row["name"] / "verification.json"
        if not path.exists():
            continue
        for index, proposal in enumerate(json.loads(path.read_bytes())["proposals"]):
            key = tuple(proposal["targets"])
            policies.setdefault(key, {"targets": list(key), "sources": []})["sources"].append(
                {
                    "verification_path": str(path),
                    "verification_sha256": file_sha(path),
                    "proposal_index": index,
                    "source_index": row["source_index"],
                }
            )
    with (results_root / "verified-targets.json.gz").open("xb") as stream:
        stream.write(
            gzip.compress(
                (
                    json.dumps(
                        {
                            "size": 24,
                            "policies": list(policies.values()),
                            "all_sources_bind_original_complete_game_replays": True,
                            "ordinary_same_label_proofs_claimed": False,
                        }
                    )
                    + "\n"
                ).encode(),
                mtime=0,
            )
        )


if __name__ == "__main__":
    main()
