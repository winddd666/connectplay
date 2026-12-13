"""Run the three same-geometry boundary library audits in one guarded session."""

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
            raise ValueError("frozen boundary analysis input changed")
    recovery = read_record(Path(config["recovered"]))
    closed = read_record(Path(config["recovery_exit"]))
    if (recovery["independently_verified_cases"] != 9 or not closed["successful"]
            or closed["remaining_members"] != 0):
        raise ValueError("boundary recovery has not completed successfully")
    output = Path(config["output"])
    output.mkdir()
    (output / "logs").mkdir()
    started = monotonic()

    def launch(area):
        command = [sys.executable, str(Path(__file__).with_name("analyze_boundary_followup.py")),
                   config["frontier"], config["recovered"], str(output / f"area-{area}"),
                   "--area", str(area), "--native", config["native"],
                   "--minimize-seconds", str(config["minimize_seconds"])]
        with (output / "logs" / f"area-{area}.stdout").open("x") as stdout, (
                output / "logs" / f"area-{area}.stderr").open("x") as stderr:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
        summary = output / f"area-{area}" / "summary.json"
        row = {"area": area, "returncode": result.returncode,
               "completed": result.returncode == 0 and summary.exists()}
        if row["completed"]:
            row.update(summary=read_record(summary), summary_sha256=digest(summary))
        return row

    completed = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = [pool.submit(launch, area) for area in (28, 30, 32)]
        for task in as_completed(pending):
            row = task.result()
            completed.append(row)
            write_new_record(output / f"completed-{row['area']}.json", row)
            print(json.dumps(row), flush=True)
    manifest = [{"path": str(path.relative_to(output)), "sha256": digest(path),
                 "bytes": path.stat().st_size} for path in sorted(output.rglob("*"))
                if path.is_file()]
    write_new_record(output / "artifact-manifest.json", {"files": manifest})
    batch = {"schema": "connectplay-boundary-analysis-batch-v1", "areas": completed,
             "successful": all(row["completed"] for row in completed),
             "seconds": monotonic() - started, "frozen_inputs": config["inputs"]}
    write_new_record(output / "batch.json", batch)
    return 0 if batch["successful"] else 1


if __name__ == "__main__":
    sys.exit(main())
