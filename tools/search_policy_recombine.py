"""Propose and independently verify policy-library recombinations; CPU is the default."""

import argparse
import gzip
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling, verify_defense
from connectplay.policy_recombine import (
    checked_partial,
    coverage_masks,
    repeat_geometry,
    search_assignments,
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf8") as stream:
        return json.load(stream)


def write_new(path, record):
    with path.open("x", encoding="utf8") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")


def extract(record):
    if "certificates" in record:
        return [*record["certificates"], *record.get("defense_pool", [])]
    if "recombined" in record:
        return record["recombined"]["certificates"]
    if "answers" in record:
        return [answer.get("expanded_certificate", answer.get("certificate"))
                for answer in record["answers"]
                if answer.get("expanded_certificate", answer.get("certificate")) is not None]
    raise ValueError("unsupported policy source")


def verify_run(directory):
    library_path = directory / "library.json.gz"
    library_sha, library = digest(library_path), read(library_path)
    for cert in library["certificates"]:
        verify_defense(library["size"], cert)
    checked = []
    for path in sorted(directory.glob("case-*.json")):
        row = read(path)
        if row["library_sha256"] != library_sha:
            raise ValueError("candidate references a different policy library")
        tiling = decode_tiling(row["tiling"])
        if tiling.size != library["size"]:
            raise ValueError("candidate and policy-library sizes differ")
        result = checked_partial(tiling, row["k"], library["certificates"],
                                 row["search"]["selection"], row["search"]["covered"])
        if result["coverage"] != row["coverage"]:
            raise ValueError("candidate geometric coverage was modified")
        checked.append({"file": path.name, "sha256": digest(path),
                        "covered": result["coverage"]["covered"],
                        "total": result["coverage"]["total"]})
    return {"verified": True, "library_sha256": library_sha, "cases": checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--geometries", type=Path)
    parser.add_argument("--library", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--size", type=int, default=24)
    parser.add_argument("--k", type=int, default=7)
    parser.add_argument("--backend", choices=("python", "torch"), default="python")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--seed", type=int, default=20260905)
    parser.add_argument("--restarts", type=int, default=256)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--sweeps", type=int, default=4)
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--wall-seconds", type=float, default=300)
    parser.add_argument("--cpu-threads", type=int, default=1)
    parser.add_argument("--geometry-limit", type=int)
    parser.add_argument("--periods", nargs="+", default=["1x1"])
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify_run(args.verify)), flush=True)
        return
    if args.geometries is None or args.output is None or not args.library:
        parser.error("search requires --geometries, --library and --output")
    if args.output.exists():
        parser.error("output must be a new directory; all old artifacts are retained")
    if args.wall_seconds <= 0:
        parser.error("wall seconds must be positive")
    periods = [tuple(map(int, value.split("x"))) for value in args.periods]
    if any(len(value) != 2 or min(value) < 1 for value in periods):
        parser.error("periods must be positive CxB multipliers")
    started = monotonic()
    deadline = started + args.wall_seconds
    raw_geometries = read(args.geometries)
    if not isinstance(raw_geometries, list):
        parser.error("geometry input must be a list of tilings or checked parent paths")
    if args.geometry_limit is not None:
        raw_geometries = raw_geometries[:args.geometry_limit]
    policies, identities, sources, policy_sources = [], {}, [], []

    def register(path, record):
        source_index = len(sources)
        candidates = extract(record)
        sources.append({"path": str(path), "sha256": digest(path), "candidates": len(candidates)})
        for index, cert in enumerate(candidates):
            identity = tuple(sorted(set(cert["targets"])))
            if identity not in identities:
                verify_defense(args.size, cert)
                identities[identity] = len(policies)
                policies.append(cert)
                policy_sources.append([])
            policy_sources[identities[identity]].append([source_index, index])

    for path in args.library:
        record = read(path)
        if "size" in record and record["size"] != args.size:
            raise ValueError("policy-source size mismatch")
        register(path, record)
    geometries = []
    for row in raw_geometries:
        baseline = []
        if "tiling" in row:
            tiling, k = decode_tiling(row["tiling"]), row.get("k", args.k)
        else:
            path = Path(row["parent"])
            parent = read(path)
            tiling, k = decode_tiling(parent["tiling"]), parent["k"]
            register(path, parent)
            baseline = (parent["certificates"] if "certificates" in parent else
                        parent["recombined"]["certificates"])
        if tiling.size != args.size:
            raise ValueError("geometry and library local-cell counts differ")
        geometries.append((row["name"], tiling, k, baseline))
    if not policies:
        raise ValueError("no verified policies were supplied")
    args.output.mkdir(parents=True)
    (args.output / "checkpoints").mkdir()
    library_path = args.output / "library.json.gz"
    with gzip.open(library_path, "xt", encoding="utf8") as stream:
        json.dump({"schema": "connectplay-local-defense-pool-v1", "size": args.size,
                   "certificates": policies, "sources": sources,
                   "policy_sources": policy_sources}, stream, separators=(",", ":"))
    library_sha = digest(library_path)
    config = {"schema": "connectplay-policy-recombination-run-v1", "sources": sources,
              "geometry_sha256": digest(args.geometries), "library_sha256": library_sha,
              "policy_count": len(policies), "policy_sources": policy_sources,
              "arguments": {key: [str(path) for path in value] if key == "library" else
                            str(value) if isinstance(value, Path) else value
                            for key, value in vars(args).items()},
              "claim": "heuristic proposals; final certificates and physical coverage replayed"}
    write_new(args.output / "config.json", config)
    results = []
    for geometry_index, (name, original, k, baseline) in enumerate(geometries):
        for period in periods:
            if monotonic() >= deadline:
                break
            tiling, origins = repeat_geometry(original, *period)
            masks, lines = coverage_masks(tiling, k, [cert["targets"] for cert in policies])
            by_kind = {cert["kind"]: identities[tuple(sorted(set(cert["targets"])))]
                       for cert in baseline}
            initial = ([by_kind[kind] for kind in origins]
                       if all(kind in by_kind for kind in origins) else None)
            case_index = len(results)
            progress_index = 0

            def progress(snapshot, index=case_index, current_tiling=tiling,
                         current_k=k, current_name=name):
                nonlocal progress_index
                checkpoint = f"case-{index:04d}-{progress_index:06d}.json"
                write_new(args.output / "checkpoints" / checkpoint,
                          {"name": current_name, "tiling": asdict(current_tiling), "k": current_k,
                           "library_sha256": library_sha, "search": snapshot})
                progress_index += 1

            proposal = search_assignments(
                masks, lines, backend=args.backend, device=args.device, seed=args.seed + case_index,
                restarts=args.restarts, batch_size=args.batch_size, sweeps=args.sweeps,
                max_seconds=min(args.seconds, max(0.001, deadline - monotonic())),
                initial=initial, cpu_threads=args.cpu_threads, on_progress=progress)
            result = checked_partial(tiling, k, policies, proposal["selection"],
                                     proposal["covered"])
            candidate = {"schema": "connectplay-policy-recombination-v1", "name": name,
                         "geometry_index": geometry_index, "period": period,
                         "tiling": asdict(tiling),
                         "k": k, "library_sha256": library_sha, "search": proposal,
                         "coverage": result["coverage"], "verified": True}
            path = args.output / f"case-{case_index:04d}.json"
            write_new(path, candidate)
            summary = {"file": path.name, "sha256": digest(path), "name": name, "period": period,
                       "covered": proposal["covered"], "total": lines,
                       "restarts_completed": proposal["restarts_completed"]}
            results.append(summary)
            print(json.dumps(summary), flush=True)
    write_new(args.output / "summary.json", {"cases": results, "seconds": monotonic() - started,
                                             "library_sha256": library_sha,
                                             "optimality_claim": False})


if __name__ == "__main__":
    main()
