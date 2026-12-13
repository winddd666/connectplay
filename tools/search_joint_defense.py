"""Search explicit 24-cell cooperative repairs on a disjoint grouped tiling."""

import argparse
import gzip
import hashlib
import json
import platform
from collections import Counter
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_coverage import compose_library, line_report, verify_partial
from connectplay.block_grouped import GroupedTiling, audit_geometry, compose_base_defenses
from connectplay.block_native import NativeLocalGame
from connectplay.block_search import BandTiling
from connectplay.joint_defense import baseline_report, repair_trials, run_trial, verify_joint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--seconds", type=float, default=180)
    parser.add_argument("--trial-seconds", type=float, default=8)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        result = json.loads(gzip.decompress(args.verify.read_bytes()))
        verify_joint(result)
        args.output.write_text(json.dumps({"verified": True, "trials": len(result["trials"]),
                                          "complete": result["complete"]}) + "\n")
        return
    if args.output.exists():
        parser.error("output must be a new directory")
    args.output.mkdir(parents=True)
    root = Path(__file__).resolve().parents[1]
    spec = json.loads(args.cases.read_text())[args.index]
    parent_path = root / spec["parent"]
    raw = parent_path.read_bytes()
    parent = json.loads(gzip.decompress(raw))
    # Parent upper-bound proofs are not prerequisites; its defense and geometry are.
    inherited = {key: parent[key] for key in ("schema", "tiling", "k", "certificates", "coverage")}
    verify_partial(inherited)
    tiling = GroupedTiling.from_dict(spec["tiling"])
    if tiling.base != BandTiling.from_dict(parent["tiling"]):
        raise ValueError("base strategy geometry mismatch")
    certificates = compose_base_defenses(tiling, parent["certificates"])
    baseline = baseline_report(tiling, spec["k"], certificates)
    planned = repair_trials(tiling, spec["k"], certificates)
    result = {"schema": "connectplay-joint-repair-v1", "tiling": spec["tiling"], "k": spec["k"],
              "name": spec["name"], "parent_sha256": hashlib.sha256(raw).hexdigest(),
              "geometry": audit_geometry(tiling), "baseline": baseline, "planned": planned,
              "trials": [], "limits": {"seconds": args.seconds, "trial_seconds": args.trial_seconds,
                                       "max_states": args.max_states}}
    factory = partial(NativeLocalGame, binary=args.native.resolve(strict=True))
    started = monotonic()
    selected = {cert["kind"]: cert for cert in certificates}
    library = list(certificates)
    for index, trial in enumerate(planned):
        remaining = args.seconds - (monotonic() - started)
        if remaining <= 0:
            break
        requested = sorted(set([trial["added"], *[t for t in selected[trial["kind"]]["targets"]
                                                  if t != trial["removed"]]]))
        row = {"index": index, **trial, "requested": requested,
               **run_trial(tiling.size, requested, game_factory=factory, max_states=args.max_states,
                           seconds=min(args.trial_seconds, remaining))}
        if row["status"] == "safe":
            cert = {"kind": trial["kind"], "targets": requested, "defense": row["choices"],
                    "checked_states": row["checked_states"]}
            revised = [c for c in certificates if c["kind"] != cert["kind"]] + [cert]
            row["coverage"] = line_report(tiling, spec["k"], revised)
            library.append(cert)
        result["trials"].append(row)
        print(json.dumps({"index": index, "planned": len(planned), "status": row["status"],
                          "elapsed": round(monotonic() - started, 3)}), flush=True)
    result["complete"] = len(result["trials"]) == len(planned)
    result["seconds"] = round(monotonic() - started, 3)
    result["recombined"] = compose_library(tiling, spec["k"], library, max_seconds=15)
    result["provenance"] = {
        "ssh_alias": "amax77", "host": platform.node(), "python": platform.python_version(),
        "cases_sha256": hashlib.sha256(args.cases.read_bytes()).hexdigest(),
        "native_sha256": hashlib.sha256(args.native.read_bytes()).hexdigest(),
        "source_sha256": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted([*root.glob("src/connectplay/*.py"),
                                           Path(__file__).resolve()])}}
    archive = gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
    (args.output / "result.json.gz").write_bytes(archive)
    summary = {"name": spec["name"], "k": spec["k"], "planned": len(planned),
               "processed": len(result["trials"]), "complete": result["complete"],
               "counts": dict(Counter(r["status"] for r in result["trials"])),
               "initial": baseline["coverage"]["covered"],
               "covered": result["recombined"]["coverage"]["covered"],
               "total": baseline["coverage"]["total"], "seconds": result["seconds"],
               "sha256": hashlib.sha256(archive).hexdigest()}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
