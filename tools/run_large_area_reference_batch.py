"""Run explicit large-area cases with immutable snapshots and deadline accounting."""

import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, record):
    with path.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--indices", type=int, nargs="+", required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--seconds", type=float, default=600)
    parser.add_argument("--local-seconds", type=float, default=45)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--resume-bindings", type=Path)
    args = parser.parse_args()
    frontier = json.loads(args.frontier.read_text())
    if (args.output.exists() or args.workers < 1 or not args.indices
            or len(set(args.indices)) != len(args.indices)
            or any(index not in range(len(frontier["cases"])) for index in args.indices)):
        parser.error("need unique valid indices, a new output and positive workers")
    bindings = {} if args.resume_bindings is None else json.loads(args.resume_bindings.read_text())
    for index, row in bindings.items():
        if int(index) not in args.indices:
            parser.error("resume binding is outside this batch's declared indices")
        verification_path = Path(row["verification_path"])
        if digest(verification_path) != row["verification_sha256"]:
            parser.error("resume verification identity changed")
        verification = json.loads(verification_path.read_text())
        if (not verification["verified"] or verification["index"] != int(index)
                or verification["input_sha256"] != row["sha256"]
                or digest(Path(row["path"])) != row["sha256"]):
            parser.error("resume must be a previously verified exact saved record")
    args.output.mkdir(parents=True)
    frontier_sha = digest(args.frontier)
    native_sha = digest(args.native)
    matrix = {"indices": args.indices, "frontier_sha256": frontier_sha,
              "native_sha256": native_sha, "workers": args.workers,
              "seconds": args.seconds, "local_seconds": args.local_seconds,
              "max_states": args.max_states, "resume_bindings": bindings,
              "storage": "proof references; all objects and snapshots retained"}
    write_new(args.output / "matrix.json", matrix)
    script = Path(__file__).with_name("search_large_area_references.py")
    started = monotonic()

    def run(index):
        if digest(args.frontier) != frontier_sha or digest(args.native) != native_sha:
            raise ValueError("frozen frontier or native binary changed")
        output = args.output.resolve() / f"case-{index:03d}"
        command = [sys.executable, str(script), str(args.frontier.resolve()), str(output),
                   "--case-index", str(index), "--native", str(args.native.resolve()),
                   "--seconds", str(args.seconds), "--local-seconds", str(args.local_seconds),
                   "--max-states", str(args.max_states)]
        if str(index) in bindings:
            row = bindings[str(index)]
            command.extend(["--resume", row["path"], "--resume-sha256", row["sha256"]])
        with (args.output / f"case-{index:03d}.stdout").open("x") as stdout, (
                args.output / f"case-{index:03d}.stderr").open("x") as stderr:
            process = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
        if process.returncode:
            return {"index": index, "verified": False, "status": "run_failed",
                    "exit_code": process.returncode, "mathematical_exclusion": False}
        summary = json.loads((output / "summary.json").read_text())
        verification = json.loads((output / "verification.json").read_text())
        actual = digest(output / "result.json.gz")
        if (not verification["verified"] or summary["sha256"] != actual
                or verification["result_sha256"] != actual):
            raise ValueError("final coverage artifacts failed their identity binding")
        return {"index": index, "verified": True, **summary}

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(run, index): index for index in args.indices}
        for future in as_completed(pending):
            try:
                result = future.result()
            except Exception as error:
                result = {"index": pending[future], "verified": False, "error": str(error),
                          "mathematical_exclusion": False}
            results.append(result)
            print(json.dumps(result), flush=True)
            write_new(args.output / f"progress-{len(results):03d}.json", {
                "results": sorted(results, key=lambda row: row["index"]),
                "planned": len(args.indices), "seconds": monotonic() - started})
    final = {"planned": len(args.indices), "verified": sum(row["verified"] for row in results),
             "results": sorted(results, key=lambda row: row["index"]),
             "seconds": monotonic() - started}
    write_new(args.output / "batch.json", final)
    return 0 if final["planned"] == final["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
