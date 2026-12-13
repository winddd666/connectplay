"""Freeze a declared policy scope and prove finite-period coverage thresholds exactly."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import monotonic

from connectplay.declared_policy_release import check_release_binding, linked_release_sources
from connectplay.finite_policy_cover import (
    compile_coverages,
    prepare_problem,
    search_cover,
    verify_cover,
    verify_projection,
)
from tools.check_policy_capacity_audit import protected_lines


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), raw


def write(path, value):
    raw = (json.dumps(value, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return digest(raw)


def independent_coverages(occurrences, policies, base_period, repetitions):
    """Target collinearity/start intervals, then distinct projected class sets."""
    width, height = base_period
    nx, ny = repetitions
    local = [[protected_lines(o["cells"], targets, 7) for targets in policies]
             for o in occurrences]
    result = []
    for by in range(ny):
        for bx in range(nx):
            for kind in local:
                row = []
                for actual in kind:
                    classes = {4 * (((y + by * height) % (ny * height)) * (nx * width)
                                    + (x + bx * width) % (nx * width)) + direction
                               for x, y, direction in actual}
                    row.append(sum(1 << line for line in classes))
                result.append(row)
    return result


def geometry_period(occurrences):
    tiling = occurrences[0]["tiling"]
    width = tiling["columns"] * tiling["base"]["width"]
    height = tiling["bands"] * len(tiling["base"]["profile"])
    if (any(o["tiling"] != tiling for o in occurrences) or
            [o["kind"] for o in occurrences] != list(range(len(occurrences)))):
        raise ValueError("actual block representatives differ from the shared tiling")
    residues = [(x % width, y % height) for o in occurrences for x, y in o["cells"]]
    if len(residues) != len(set(residues)) or len(residues) != width * height:
        raise ValueError("physical periodic block ownership is not a partition")
    return width, height


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--catalog", type=Path, default=Path(
        "certificates/defense-policy-capacity-v1/capacity-target-universes.json"))
    parser.add_argument("--old-library", type=Path, default=Path(
        "certificates/defense-policy-capacity-v1/downloaded/policy-targets.json"))
    parser.add_argument("--release", type=Path, action="append", default=[])
    parser.add_argument("--geometries", type=int, nargs="+")
    parser.add_argument("--periods", nargs="+", default=["1x1"])
    parser.add_argument("--seconds-per-case", type=float, default=3)
    parser.add_argument("--nodes-per-case", type=int, default=100000)
    parser.add_argument("--wall-seconds", type=float, default=120)
    args = parser.parse_args()
    if (args.wall_seconds <= 0 or args.seconds_per_case <= 0 or args.nodes_per_case < 0 or
            args.output.exists()):
        parser.error("positive budgets and a new output directory are required")
    periods = [tuple(map(int, value.split("x"))) for value in args.periods]
    if any(len(p) != 2 or p not in ((1, 1), (2, 1), (1, 2), (2, 2)) for p in periods):
        parser.error("only the declared 1x1,2x1,1x2,2x2 scope is supported")
    started = monotonic()
    catalog, catalog_raw = read(args.catalog)
    old, old_raw = read(args.old_library)
    if (digest(catalog_raw) != "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245"
            or digest(old_raw) != catalog["policy_targets_sha256"]):
        raise ValueError("frozen geometry/library source binding changed")
    policies = [p["targets"] for p in old["policies"]]
    identities = [{"kind": "previous", "index": i} for i in range(len(policies))]
    raw_sources = {"catalog.json": catalog_raw, "old-policy-targets.json": old_raw}
    external = {args.catalog: digest(catalog_raw), args.old_library: digest(old_raw)}
    for index, path in enumerate(args.release):
        release, raw = read(path)
        linked = {}
        for name, source in linked_release_sources(release).items():
            source_path = Path(source["path"])
            data = source_path.read_bytes()
            linked[name] = data
            external[source_path] = digest(data)
            raw_sources[f"linked/release-{index:02d}/{name}"] = data
        basis = check_release_binding(release, linked, catalog)
        policies.append(release["targets"])
        identities.append({"kind": "released", "path": str(path), "release_sha256": digest(raw),
                           **basis})
        raw_sources[f"release-{index:02d}.json"] = raw
        external[path] = digest(raw)
    if any(t <= 0 or t.bit_count() < 2 or t >= 1 << 24 for p in policies for t in p):
        raise ValueError("policy targets do not fit the previously declared 24-cell scope")
    project = Path(__file__).resolve().parents[1]
    for name in ("src/connectplay/finite_policy_cover.py",
                 "src/connectplay/declared_policy_release.py", "tools/run_finite_policy_cover.py",
                 "tools/check_policy_capacity_audit.py"):
        raw = (project / name).read_bytes()
        raw_sources["source/" + name] = raw
        external[project / name] = digest(raw)
    args.output.mkdir(parents=True)
    for name, raw in raw_sources.items():
        path = args.output / "inputs" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    inputs = {"policy_count": len(policies), "policies": policies, "identities": identities,
              "input_files": {name: {"sha256": digest(raw), "bytes": len(raw)}
                              for name, raw in raw_sources.items()},
              "periods": periods, "geometries": args.geometries,
              "limits": {"seconds_per_case": args.seconds_per_case,
                         "nodes_per_case": args.nodes_per_case, "wall_seconds": args.wall_seconds},
              "local_game_proofs_replayed": False,
              "claim_scope": "Only these declared policy targets and named finite physical periods"}
    input_sha = write(args.output / "inputs.json", inputs)
    numbers = sorted({o["geometry_index"] for o in catalog["physical_occurrences"]})
    if args.geometries is not None:
        if not set(args.geometries).issubset(numbers):
            raise ValueError("unknown physical geometry index")
        numbers = list(dict.fromkeys(args.geometries))
    results, planned = [], len(numbers) * len(periods)
    for nx, ny in periods:
        for number in numbers:
            if monotonic() - started >= args.wall_seconds:
                break
            occurrence = sorted((o for o in catalog["physical_occurrences"]
                                 if o["geometry_index"] == number), key=lambda o: o["kind"])
            period = geometry_period(occurrence)
            ids, original = compile_coverages(occurrence, policies, period, (nx, ny))
            independently = independent_coverages(occurrence, policies, period, (nx, ny))
            if original != independently:
                raise ValueError("independently rebuilt finite physical coverage differs")
            line_count = 4 * period[0] * period[1] * nx * ny
            threshold = 11 * line_count // 12 + 1
            problem = prepare_problem(original, line_count, threshold, position_ids=ids)
            verify_projection(problem, independently)
            remaining = args.wall_seconds - (monotonic() - started)
            if remaining <= 0:
                break
            result = search_cover(problem, max_nodes=args.nodes_per_case,
                                  max_seconds=min(args.seconds_per_case, remaining))
            checked = verify_cover(problem, result)
            record = {"input_binding_sha256": input_sha, "geometry_index": number,
                      "name": occurrence[0]["name"], "repetitions": [nx, ny],
                      "base_period": period, "problem": problem, "result": result,
                      "verification": checked, "independent_physical_projection": True}
            filename = f"geometry-{number:03d}-period-{nx}x{ny}.json.gz"
            raw = json.dumps(record, separators=(",", ":")).encode()
            compressed = gzip.compress(raw, compresslevel=1, mtime=0)
            with (args.output / filename).open("xb") as stream:
                stream.write(compressed)
            row = {"geometry_index": number, "period": [nx, ny], "file": filename,
                   "sha256": digest(compressed), "bytes": len(compressed),
                   "line_count": line_count, "status": result["status"],
                   "proof_nodes": len(result["nodes"]), "search_seconds": result["seconds"],
                   "verification": checked}
            results.append(row)
            print(json.dumps(row), flush=True)
    if any(digest(path.read_bytes()) != sha for path, sha in external.items()):
        raise ValueError("frozen input or implementation changed during exact finite search")
    write(args.output / "summary.json", {"input_binding_sha256": input_sha,
          "planned": planned, "completed": len(results), "not_started": planned - len(results),
          "counts": dict(Counter(row["status"] for row in results)), "results": results,
          "seconds": monotonic() - started,
          "unknown_and_not_started_have_no_negative_claim": True,
          "any_positive_selection_requires_complete_source_proof_replay_before_release": True})


if __name__ == "__main__":
    main()
