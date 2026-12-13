"""Build and independently check periodic line-weight bounds for the new 89 policy."""

import argparse
import gzip
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from time import monotonic

from check_policy_capacity_audit import protected_lines

from connectplay.block_grouped import decode_tiling
from connectplay.declared_policy_release import (
    check_release_binding,
    linked_release_sources,
    target_family,
)
from connectplay.periodic_capacity import check_bound, propose_bound
from connectplay.periodic_projection import project_policy_library


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.name.endswith(".gz") else data), digest(data)


def write(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capacity", type=Path, required=True)
    parser.add_argument("--release", type=Path, action="append", required=True)
    parser.add_argument("--ability-superset", type=Path, action="append", default=[],
                        help="Extra literal target abilities for an upper-bound relaxation only; "
                             "their local-game safety is not asserted")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--geometries", type=int, nargs="+")
    parser.add_argument("--solver-ms", type=int, default=5000)
    parser.add_argument("--wall-seconds", type=float, default=480)
    parser.add_argument("--logic", choices=("generic", "QF_LRA", "highs", "highs-min-weight"),
                        default="generic")
    args = parser.parse_args()
    if args.output.exists() or min(args.solver_ms, args.wall_seconds) <= 0:
        parser.error("new output directory and positive budgets required")
    started = monotonic()
    summary, summary_sha = read(args.capacity / "capacity-summary.json")
    library, library_sha = read(args.capacity / "policy-targets.json")
    if library_sha != summary["policy_targets_sha256"] or not summary["verified"]:
        raise ValueError("input evidence binding is not verified")
    policies = [policy["targets"] for policy in library["policies"]]
    releases = []
    for path in args.release:
        release, sha = read(path)
        linked_bytes, linked_records = {}, {}
        attachments = path.with_name(path.name + ".attachments")
        for name, source in linked_release_sources(release).items():
            source_path = attachments / name if attachments.is_dir() else Path(source["path"])
            raw = source_path.read_bytes()
            if digest(raw) != source["sha256"]:
                raise ValueError("declared ability attachment changed")
            linked_bytes[name] = raw
            linked_records[name] = {"path": str(source_path), "sha256": digest(raw)}
        basis = check_release_binding(release, linked_bytes=linked_bytes)
        policies.append(release["targets"])
        releases.append({"path": str(path), "sha256": sha,
                         "linked_files": linked_records, "verification_basis": basis})
    verified_policy_count = len(policies)
    supersets = []
    for path in args.ability_superset:
        extra, sha = read(path)
        if type(extra.get("size")) is not int or extra["size"] != 24:
            raise ValueError("additional literal abilities have a different board size")
        if not isinstance(extra.get("policies"), list) or not extra["policies"]:
            raise ValueError("nonempty explicit ability list required")
        for row in extra["policies"]:
            target_family(row["targets"])
            policies.append(row["targets"])
        supersets.append({"path": str(path), "sha256": sha,
                          "added_literal_abilities": len(extra["policies"]),
                          "local_game_safety_asserted": False,
                          "purpose": "Additional columns only relax a coverage upper bound; "
                                     "positive assignments need separate full safety proofs"})
    args.output.mkdir(parents=True)
    source_paths = [Path(__file__),
                    Path(__file__).parents[1] / "src/connectplay/periodic_capacity.py",
                    Path(__file__).parent / "check_policy_capacity_audit.py",
                    Path(__file__).parents[1] / "src/connectplay/policy_capacity.py",
                    Path(__file__).parents[1] / "src/connectplay/block_grouped.py",
                    Path(__file__).parents[1] / "src/connectplay/declared_policy_release.py"]
    source_paths.append(Path(__file__).parents[1] / "src/connectplay/periodic_projection.py")
    if args.logic.startswith("highs"):
        source_paths.append(Path(__file__).parents[1]
                            / "src/connectplay/periodic_capacity_highs.py")
    source_hashes = {str(path): digest(path.read_bytes()) for path in source_paths}
    write(args.output / "inputs.json", {"capacity_summary_sha256": summary_sha,
          "policy_targets_sha256": library_sha, "releases": releases,
          "verified_source_policy_count": verified_policy_count, "ability_supersets": supersets,
          "policy_count": len(policies), "sources": source_hashes,
          "large_proofs_replayed": False})
    rows = []
    for row in summary["geometries"]:
        number = row["geometry_index"]
        if args.geometries is not None and number not in args.geometries:
            continue
        if monotonic() - started >= args.wall_seconds:
            break
        began = monotonic()
        geometry, geometry_sha = read(args.capacity / row["path"])
        if geometry_sha != row["sha256"]:
            raise ValueError("frozen physical geometry changed")
        tiling = decode_tiling(geometry["tiling"])
        width, height = tiling.period
        line_count = 4 * width * height
        if line_count != 96 * tiling.kind_count:
            raise ValueError("unexpected block density")
        counts, independent_counts, projection_reports = [], [], []
        for kind in range(tiling.kind_count):
            cells = [tiling.unlocate((0, 0, kind), i) for i in range(24)]
            vector, independent, projection_report = project_policy_library(
                cells, policies, tiling.period, independent_lines=protected_lines)
            counts.append(vector)
            independent_counts.append(independent)
            projection_reports.append(projection_report)
        if args.logic.startswith("highs"):
            from connectplay.periodic_capacity_highs import propose_bound_highs
            proposal = propose_bound_highs(counts, line_count, Fraction(11 * line_count, 12),
                                           args.solver_ms,
                                           minimize_weight=args.logic == "highs-min-weight")
        else:
            proposal = propose_bound(counts, line_count, Fraction(11 * line_count, 12),
                                     args.solver_ms,
                                     logic=None if args.logic == "generic" else args.logic)
        if proposal["certificate"] is not None:
            checked = check_bound(independent_counts, line_count,
                                  proposal["certificate"]["weights"])
            if checked != proposal["certificate"]:
                raise ValueError("independent physical rational bound differs")
        output = {"geometry_index": number, "name": geometry["name"],
                  "geometry_sha256": geometry_sha, "tiling": geometry["tiling"],
                  "period": [width, height], "policy_count": len(policies),
                  "verified_source_policy_count": verified_policy_count,
                  "unverified_literal_ability_count": len(policies) - verified_policy_count,
                  "capacity_sum": sum(max(sum(p.values()) for p in kind) for kind in counts),
                  "folded_counts_sha256": digest(json.dumps(counts, sort_keys=True).encode()),
                  "periodic_multiplicity_preserved": True,
                  "independent_real_line_sets_checked": len(policies) * tiling.kind_count,
                  "projection_verification": projection_reports,
                  "result": proposal, "seconds": monotonic() - began}
        name = f"geometry-{number:03d}.json"
        write(args.output / name, output)
        brief = {"geometry_index": number, "name": geometry["name"], "file": name,
                 "sha256": digest((args.output / name).read_bytes()),
                 "status": proposal["status"], "capacity_sum": output["capacity_sum"],
                 "seconds": output["seconds"]}
        rows.append(brief)
        print(json.dumps(brief), flush=True)
    if any(digest(path.read_bytes()) != source_hashes[str(path)] for path in source_paths):
        raise ValueError("runtime source changed during the audit")
    if (read(args.capacity / "capacity-summary.json")[1] != summary_sha
            or read(args.capacity / "policy-targets.json")[1] != library_sha
            or any(read(Path(row["path"]))[1] != row["sha256"] for row in releases)
            or any(digest(Path(source["path"]).read_bytes()) != source["sha256"]
                   for row in releases for source in row["linked_files"].values())
            or any(read(Path(row["path"]))[1] != row["sha256"] for row in supersets)):
        raise ValueError("input evidence changed during audit")
    write(args.output / "summary.json", {"geometries": rows, "seconds": monotonic() - started,
          "capacity_summary_sha256": summary_sha, "policy_targets_sha256": library_sha,
          "releases": releases, "source_hashes": source_hashes,
          "ability_supersets": supersets, "verified_source_policy_count": verified_policy_count,
          "claim": "Only explicit rational certificates are coverage upper bounds; "
                   "UNSAT or unknown means this bounded attempt returned no certificate"})


if __name__ == "__main__":
    main()
