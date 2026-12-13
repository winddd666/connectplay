"""Resume a frozen novel-triple screen with one fresh process per case."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
from collections import Counter, deque
from datetime import datetime
from pathlib import Path

from connectplay.immutable_records import read_record, write_record

LANES = 4
ADDRESS_LIMIT = 8 * 1024**3
MEMORY_FLOOR = 256 * 1024**3
DISK_FLOOR = 100 * 1024**3
CHILD_TIMEOUT = 1800


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp(text: str) -> float:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def free_bytes(path: Path) -> int:
    value = os.statvfs(path)
    return value.f_bavail * value.f_frsize


def expected_name(task: dict) -> str:
    return f"novel-{task['sequence']:03d}-triple-{task['case']['name']}"


def publish(source: Path, destination: Path, expected_sha: str | None = None) -> str:
    actual = digest(source)
    if expected_sha is not None and actual != expected_sha:
        raise ValueError(f"staged record SHA256 differs: {source}")
    if destination.exists():
        if not destination.is_file() or digest(destination) != actual:
            raise ValueError(f"published immutable record differs: {destination}")
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.link(source, destination)
    return actual


def validate_row(task: dict, row: dict, output: Path) -> None:
    case = task["case"]
    common = (
        row.get("name") == expected_name(task)
        and row.get("domain") == "triple"
        and row.get("parent_name") == case["name"]
        and row.get("shape_class") == case["shape_class"]
        and row.get("source_lattice") == case["source_lattice"]
        and row.get("parent_sequence") == case["parent_sequence"]
        and row.get("triple_subgroup") == case["triple_subgroup"]
        and row.get("triple_subgroup_mod3_kernel")
        == case["triple_subgroup_mod3_kernel"]
    )
    if not common or row.get("status") not in (
        "novel_sat",
        "novel_unsat",
        "novel_unknown",
    ):
        raise ValueError("published case row identity differs")
    if row["status"] == "novel_unknown":
        if row.get("mathematical_conclusion") is not False or "proof_file" in row:
            raise ValueError("UNKNOWN case row claims a proof")
        return
    if row.get("proof_file") != f"{expected_name(task)}.json.gz":
        raise ValueError("published successful case filename differs")
    proof = output / row["proof_file"]
    if (
        not proof.is_file()
        or digest(proof) != row.get("proof_file_sha256")
        or not isinstance(row.get("novel_clauses"), int)
    ):
        raise ValueError("published successful case proof differs")


def validate_staged_success(
    task: dict, row: dict, proof_output: Path
) -> Path:
    if (
        row.get("status") not in ("novel_sat", "novel_unsat")
        or row.get("proof_file") != f"{expected_name(task)}.json.gz"
    ):
        raise ValueError("staged successful case row differs")
    proof = proof_output / row["proof_file"]
    if not proof.is_file() or digest(proof) != row.get("proof_file_sha256"):
        raise ValueError("staged successful case proof differs")
    return proof


def unknown_row(task: dict, kind: str, exit_code: int | None) -> dict:
    case = task["case"]
    return {
        "name": expected_name(task),
        "domain": "triple",
        "parent_name": case["name"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "status": "novel_unknown",
        "failure_kind": kind,
        "exit_code": exit_code,
        "mathematical_conclusion": False,
        "parent_sequence": case["parent_sequence"],
        "triple_subgroup": case["triple_subgroup"],
        "triple_subgroup_mod3_kernel": case["triple_subgroup_mod3_kernel"],
    }


def terminate_group(process: subprocess.Popen) -> int:
    if process.poll() is not None:
        return process.returncode
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        return process.wait(timeout=0.5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        return process.wait(timeout=1)


def child_limits(cpu: int, address_limit: int):
    def apply() -> None:
        os.setpriority(os.PRIO_PROCESS, 0, 19)
        os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_AS, (address_limit, address_limit))

    return apply


def next_attempt(output: Path) -> tuple[int, Path]:
    attempts = output / "attempts"
    attempts.mkdir(parents=True, exist_ok=True)
    for number in range(1, 10000):
        path = attempts / f"attempt-{number:04d}"
        try:
            path.mkdir()
        except FileExistsError:
            continue
        return number, path
    raise RuntimeError("no unused attempt directory remains")


def run_self_test(output: Path) -> None:
    if output.exists():
        raise ValueError("self-test output must be new")
    output.mkdir(parents=True)
    cpus = sorted(os.sched_getaffinity(0))[:4]
    if not cpus:
        raise RuntimeError("self-test has no available CPU")
    controls = deque(
        [
            ("positive-a", "import sys; sys.exit(0)", 2.0),
            ("failure", "import sys; sys.exit(7)", 2.0),
            ("timeout", "import time; time.sleep(3)", 0.2),
            ("positive-b", "import sys; sys.exit(0)", 2.0),
            ("continued-positive", "import sys; sys.exit(0)", 2.0),
        ]
    )
    active: dict[int, dict] = {}
    rows = []
    while controls or active:
        used = {state["cpu"] for state in active.values()}
        for cpu in cpus:
            if not controls or cpu in used:
                continue
            name, code, timeout = controls.popleft()
            process = subprocess.Popen(
                [sys.executable, "-c", code],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                process_group=0,
                preexec_fn=child_limits(cpu, ADDRESS_LIMIT),
            )
            active[process.pid] = {
                "name": name,
                "cpu": cpu,
                "process": process,
                "started": time.monotonic(),
                "timeout": timeout,
            }
        for pid, state in list(active.items()):
            process = state["process"]
            code = process.poll()
            timed_out = False
            if code is None and time.monotonic() - state["started"] >= state["timeout"]:
                timed_out = True
                code = terminate_group(process)
            if code is not None:
                rows.append(
                    {
                        "name": state["name"],
                        "cpu": state["cpu"],
                        "exit_code": code,
                        "hard_timeout": timed_out,
                        "direct_child_reaped": process.poll() is not None,
                    }
                )
                del active[pid]
        time.sleep(0.02)
    by_name = {row["name"]: row for row in rows}
    passed = (
        len(cpus) <= 4
        and by_name["positive-a"]["exit_code"] == 0
        and by_name["failure"]["exit_code"] == 7
        and by_name["timeout"]["hard_timeout"] is True
        and by_name["positive-b"]["exit_code"] == 0
        and by_name["continued-positive"]["exit_code"] == 0
        and all(row["direct_child_reaped"] for row in rows)
    )
    record = {
        "schema": "connectplay-novel-triple-resume-self-test-v1",
        "passed": passed,
        "lanes_exercised": len(cpus),
        "cases": sorted(rows, key=lambda row: row["name"]),
        "claims": {
            "positive_control": True,
            "nonzero_exit_isolated": True,
            "hard_timeout_isolated": True,
            "continued_after_failures": True,
            "all_children_reaped": True,
        },
    }
    record_sha = write_record(output / "self-test.json", record)
    print(json.dumps({"passed": passed, "self_test_sha256": record_sha}), flush=True)
    if not passed:
        raise RuntimeError("resume-runner self-test failed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--lanes", type=int, default=LANES)
    parser.add_argument("--address-limit-bytes", type=int, default=ADDRESS_LIMIT)
    parser.add_argument("--child-timeout-seconds", type=int, default=CHILD_TIMEOUT)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        run_self_test(args.output.resolve())
        return 0
    if args.job is None:
        parser.error("--job is required outside self-test mode")
    if (
        args.lanes != LANES
        or args.address_limit_bytes != ADDRESS_LIMIT
        or args.child_timeout_seconds != CHILD_TIMEOUT
        or len(os.sched_getaffinity(0)) != LANES
    ):
        parser.error("four lanes, four affinity CPUs, 8 GiB, and 1800 s are frozen")

    job_path = args.job.resolve(strict=True)
    job, job_sha = read_record(job_path)
    if (
        job.get("schema") != "connectplay-novel-triple-remote-job-v2"
        or job.get("lanes") != LANES
        or job.get("address_limit_bytes_per_child") != ADDRESS_LIMIT
        or job.get("child_timeout_seconds") != CHILD_TIMEOUT
        or job.get("memory_floor_bytes") != MEMORY_FLOOR
        or job.get("disk_floor_bytes") != DISK_FLOOR
        or job.get("remaining_triple_cases") != len(job.get("tasks", []))
        or len(job["tasks"]) != 136
    ):
        raise ValueError("resumable frozen novel-triple job identity differs")
    soft_stop = timestamp(job["authorized_stop_utc"])
    hard_deadline = timestamp(job["authorized_deadline_utc"])
    if time.time() >= soft_stop or soft_stop >= hard_deadline:
        raise ValueError("authorized computation window has closed")

    output = args.output.resolve()
    if output.exists() and any(output.iterdir()) and not (output / "job-binding.json").is_file():
        raise ValueError("existing output has no resumable job binding")
    output.mkdir(parents=True, exist_ok=True)
    binding_path = output / "job-binding.json"
    binding = {
        "schema": "connectplay-novel-triple-resume-binding-v1",
        "job_file_sha256": job_sha,
        "expected_cases": len(job["tasks"]),
    }
    if binding_path.exists():
        existing, _ = read_record(binding_path)
        if existing != binding:
            raise ValueError("resumable output job binding differs")
    else:
        write_record(binding_path, binding)
    (output / "case-records").mkdir(exist_ok=True)

    completed: dict[str, dict] = {}
    for task in job["tasks"]:
        name = expected_name(task)
        row_path = output / "case-records" / f"{name}.json"
        if row_path.exists():
            row, _ = read_record(row_path)
            validate_row(task, row, output)
            completed[name] = row
    if (output / "manifest.json").exists():
        manifest, manifest_sha = read_record(output / "manifest.json")
        if (
            manifest.get("schema") != "connectplay-novel-triple-remote-batch-v2"
            or manifest.get("job_file_sha256") != job_sha
            or manifest.get("completed_cases") != len(job["tasks"])
            or len(completed) != len(job["tasks"])
        ):
            raise ValueError("completed resumable manifest differs")
        print(json.dumps({"already_complete": True, "manifest_sha256": manifest_sha}), flush=True)
        return 0

    attempt_number, attempt = next_attempt(output)
    (attempt / "work").mkdir()

    pending = deque(
        (index, task)
        for index, task in enumerate(job["tasks"])
        if expected_name(task) not in completed
    )
    cpus = sorted(os.sched_getaffinity(0))
    worker = job_path.parent / "tools/run_novel_triple_case_v2.py"
    environment = dict(os.environ)
    environment.update(
        {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "PYTHONPATH": os.pathsep.join(
                [
                    str(job_path.parent / "src"),
                    str(job_path.parent),
                    str(job_path.parent / "vendor"),
                ]
            ),
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
        }
    )
    signals_received: list[str] = []
    stop_reason: str | None = None

    def on_signal(signum, _frame) -> None:
        nonlocal stop_reason
        signals_received.append(signal.Signals(signum).name)
        if stop_reason is None:
            stop_reason = "signal"

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, on_signal)

    def resources_ok() -> bool:
        return available_memory() >= MEMORY_FLOOR and free_bytes(output) >= DISK_FLOOR

    active: dict[int, dict] = {}
    lifecycles = []
    while pending or active:
        now = time.time()
        if stop_reason is None and now >= soft_stop:
            stop_reason = "soft_stop"
        if stop_reason is None and not resources_ok():
            stop_reason = "resource_floor"
        if stop_reason is not None:
            for state in active.values():
                terminate_group(state["process"])
            break

        used = {state["cpu"] for state in active.values()}
        for cpu in cpus:
            if len(active) >= LANES or not pending or cpu in used:
                continue
            index, task = pending.popleft()
            name = expected_name(task)
            work = attempt / "work" / name
            work.mkdir()
            proof_output = work / "proof"
            row_output = work / "row.json"
            stdout_path = work / "stdout"
            stderr_path = work / "stderr"
            command = [
                sys.executable,
                str(worker),
                "--job",
                str(job_path),
                "--job-sha256",
                job_sha,
                "--task-index",
                str(index),
                "--output",
                str(proof_output),
                "--row-output",
                str(row_output),
                "--expected-cpu",
                str(cpu),
                "--address-limit-bytes",
                str(ADDRESS_LIMIT),
            ]
            stdout = stdout_path.open("x")
            stderr = stderr_path.open("x")
            try:
                process = subprocess.Popen(
                    command,
                    cwd=job_path.parent,
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=stdout,
                    stderr=stderr,
                    process_group=0,
                    preexec_fn=child_limits(cpu, ADDRESS_LIMIT),
                )
            finally:
                stdout.close()
                stderr.close()
            active[process.pid] = {
                "index": index,
                "task": task,
                "name": name,
                "cpu": cpu,
                "process": process,
                "started": time.monotonic(),
                "work": work,
                "proof_output": proof_output,
                "row_output": row_output,
            }

        for pid, state in list(active.items()):
            process = state["process"]
            code = process.poll()
            hard_timeout = False
            if code is None and time.monotonic() - state["started"] >= CHILD_TIMEOUT:
                hard_timeout = True
                code = terminate_group(process)
            if code is None:
                continue
            kind = None
            row = None
            if code == 0:
                try:
                    row, row_sha = read_record(state["row_output"])
                    staged_proof = validate_staged_success(
                        state["task"], row, state["proof_output"]
                    )
                    publish(staged_proof, output / row["proof_file"], row["proof_file_sha256"])
                    validate_row(state["task"], row, output)
                    publish(
                        state["row_output"],
                        output / "case-records" / f"{state['name']}.json",
                        row_sha,
                    )
                except BaseException as error:
                    kind = f"invalid_success:{type(error).__name__}:{error}"
            else:
                kind = "hard_timeout" if hard_timeout else f"child_exit_{code}"
            if kind is not None:
                row = unknown_row(state["task"], kind, code)
                staged_unknown = state["work"] / "unknown.json"
                row_sha = write_record(staged_unknown, row)
                publish(
                    staged_unknown,
                    output / "case-records" / f"{state['name']}.json",
                    row_sha,
                )
            validate_row(state["task"], row, output)
            completed[state["name"]] = row
            lifecycle = {
                "name": state["name"],
                "task_index": state["index"],
                "cpu": state["cpu"],
                "pid": pid,
                "exit_code": code,
                "hard_timeout": hard_timeout,
                "result_status": row["status"],
                "failure_kind": row.get("failure_kind"),
                "direct_child_reaped": process.poll() is not None,
                "seconds": round(time.monotonic() - state["started"], 3),
            }
            write_record(state["work"] / "lifecycle.json", lifecycle)
            lifecycles.append(lifecycle)
            print(json.dumps(lifecycle), flush=True)
            del active[pid]
        time.sleep(0.05)

    attempt_summary = {
        "schema": "connectplay-novel-triple-resume-attempt-v1",
        "attempt": attempt_number,
        "job_file_sha256": job_sha,
        "started_with_completed_cases": len(completed) - len(lifecycles),
        "cases_run": len(lifecycles),
        "completed_records_after_attempt": len(completed),
        "pending_after_attempt": len(job["tasks"]) - len(completed),
        "stop_reason": stop_reason,
        "signals_received": signals_received,
        "lifecycles": sorted(lifecycles, key=lambda row: row["name"]),
        "all_started_children_reaped": all(
            row["direct_child_reaped"] for row in lifecycles
        ) and all(state["process"].poll() is not None for state in active.values()),
    }
    attempt_sha = write_record(attempt / "attempt-summary.json", attempt_summary)
    if stop_reason is not None:
        print(
            json.dumps(
                {
                    "complete": False,
                    "stop_reason": stop_reason,
                    "attempt_summary_sha256": attempt_sha,
                }
            ),
            flush=True,
        )
        return 1

    rows = []
    for task in job["tasks"]:
        row, _ = read_record(
            output / "case-records" / f"{expected_name(task)}.json"
        )
        validate_row(task, row, output)
        rows.append(row)
    status_counts = dict(sorted(Counter(row["status"] for row in rows).items()))
    manifest = {
        "schema": "connectplay-novel-triple-remote-batch-v2",
        "job_file": job_path.name,
        "job_file_sha256": job_sha,
        "expected_cases": len(job["tasks"]),
        "completed_cases": len(rows),
        "status_counts": status_counts,
        "novel_clauses": sum(row.get("novel_clauses", 0) for row in rows),
        "case_record_directory": "case-records",
        "cases": sorted(rows, key=lambda row: row["name"]),
        "unknown_semantics": "UNKNOWN has no mathematical conclusion and is retained.",
        "resumability": "Published case records are immutable and skipped after identity checks.",
        "runner_sha256": digest(Path(__file__)),
        "worker_sha256": digest(worker),
    }
    staged_manifest = attempt / "manifest.json"
    manifest_sha = write_record(staged_manifest, manifest)
    publish(staged_manifest, output / "manifest.json", manifest_sha)
    print(
        json.dumps(
            {
                "complete": True,
                "status_counts": status_counts,
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
