"""Resume a frozen full-library paired large-type frontier, with per-case audits."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.run_four_batch_forcing_incremental_case import run_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    job, sha = read_record(args.job, args.job_sha256)
    if job.get("full_library_separation") is not True:
        raise ValueError("all prior and new libraries must be separated at every fresh model")
    args.output.mkdir(exist_ok=True)
    records = []
    for index in [11] + [i for i in range(len(job["tasks"])) if i != 11]:
        path = args.output / f"proof-{index:02d}.json.gz"
        if not path.exists():
            run_case(args.job, path, sha, index)
        proof, proof_sha = read_record(path)
        if proof["job_sha256"] != sha or proof["task_index"] != index:
            raise ValueError("completed case identity differs")
        audit_path = args.output / f"audit-{index:02d}.json"
        if not audit_path.exists():
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.audit_paired_large_refinement",
                    str(args.job),
                    str(path),
                    str(audit_path),
                ],
                check=True,
            )
        audit, audit_sha = read_record(audit_path)
        if not audit["verified"] or audit["proof_sha256"] != proof_sha:
            raise ValueError("completed case audit differs")
        records.append(
            {
                "task_index": index,
                "status": proof["status"],
                "proof_sha256": proof_sha,
                "audit_sha256": audit_sha,
            }
        )
        print(records[-1], flush=True)
    summary = {
        "schema": "connectplay-paired-large-refinement-batch-v1",
        "job_sha256": sha,
        "records": records,
        "full_library_separation": True,
        "boundary": "Fresh SAT is not local-game safety; forcing libraries audited separately.",
    }
    if not (args.output / "summary.json").exists():
        print(write_record(args.output / "summary.json", summary), flush=True)


if __name__ == "__main__":
    main()
