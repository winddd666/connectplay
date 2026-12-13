"""Check a known small strip, then run an explicit guarded strip matrix."""

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--native-source", type=Path,
                        default=Path(__file__).with_name("local_game_component_dfpn.cpp"))
    args = parser.parse_args()
    matrix = json.loads(args.matrix.read_text())
    if args.workers < 1 or args.workers > len(os.sched_getaffinity(0)):
        raise ValueError("workers exceed the guarded CPU allocation")
    args.output.mkdir(parents=True)
    started = monotonic()
    project = Path(__file__).resolve().parents[1]
    native_source = args.native_source.resolve(strict=True)
    native = args.native.resolve() if args.native else args.output / "wide-residual"
    if args.native is None:
        with (args.output / "compile.stdout").open("x") as stdout, (
                args.output / "compile.stderr").open("x") as stderr:
            subprocess.run(["g++", "-O3", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            str(native_source), "-o", str(native)],
                           stdout=stdout, stderr=stderr, timeout=90, check=True)
    script = project / "tools/solve_strip_components.py"

    def run(row):
        name = row["name"]
        if Path(name).name != name or name in (".", ".."):
            raise ValueError("invalid matrix case name")
        output = args.output / name
        command = [sys.executable, str(script), str(output), "--native", str(native),
                   "--native-source", str(native_source),
                   "--width", str(row["width"]), "--corner", row["corner"],
                   "--pairing-nodes", str(row.get("pairing_nodes", 32)),
                   "--component-states", str(row.get("component_states", 8192)),
                   "--max-states", str(row["max_states"]), "--seconds", str(row["seconds"])]
        with (args.output / (name + ".stdout")).open("x") as stdout, (
                args.output / (name + ".stderr")).open("x") as stderr:
            # No independent subprocess timeout here: killing just the Python
            # wrapper would strand its native child. Native timeouts are inside
            # that wrapper; the outer registered session guard covers replay.
            process = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
        path = output / "result.json"
        if not path.exists():
            return {"name": name, "status": "worker_failed_before_result",
                    "exit_code": process.returncode, "proof_checked": False}
        result = json.loads(path.read_text())
        return {"name": name, "exit_code": process.returncode,
                **{k: v for k, v in result.items() if k not in ("targets", "sources")}}

    write_new(args.output / "launch.json", {"started_utc": datetime.now(UTC).isoformat(),
              "matrix": matrix, "workers": args.workers,
              "lifecycle_deadline_enforced_by_registered_session_guard": True})
    control_row = matrix.get("control", {"name": "control-7-upper", "width": 7,
                                         "corner": "upper", "max_states": 100_000, "seconds": 30})
    if control_row["width"] not in (7, 8) or control_row["corner"] != "upper":
        raise ValueError("control must use the independently known 4x7 or 4x8 upper family")
    control = run(control_row)
    write_new(args.output / "control.json", control)
    if not control.get("proof_checked") or control["status"] != "unsafe":
        raise ValueError("known strip full-proof control failed")
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(run, row): row["name"] for row in matrix["cases"]}
        for future in as_completed(pending):
            try:
                result = future.result()
            except Exception as error:
                result = {"name": pending[future], "status": "launcher_error",
                          "error": repr(error), "proof_checked": False}
            results.append(result)
            print(json.dumps(result), flush=True)
            write_new(args.output / f"progress-{len(results):03d}.json",
                      {"planned": len(matrix["cases"]), "results": results,
                       "elapsed_seconds": monotonic() - started})
    report = {"planned": len(matrix["cases"]), "results": results,
              "elapsed_seconds": monotonic() - started,
              "full_g7_defense": any(row.get("full_g7_defense") for row in results)}
    write_new(args.output / "batch.json", report)
    return 0 if all(row.get("exit_code") == 0 for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
