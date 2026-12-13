"""Wait for a locally idle core, then launch the frozen supplemental repair and guard."""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = Path("/home/xzq/projects/connectplay")
DEADLINE = datetime.datetime(2026, 9, 6, 22, 8, tzinfo=datetime.UTC).timestamp()


def usage():
    return {
        int(line.split()[0][3:]): [int(x) for x in line.split()[1:]]
        for line in Path("/proc/stat").read_text().splitlines()
        if line.startswith(("cpu0 ", "cpu2 ", "cpu5 "))
    }


def process_row(pid):
    path = Path("/proc") / str(pid)
    stat = (path / "stat").read_text()
    fields = stat[stat.rfind(")") + 2 :].split()
    return {
        "pid": pid,
        "sid": int(fields[3]),
        "start_token": fields[19],
        "command": (path / "cmdline").read_bytes().replace(b"\0", b" ").decode(),
    }


def main():
    state = BASE / "supplemental-launch-wait-v2"
    state.mkdir(exist_ok=True)
    counter = 0
    previous_idle = set()
    while time.time() < DEADLINE - 30:
        first = usage()
        time.sleep(5)
        second = usage()
        busy = {
            cpu: 1
            - (second[cpu][3] + second[cpu][4] - first[cpu][3] - first[cpu][4])
            / (sum(second[cpu]) - sum(first[cpu]))
            for cpu in first
        }
        counter += 1
        with (state / f"preflight-{counter:04d}.json").open("x") as stream:
            json.dump({"observed_at": time.time(), "cpu_busy": busy, "threshold": 0.1}, stream)
            stream.write("\n")
        idle_now = {cpu for cpu in (0, 2, 5) if busy[cpu] < 0.1}
        idle = [cpu for cpu in (0, 2, 5) if cpu in idle_now & previous_idle]
        previous_idle = idle_now
        if not idle:
            time.sleep(15)
            continue
        cpu = idle[0]
        out = BASE / "supplemental-run-local-r1"
        out.mkdir()
        frozen = BASE / "frozen-v2"
        job = BASE / "supplemental-job-1700-v1.json.gz"
        sha = hashlib.sha256(job.read_bytes()).hexdigest()
        if sha != "7960432d371e1924f71b5db60872365aea7ed5a6025b812eac489b55b55b7ab7":
            raise ValueError("frozen supplemental job differs")
        seconds = int(DEADLINE - time.time()) - 5
        cmd = [
            "timeout",
            "--signal=TERM",
            "--kill-after=5",
            str(seconds),
            "nice",
            "-n",
            "19",
            "taskset",
            "-c",
            str(cpu),
            str(ROOT / ".venv/bin/python"),
            "-m",
            "tools.run_domain_full_union_refinement",
            str(job),
            str(out),
            "--job-sha256",
            sha,
        ]
        env = dict(os.environ, PYTHONPATH=str(frozen / "src") + ":" + str(frozen))
        with (out / "controller.log").open("x") as log:
            proc = subprocess.Popen(
                cmd,
                cwd=frozen,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        guardcmd = [
            "nice",
            "-n",
            "19",
            str(ROOT / ".venv/bin/python"),
            str(BASE / "guard-session-v1.py"),
            "--sid",
            str(proc.pid),
            "--marker",
            "full-union-repair-v1",
            "--deadline",
            "2026-09-06T22:08:00+00:00",
            "--output",
            str(out / "session-guard-final.json"),
        ]
        with (out / "session-guard.log").open("x") as log:
            guard = subprocess.Popen(
                guardcmd,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        acceptance = {
            "schema": "connectplay-domain-full-union-supplemental-acceptance-v1",
            "job_sha256": sha,
            "cpu": cpu,
            "cpu_preflight_busy": busy,
            "nice": 19,
            "as_gib": 8,
            "frozen_source_binding_sha256": hashlib.sha256(
                (BASE / "frozen-source-binding-v2.json").read_bytes()
            ).hexdigest(),
            "guard_sha256": hashlib.sha256((BASE / "guard-session-v1.py").read_bytes()).hexdigest(),
            "processes": [process_row(proc.pid), process_row(guard.pid)],
            "cwd": str(frozen),
            "PYTHONPATH": env["PYTHONPATH"],
            "atomic_publication": True,
            "hard_cutoff_utc": "2026-09-06T22:08:00Z",
        }
        with (out / "acceptance-v1.json").open("x") as stream:
            json.dump(acceptance, stream, indent=2)
            stream.write("\n")
        print(json.dumps(acceptance), flush=True)
        return
    with (state / "deadline-before-launch.json").open("x") as stream:
        json.dump({"status": "not_launched_before_deadline"}, stream)


if __name__ == "__main__":
    main()
