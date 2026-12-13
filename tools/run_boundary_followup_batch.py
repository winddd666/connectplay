"""Run nine bounded boundary continuations with shared checked conflicts."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

from connectplay.boundary_evidence import digest
from connectplay.boundary_extension import read_record, write_new_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    config = read_record(args.config)
    for item in config["inputs"]:
        if digest(item["path"]) != item["sha256"]:
            raise ValueError("frozen boundary continuation input changed")
    analysis = read_record(Path(config["analysis"]) / "batch.json")
    closed = read_record(Path(config["analysis_exit"]))
    if not analysis["successful"] or not closed["successful"] or closed["remaining_members"] != 0:
        raise ValueError("shared boundary analysis has not completed successfully")
    output = Path(config["output"])
    output.mkdir()
    (output / "logs").mkdir()
    started = monotonic()

    def launch(index):
        directory = output / f"case-{index:02d}"
        command = [sys.executable, str(Path(__file__).with_name("search_boundary_followup.py")),
                   config["frontier"], config["analysis"], str(directory),
                   "--case-index", str(index), "--native", config["native"],
                   "--seed", str(20260906 + index)]
        for name in ("seconds", "max_states", "local_seconds", "process_timeout", "max_rounds"):
            command.extend(["--" + name.replace("_", "-"), str(config[name])])
        with (output / "logs" / f"case-{index:02d}.stdout").open("x") as stdout, (
                output / "logs" / f"case-{index:02d}.stderr").open("x") as stderr:
            process = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
        row = {"case_index": index, "returncode": process.returncode, "verified": False}
        if process.returncode == 0 and (directory / "verification.json").exists():
            summary = read_record(directory / "summary.json")
            verification = read_record(directory / "verification.json")
            sha = digest(directory / "result.json.gz")
            if (verification["verified"] and sha == verification["sha256"] == summary["sha256"]):
                row.update(verified=True, summary=summary, result_sha256=sha)
        return row

    completed = []
    with ((output / "batch-events.jsonl").open("x", buffering=1) as events,
          ThreadPoolExecutor(max_workers=6) as pool):
        pending = [pool.submit(launch, index) for index in (2, 5, 8, 1, 0, 3, 6, 4, 7)]
        for task in as_completed(pending):
            row = task.result()
            completed.append(row)
            write_new_record(output / f"completed-{row['case_index']:02d}.json", row)
            events.write(json.dumps(row) + "\n")
            print(json.dumps(row), flush=True)
    batch = {"schema": "connectplay-boundary-followup-batch-v1", "cases": completed,
             "independently_verified": sum(row["verified"] for row in completed),
             "successful": all(row["verified"] for row in completed),
             "seconds": monotonic() - started, "frozen_inputs": config["inputs"]}
    write_new_record(output / "batch.json", batch)
    return 0 if batch["successful"] else 1


if __name__ == "__main__":
    sys.exit(main())
