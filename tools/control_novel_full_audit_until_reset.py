"""Roll the amax77 novel full audit hourly through the authorized reset boundary."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import shutil
import signal
import socket
import subprocess
import time
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

AMAX_ROOT = Path("/home/amax/xzq")
BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
PROOF_MANIFEST_SHA256 = "66637e5b7eca5af0ad8c10aa03cba5556aaeee420b1408c89a260d8ab6b625ec"
ROLLING_AUDITOR_SHA256 = "ed09a6056a7491f88a8bb80c3f625e8a9ba0567a1ebddbe52e77f62723fa1594"
AUTHORIZED_CPUS = (39, 42, 43, 44, 45, 59, 60, 63)
SMT_SIBLINGS = {cpu: cpu - 32 for cpu in AUTHORIZED_CPUS}
ADDRESS_LIMIT = 8 * 1024**3
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3
FINAL_HARD_DEADLINE = datetime(2026, 9, 6, 22, 8, tzinfo=UTC).timestamp()
WINDOWS = (
    ("0100", "2026-09-06T16:59:00Z", "2026-09-06T17:00:00Z"),
    ("0200", "2026-09-06T17:59:00Z", "2026-09-06T18:00:00Z"),
    ("0300", "2026-09-06T18:59:00Z", "2026-09-06T19:00:00Z"),
    ("0400", "2026-09-06T19:59:00Z", "2026-09-06T20:00:00Z"),
    ("0500", "2026-09-06T20:59:00Z", "2026-09-06T21:00:00Z"),
    ("0600", "2026-09-06T21:59:00Z", "2026-09-06T22:00:00Z"),
    ("0608", "2026-09-06T22:07:00Z", "2026-09-06T22:08:00Z"),
)


def timestamp(text: str) -> float:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json_x(path: Path, value: dict) -> str:
    raw = (json.dumps(value, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return hashlib.sha256(raw).hexdigest()


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def free_bytes(path: Path) -> int:
    value = os.statvfs(path)
    return value.f_bavail * value.f_frsize


def start_ticks(pid: int) -> int:
    text = (Path("/proc") / str(pid) / "stat").read_text()
    return int(text[text.rfind(")") + 2 :].split()[19])


def argv(pid: int) -> list[str]:
    return [
        part.decode()
        for part in (Path("/proc") / str(pid) / "cmdline").read_bytes().split(b"\0")
        if part
    ]


def cpu_counters() -> dict[int, tuple[int, int]]:
    result = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:]))
            result[int(fields[0][3:])] = (sum(values[:8]), values[3] + values[4])
    return result


def select_idle_cpus():
    before = cpu_counters()
    time.sleep(2)
    after = cpu_counters()
    counters = {
        cpu: 1
        - (after[cpu][1] - before[cpu][1])
        / max(1, after[cpu][0] - before[cpu][0])
        for cpu in set(AUTHORIZED_CPUS) | set(SMT_SIBLINGS.values())
    }
    selected = [
        cpu
        for cpu in AUTHORIZED_CPUS
        if counters[cpu] <= 0.20 and counters[SMT_SIBLINGS[cpu]] <= 0.20
    ]
    return (
        selected,
        {str(cpu): counters[cpu] for cpu in selected},
        {str(SMT_SIBLINGS[cpu]): counters[SMT_SIBLINGS[cpu]] for cpu in selected},
    )


def terminate_group(process: subprocess.Popen, hard_deadline: float) -> int:
    if process.poll() is not None:
        return process.returncode
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    try:
        return process.wait(timeout=min(30, max(0.1, hard_deadline - time.time())))
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        return process.wait(timeout=2)


def copy_tree_new(source: Path, destination: Path):
    if destination.exists():
        raise FileExistsError(destination)
    shutil.copytree(source, destination)


def run_checked(command: list[str], source: Path, environment: dict):
    completed = subprocess.run(
        command,
        cwd=source,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            f"checkpoint command failed rc={completed.returncode}: "
            f"{completed.stderr[-1000:]}"
        )
    return completed.stdout


def make_checkpoint(
    source: Path,
    state_root: Path,
    label: str,
    runs: list[tuple[str, Path, Path]],
    environment: dict,
):
    evidence = state_root / "checkpoint-evidence" / f"through-{label}"
    evidence.parent.mkdir(exist_ok=True)
    evidence.mkdir()
    copy_tree_new(source / "controller-seed/base", evidence / "base")
    copy_tree_new(
        source / "controller-seed/external-unsat-audit",
        evidence / "external-unsat-audit",
    )
    runs_root = evidence / "runs"
    runs_root.mkdir()
    for run_label, run_root, supervisor_log in runs:
        destination = runs_root / run_label
        copy_tree_new(run_root, destination)
        shutil.copy2(supervisor_log, destination / "supervisor.log")
    prior_root = state_root / "checkpoint-records"
    if prior_root.is_dir():
        copy_tree_new(prior_root, evidence / "prior-checkpoints")
    builder = source / "tools/build_novel_full_audit_rolling_checkpoint.py"
    run_checked([str(PYTHON), str(builder), str(evidence)], source, environment)
    checkpoint = evidence / "rolling-checkpoint.json"
    validation_output = state_root / f"unused-validation-output-{label}"
    auditor = source / "tools/audit_novel_structural_forcing_rolling_resume.py"
    assembled = source / "certificates/defense-novel-structural-forcing-v1/assembled-complete-r1"
    run_checked(
        [
            str(PYTHON),
            str(auditor),
            str(assembled),
            str(checkpoint),
            str(validation_output),
            "--workers",
            "1",
            "--validate-only",
        ],
        source,
        environment,
    )
    prior_root.mkdir(exist_ok=True)
    checkpoint_copy = prior_root / f"rolling-through-{label}.json"
    shutil.copy2(checkpoint, checkpoint_copy)
    return checkpoint, digest(checkpoint)


def run_window(
    source: Path,
    state_root: Path,
    label: str,
    soft_text: str,
    hard_text: str,
    checkpoint: Path,
    checkpoint_sha: str,
    environment: dict,
):
    soft_stop = timestamp(soft_text)
    hard_deadline = timestamp(hard_text)
    while time.time() < soft_stop - 60:
        if available_memory() < MEMORY_FLOOR or free_bytes(state_root) < DISK_FLOOR:
            time.sleep(30)
            continue
        cpus, busy, sibling_busy = select_idle_cpus()
        if cpus:
            break
        time.sleep(30)
    else:
        return None, None, None
    run_root = state_root / "runs" / f"run-through-{label}"
    run_root.parent.mkdir(exist_ok=True)
    run_root.mkdir()
    preflight = {
        "schema": "connectplay-novel-full-audit-controller-preflight-v1",
        "time_utc": datetime.now(UTC).isoformat(),
        "selected_cpus": cpus,
        "selected_cpu_busy_fraction": busy,
        "excluded_smt_sibling_busy_fraction": sibling_busy,
        "authorized_cpus": list(AUTHORIZED_CPUS),
        "excluded_smt_siblings": sorted(SMT_SIBLINGS.values()),
        "workers": len(cpus),
        "memory_available": available_memory(),
        "disk_available": free_bytes(state_root),
        "checkpoint_sha256": checkpoint_sha,
        "soft_stop_utc": soft_text,
        "hard_deadline_utc": hard_text,
    }
    write_json_x(run_root / "preflight.json", preflight)
    output = run_root / "rolling-audit-v1"
    auditor = source / "tools/audit_novel_structural_forcing_rolling_resume.py"
    assembled = source / "certificates/defense-novel-structural-forcing-v1/assembled-complete-r1"
    command = [
        str(PYTHON),
        str(auditor),
        str(assembled),
        str(checkpoint),
        str(output),
        "--workers",
        str(len(cpus)),
    ]

    def limits():
        os.setpriority(os.PRIO_PROCESS, 0, 19)
        os.sched_setaffinity(0, set(cpus))
        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

    stdout_path = run_root / "auditor.stdout"
    stderr_path = run_root / "auditor.stderr"
    stdout = stdout_path.open("x")
    stderr = stderr_path.open("x")
    try:
        process = subprocess.Popen(
            command,
            cwd=source,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            preexec_fn=limits,
            start_new_session=True,
        )
    finally:
        stdout.close()
        stderr.close()
    stop_reason = None
    while process.poll() is None:
        now = time.time()
        if now >= soft_stop:
            stop_reason = "soft_stop"
        elif available_memory() < MEMORY_FLOOR or free_bytes(state_root) < DISK_FLOOR:
            stop_reason = "resource_floor"
        if stop_reason:
            terminate_group(process, hard_deadline)
            break
        time.sleep(2)
    returncode = process.wait(timeout=2)
    audit_path = output / "audit.json"
    source_manifest = json.loads((source / "source-manifest.json").read_text())
    source_unchanged = all(
        digest(source / relative) == expected
        for relative, expected in source_manifest.items()
    )
    summary = {
        "schema": "connectplay-novel-full-audit-rolling-run-v1",
        "returncode": returncode,
        "stop_reason": stop_reason,
        "direct_child_reaped": True,
        "workers": len(cpus),
        "nice": 19,
        "address_limit_bytes_per_process": ADDRESS_LIMIT,
        "memory_floor_bytes": MEMORY_FLOOR,
        "disk_floor_bytes": DISK_FLOOR,
        "soft_stop_utc": soft_text,
        "hard_deadline_utc": hard_text,
        "selected_cpus": cpus,
        "selected_cpu_busy_fraction": busy,
        "excluded_smt_sibling_busy_fraction": sibling_busy,
        "allowed_cpus": list(AUTHORIZED_CPUS),
        "excluded_smt_siblings": sorted(SMT_SIBLINGS.values()),
        "assembled_manifest_sha256": digest(assembled / "manifest.json"),
        "auditor_sha256": digest(auditor),
        "checkpoint_sha256": checkpoint_sha,
        "audit_sha256": digest(audit_path) if audit_path.is_file() else None,
        "source_manifest_sha256": digest(source / "source-manifest.json"),
        "source_unchanged": source_unchanged,
        "successful": returncode == 0 and stop_reason is None and source_unchanged,
    }
    write_json_x(run_root / "run-summary.json", summary)
    supervisor_log = run_root / "controller-supervisor.json"
    write_json_x(supervisor_log, summary)
    if not summary["successful"] and stop_reason not in {"soft_stop", "resource_floor"}:
        raise RuntimeError("rolling auditor exited unexpectedly")
    return run_root, supervisor_log, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state_root", type=Path)
    parser.add_argument("current_supervisor_pid", type=int)
    parser.add_argument("current_supervisor_start_ticks", type=int)
    parser.add_argument("current_runner")
    parser.add_argument("current_run_root", type=Path)
    parser.add_argument("current_supervisor_log", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    state_root = args.state_root.resolve()
    current_run = args.current_run_root.resolve()
    current_log = args.current_supervisor_log.resolve(strict=True)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or boot != BOOT_ID
        or not PYTHON.is_file()
        or not source.is_relative_to(AMAX_ROOT)
        or not state_root.is_relative_to(AMAX_ROOT)
        or not current_run.is_relative_to(AMAX_ROOT)
        or not current_log.is_relative_to(AMAX_ROOT)
        or state_root.exists()
        or time.time() >= FINAL_HARD_DEADLINE
        or start_ticks(args.current_supervisor_pid)
        != args.current_supervisor_start_ticks
        or argv(args.current_supervisor_pid)
        != [str(PYTHON), args.current_runner, str(current_run)]
    ):
        raise RuntimeError("controller identity, paths, current run, or deadline differ")
    source_manifest = json.loads((source / "source-manifest.json").read_text())
    if (
        digest(
            source
            / "certificates/defense-novel-structural-forcing-v1/assembled-complete-r1/manifest.json"
        )
        != PROOF_MANIFEST_SHA256
        or digest(source / "tools/audit_novel_structural_forcing_rolling_resume.py")
        != ROLLING_AUDITOR_SHA256
        or any(
            digest(source / relative) != expected
            for relative, expected in source_manifest.items()
        )
    ):
        raise ValueError("frozen controller source differs")
    state_root.mkdir()
    events_path = state_root / "events.jsonl"
    environment = dict(os.environ)
    environment.update(
        {
            "PYTHONPATH": os.pathsep.join(
                [str(source / "src"), str(source), str(source / "vendor")]
            ),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
        }
    )
    with events_path.open("x", buffering=1) as events:
        def event(name, **fields):
            events.write(
                json.dumps(
                    {"time_utc": datetime.now(UTC).isoformat(), "event": name, **fields}
                )
                + "\n"
            )

        event(
            "controller_started",
            final_hard_deadline_utc="2026-09-06T22:08:00Z",
            current_supervisor_pid=args.current_supervisor_pid,
            current_supervisor_start_ticks=args.current_supervisor_start_ticks,
        )
        while (Path("/proc") / str(args.current_supervisor_pid)).exists():
            if time.time() >= FINAL_HARD_DEADLINE:
                event("final_deadline_reached_while_waiting_current")
                return 0
            time.sleep(2)
        current_summary_path = current_run / "run-summary.json"
        if not current_summary_path.is_file():
            raise RuntimeError("current supervisor exited without a run summary")
        current_summary = json.loads(current_summary_path.read_text())
        event(
            "current_run_finished",
            successful=current_summary.get("successful"),
            audit_sha256=current_summary.get("audit_sha256"),
            run_summary_sha256=digest(current_summary_path),
        )
        if current_summary.get("successful") is True:
            write_json_x(
                state_root / "controller-summary.json",
                {
                    "schema": "connectplay-novel-full-audit-controller-summary-v1",
                    "successful": True,
                    "final_run": "r7",
                    "audit_sha256": current_summary["audit_sha256"],
                    "finished_before_reset": True,
                },
            )
            return 0
        runs = [("r7", current_run, current_log)]
        for label, soft_text, hard_text in WINDOWS:
            if time.time() >= FINAL_HARD_DEADLINE:
                break
            if time.time() >= timestamp(soft_text) - 60:
                event("window_skipped", label=label, reason="less_than_60_seconds")
                continue
            checkpoint, checkpoint_sha = make_checkpoint(
                source, state_root, label, runs, environment
            )
            checkpoint_payload = json.loads(checkpoint.read_text())
            event(
                "checkpoint_validated",
                label=label,
                checkpoint_sha256=checkpoint_sha,
                completed_case_records=checkpoint_payload["completed_case_records"],
                remaining_cases=checkpoint_payload["remaining_cases"],
            )
            result = run_window(
                source,
                state_root,
                label,
                soft_text,
                hard_text,
                checkpoint,
                checkpoint_sha,
                environment,
            )
            run_root, supervisor_log, summary = result
            if run_root is None:
                event("window_skipped", label=label, reason="no_idle_core_or_resource_floor")
                continue
            runs.append((label, run_root, supervisor_log))
            event(
                "rolling_run_finished",
                label=label,
                successful=summary["successful"],
                audit_sha256=summary["audit_sha256"],
                run_summary_sha256=digest(run_root / "run-summary.json"),
            )
            if summary["successful"]:
                write_json_x(
                    state_root / "controller-summary.json",
                    {
                        "schema": "connectplay-novel-full-audit-controller-summary-v1",
                        "successful": True,
                        "final_run": label,
                        "audit_sha256": summary["audit_sha256"],
                        "finished_before_reset": True,
                    },
                )
                return 0
        write_json_x(
            state_root / "controller-summary.json",
            {
                "schema": "connectplay-novel-full-audit-controller-summary-v1",
                "successful": False,
                "final_run": runs[-1][0],
                "audit_sha256": None,
                "finished_before_reset": False,
                "hard_boundary_utc": "2026-09-06T22:08:00Z",
            },
        )
        event("controller_finished_at_boundary", final_run=runs[-1][0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
