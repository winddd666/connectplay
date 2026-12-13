"""Run a frozen parent, seed, and period matrix and merge checked attacks."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

from search_joint_coverage import atomic_archive, extract_attacks, read_record

from connectplay.block_coverage import verify_partial
from connectplay.block_grouped import decode_tiling


def freeze_matrix(parents, seeds, periods, seconds, max_states, max_rounds, local_seconds):
    rows = []
    for index, entry in enumerate(parents):
        spec = {"parent": entry} if isinstance(entry, str) else entry
        path = Path(spec["parent"]).resolve(strict=True)
        parent, digest = read_record(path)
        for columns, bands in periods:
            for seed in seeds:
                rows.append({"index": len(rows), "parent_index": index, "parent": str(path),
                             "parent_sha256": digest, "seed": seed,
                             "name": spec.get("name", parent.get("name", path.stem)),
                             "repeat_columns": columns, "repeat_bands": bands,
                             "seconds": seconds, "max_states": max_states,
                             "max_rounds": max_rounds, "local_seconds": local_seconds})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parents", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--oracle", choices=("native", "residual", "hybrid"), default="hybrid")
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--candidate-mode", choices=("preserve_model", "improve"),
                        default="preserve_model")
    parser.add_argument("--expand-component-targets", action="store_true")
    parser.add_argument("--exclude-setup-time", action="store_true")
    parser.add_argument("--periods", nargs="+", default=["1x1"])
    parser.add_argument("--seconds", type=float, default=180)
    parser.add_argument("--local-seconds", type=float, default=30)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--process-timeout", type=float, default=120)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--attack-source", action="append", type=Path, default=[])
    parser.add_argument("--defense-source", action="append", type=Path, default=[])
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()
    if args.output.exists() or args.workers < 1:
        parser.error("need a new output directory and a positive worker count")
    try:
        periods = [tuple(map(int, period.split("x"))) for period in args.periods]
        if any(len(period) != 2 or min(period) < 1 for period in periods):
            raise ValueError
    except ValueError:
        parser.error("periods use positive column x band multipliers, e.g. 1x1 2x1 1x2")
    parents = json.loads(args.parents.read_text())
    if not isinstance(parents, list) or not parents:
        parser.error("parents must be a nonempty JSON list")
    matrix = freeze_matrix(parents, args.seeds, periods, args.seconds, args.max_states,
                           args.max_rounds, args.local_seconds)
    args.output.mkdir(parents=True)
    frozen = {"schema": "connectplay-coverage-campaign-v1", "jobs": matrix,
              "workers": min(args.workers, len(matrix)), "oracle": args.oracle,
              "candidate_mode": args.candidate_mode,
              "expand_component_targets": args.expand_component_targets,
              "exclude_setup_time": args.exclude_setup_time,
              "native": str(args.native.resolve(strict=True)),
              "minimize_states": args.minimize_states, "process_timeout": args.process_timeout,
              "attack_sources": [str(path.resolve(strict=True)) for path in args.attack_source],
              "defense_sources": [str(path.resolve(strict=True)) for path in args.defense_source],
              "heuristic_policy": "skip unresolved local target supersets; proof solver unchanged"}
    (args.output / "matrix.json").write_text(json.dumps(frozen, indent=2) + "\n")
    if args.plan_only:
        print(json.dumps({"jobs": len(matrix), "matrix": str(args.output / "matrix.json")}))
        return
    script = Path(__file__).with_name("search_joint_coverage.py").resolve()
    started = monotonic()

    def run(spec):
        output = args.output.resolve() / f"job-{spec['index']:04d}"
        # Frozen hashes prevent a changed input from silently changing the experiment.
        _, digest = read_record(Path(spec["parent"]))
        if digest != spec["parent_sha256"]:
            raise ValueError("parent changed after matrix freeze")
        command = [sys.executable, str(script), spec["parent"], str(output),
                   "--native", frozen["native"], "--oracle", args.oracle, "--skip-unresolved",
                   "--candidate-mode", args.candidate_mode]
        if args.expand_component_targets:
            command.append("--expand-component-targets")
        if args.exclude_setup_time:
            command.append("--exclude-setup-time")
        for key in ("seed", "seconds", "max_states", "max_rounds", "local_seconds",
                    "repeat_columns", "repeat_bands"):
            command.extend(["--" + key.replace("_", "-"), str(spec[key])])
        command.extend(["--minimize-states", str(args.minimize_states),
                        "--process-timeout", str(args.process_timeout)])
        for source in frozen["attack_sources"]:
            command.extend(["--attack-source", source])
        for source in frozen["defense_sources"]:
            command.extend(["--defense-source", source])
        with (args.output / f"job-{spec['index']:04d}.log").open("w") as log:
            subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
        summary = json.loads((output / "summary.json").read_text())
        if summary["parent_sha256"] != spec["parent_sha256"]:
            raise ValueError("result parent mismatch")
        return {"index": spec["index"], **summary}

    results, failures = [], []
    with ThreadPoolExecutor(max_workers=frozen["workers"]) as pool:
        futures = {pool.submit(run, spec): spec for spec in matrix}
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
                print(json.dumps(result), flush=True)
            except Exception as error:
                failure = {"index": futures[future]["index"], "error": str(error)}
                failures.append(failure)
                print(json.dumps(failure), flush=True)
            progress = {"results": sorted(results, key=lambda row: row["index"]),
                        "failures": failures, "planned": len(matrix),
                        "elapsed_seconds": round(monotonic() - started, 3)}
            temporary = args.output / "batch.json.tmp"
            temporary.write_text(json.dumps(progress, indent=2) + "\n")
            temporary.replace(args.output / "batch.json")
    # The next batch can consume this union without replaying unrelated geometry.
    pools = {}
    for result in sorted(results, key=lambda row: row["index"]):
        path = args.output / f"job-{result['index']:04d}" / "result.json.gz"
        record, digest = read_record(path)
        if digest != result["sha256"]:
            raise ValueError("campaign archive hash mismatch")
        verify_partial(record)
        size = decode_tiling(record["tiling"]).size
        pool = pools.setdefault(size, {"witnesses": {}, "sources": []})
        # verify_partial just replayed the complete payload, so extraction must
        # not replay it a third time after the child and this parent verification.
        for witness in extract_attacks(record, size, verify=False):
            pool["witnesses"].setdefault(tuple(witness["targets"]), witness)
        pool["sources"].append({"path": str(path), "sha256": digest})
    for size, pool in pools.items():
        atomic_archive(args.output / f"attack-pool-{size}.json.gz", {
            "schema": "connectplay-local-attack-pool-v1", "size": size,
            "witnesses": list(pool["witnesses"].values()), "sources": pool["sources"]})
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
