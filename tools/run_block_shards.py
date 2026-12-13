"""Run disjoint frontier shards, archive certificates, and verify each archive."""

import argparse
import gzip
import json
import os
import platform
import shutil
import subprocess
import sys
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from time import monotonic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontier", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--area", type=int, default=20)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--minimize-states", type=int)
    parser.add_argument("--max-rounds", type=int, default=100)
    parser.add_argument("--template-seconds", type=float, default=60)
    parser.add_argument("--triple-forks", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--centered-forks", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--forcing-forks", action="store_true")
    parser.add_argument("--recursive-forks", action="store_true")
    parser.add_argument("--structural-only", action="store_true")
    parser.add_argument("--window", type=int, nargs=2)
    parser.add_argument("--seed-directory", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    frontier = args.frontier.resolve(strict=True)
    output = args.output.resolve()
    binary = args.native.resolve(strict=True)
    total = sum(
        r["area"] == args.area for r in json.loads(frontier.read_text())["unknown_templates"]
    )
    if not 1 <= args.workers <= total:
        parser.error("worker count must be positive and at most the frontier size")
    output.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join((str(root / "src"), str(root)))}
    started = monotonic()

    def run(index):
        directory = output / f"deep-{index:02d}"
        directory.mkdir(exist_ok=True)
        command = [
            sys.executable,
            str(root / "tools/search_blocks.py"),
            "--frontier",
            str(frontier),
            "--area",
            str(args.area),
            "--shard-index",
            str(index),
            "--shard-count",
            str(args.workers),
            "--native",
            str(binary),
            "--output",
            str(directory),
            "--verify",
            "--seconds",
            "600",
            "--max-states",
            str(args.max_states),
            "--max-rounds",
            str(args.max_rounds),
            "--template-seconds",
            str(args.template_seconds),
        ]
        if args.triple_forks:
            command.append("--triple-forks")
        if args.minimize_states is not None:
            command.extend(["--minimize-states", str(args.minimize_states)])
        if args.centered_forks:
            command.append("--centered-forks")
        if args.forcing_forks:
            command.append("--forcing-forks")
        if args.recursive_forks:
            command.append("--recursive-forks")
        if args.structural_only:
            command.append("--structural-only")
        if args.window:
            command.extend(["--window", *map(str, args.window)])
        if args.seed_directory:
            command.extend(["--seed-directory", str(args.seed_directory.resolve(strict=True))])
        while True:
            summary = directory / "summary.json"
            resume = ["--resume"] if summary.exists() else []
            with (directory / "search.log").open("a") as log:
                subprocess.run(
                    command + resume,
                    env=env,
                    cwd=root,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
            result = json.loads(summary.read_text())
            if result["completed"]:
                break
        plain = directory / "results.jsonl"
        if plain.exists():
            archive = directory / "results.jsonl.gz"
            temporary = directory / "results.jsonl.gz.partial"
            with plain.open("rb") as source, gzip.open(temporary, "wb") as target:
                shutil.copyfileobj(source, target)
            temporary.replace(archive)
            plain.unlink()
        with (directory / "verify.log").open("w") as log:
            checked = subprocess.run(
                [
                    sys.executable,
                    str(root / "tools/verify_blocks.py"),
                    str(directory),
                    "--parent",
                    str(frontier),
                    "--progress-every",
                    "5",
                ],
                env=env,
                cwd=root,
                stdout=subprocess.PIPE,
                stderr=log,
                text=True,
                check=True,
            )
        verification = json.loads(checked.stdout)
        (directory / "verification.json").write_text(json.dumps(verification, indent=2) + "\n")
        return {"shard": index, **verification}

    def progress():
        rows = []
        for log in sorted(output.glob("deep-*/search.log")):
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 8192))
                lines = stream.read().decode("utf-8", errors="replace").splitlines()
            for line in reversed(lines):
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(row, dict) and "processed" in row:
                    rows.append({"shard": log.parent.name, **row})
                    break
        return rows

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(run, index) for index in range(args.workers)}
        while pending:
            done, pending = wait(pending, timeout=30, return_when=FIRST_COMPLETED)
            for future in done:
                result = future.result()
                results.append(result)
                print(json.dumps({"finished": result}), flush=True)
            print(
                json.dumps(
                    {
                        "elapsed": round(monotonic() - started, 1),
                        "pending": len(pending),
                        "progress": progress(),
                    }
                ),
                flush=True,
            )
    if sum(r["verified"] for r in results) != total:
        raise ValueError("verified shard count does not cover frontier")
    report = {
        "host": platform.node(),
        "python": sys.version,
        "workers": args.workers,
        "area": args.area,
        "templates": total,
        "seconds": round(monotonic() - started, 3),
        "shards": sorted(results, key=lambda r: r["shard"]),
    }
    (output / "remote-run.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
