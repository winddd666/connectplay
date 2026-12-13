"""Freeze 15 checked joint policies in two superperiods and enumerate compensation."""

import argparse
import gzip
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from time import monotonic

from connectplay.block_coverage import (
    line_report,
    make_coverage_constraints,
    physical_lines,
    preflight_coverage_constraints,
    search_coverage,
    verify_partial,
)
from connectplay.block_grouped import GroupedTiling, audit_geometry, verify_defense
from connectplay.block_search import BandTiling, LocalGame, replay_local
from tools.search_joint_coverage import repeat_grouped


def read_bound(path, expected=None):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None and digest != expected:
        raise ValueError(f"input hash mismatch: {path}")
    return json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw), digest


def write_record(path, record):
    raw = json.dumps(record, separators=(",", ":")).encode()
    if path.suffix == ".gz":
        raw = gzip.compress(raw, mtime=0)
    with path.open("xb") as stream:
        stream.write(raw)
    return hashlib.sha256(raw).hexdigest()


def baseline_record(tiling, k, certificates):
    result = {"schema": "connectplay-partial-defense-v1", "tiling": asdict(tiling), "k": k,
              "certificates": certificates, "coverage": line_report(tiling, k, certificates)}
    verify_partial(result)
    return result


def _covering_parts(line, certificates):
    selected = {cert["kind"]: cert["targets"] for cert in certificates}
    return [{**part, "protected_targets": [target for target in selected.get(part["kind"], [])
                                          if target & part["mask"] == target]}
            for part in line["parts"] if any(target & part["mask"] == target
                                             for target in selected.get(part["kind"], []))]


def prepare_case(tiling, k, baseline, certificate, kind, columns, bands, directory, source):
    """Use actual lifted coordinates; no arithmetic scaling of old loss counts."""
    verify_partial(baseline_record(tiling, k, baseline))
    verify_defense(tiling.size, certificate)
    lifted, initial = repeat_grouped(tiling, baseline, columns, bands)
    anchor = {**certificate, "kind": kind}
    revised = [anchor if cert["kind"] == kind else cert for cert in initial]
    before = physical_lines(lifted, k, initial)
    after = physical_lines(lifted, k, revised)
    covered_before = {index for index, line in enumerate(before) if line["covered"]}
    covered_after = {index for index, line in enumerate(after) if line["covered"]}
    gained, lost = covered_after - covered_before, covered_before - covered_after
    geometry = audit_geometry(lifted)
    cells = [list(lifted.unlocate((0, 0, kind), cell)) for cell in range(lifted.size)]
    if cells != [list(tiling.unlocate((0, 0, kind), cell)) for cell in range(tiling.size)]:
        raise ValueError("lift silently changed the anchored cell numbering")
    directory.mkdir(parents=True)
    records = {"parent": ("parent.json.gz", baseline_record(lifted, k, revised)),
               "baseline": ("geometric-baseline.json.gz", baseline_record(lifted, k, initial)),
               "gain": ("constraints-gain.json.gz", make_coverage_constraints(
                   lifted, k, fixed=[anchor], required_lines=gained)),
               "compensation": ("constraints-compensation.json.gz", make_coverage_constraints(
                   lifted, k, fixed=[anchor], required_lines=covered_before | gained))}
    preflight = preflight_coverage_constraints(lifted, k, records["compensation"][1])
    records["strict_preflight"] = ("strict-preflight.json.gz", preflight)
    files = {}
    for label, (name, record) in records.items():
        files[label] = {"path": name, "sha256": write_record(directory / name, record)}
    obligations = {"schema": "connectplay-anchored-physical-obligations-v1", "source": source,
                   "period_multipliers": [columns, bands], "geometry": geometry,
                   "anchor_kind": kind, "anchor_cells": cells,
                   "baseline_covered_lines": sorted(covered_before),
                   "anchored_covered_lines": sorted(covered_after),
                   "gained_lines": sorted(gained), "lost_lines": sorted(lost),
                   "lost_lines_without_unfixed_intersection": [index for index in sorted(lost)
                       if not any(part["kind"] != kind and part["mask"].bit_count() >= 2
                                  for part in after[index]["parts"])],
                   "compensation_required_lines": sorted(covered_before | gained),
                   "lines": [{"index": index, **before[index],
                              "baseline_covering_parts": _covering_parts(before[index], initial),
                              "anchored_covering_parts": _covering_parts(after[index], revised),
                              "unfixed_alternatives": [part for part in after[index]["parts"]
                                                       if part["kind"] != kind
                                                       and part["mask"].bit_count() >= 2]}
                             for index in sorted(gained | lost)]}
    files["obligations"] = {"path": "obligations.json", "sha256": write_record(
        directory / "obligations.json", obligations)}
    return {"name": directory.name, "source": source, "files": files,
            "period_multipliers": [columns, bands], "anchor_kind": kind,
            "baseline_covered": len(covered_before), "anchored_covered": len(covered_after),
            "total": len(before), "gained": len(gained), "lost": len(lost),
            "strict_preflight_status": preflight["status"],
            "lost_lines_without_unfixed_intersection": obligations[
                "lost_lines_without_unfixed_intersection"],
            "gained_lines": sorted(gained), "lost_lines": sorted(lost)}


def positive_control(directory):
    """Tiny exact game exercises the real grouped CLI geometry without large proofs."""
    board = GroupedTiling(BandTiling(2, (0,), signs=(1,), phases=(0,)), 2, 2,
                          (((0, 0), (1, 0)), ((0, 1), (1, 1))))

    def cert(targets, kind):
        game = LocalGame(4, targets)
        rows = game.certificate(True)
        return {"kind": kind, "targets": list(game.targets), "defense": rows,
                "checked_states": replay_local(4, list(game.targets), rows, True)}

    fixed = cert([3], 0)
    baseline = [fixed, cert([3, 12], 1)]
    row = prepare_case(board, 3, baseline, cert([5, 10], 0), 0, 1, 1, directory,
                       {"kind": "four-cell-exact-positive-control"})
    constraints, _ = read_bound(directory / row["files"]["gain"]["path"])
    result = search_coverage(board, 3, constraints=constraints, candidate_mode="improve")
    verify_partial(result)
    row["expected_status"] = result["status"]
    row["expected_covered"] = result["coverage"]["covered"]
    row["proof_sha256"] = write_record(directory / "exact-result.json.gz", result)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--index", type=Path, default=Path(
        "certificates/defense-joint-v2/structure/cooperative-verified-index.json"))
    parser.add_argument("--frontier", type=Path, default=Path(
        "certificates/defense-joint-v2/structure/double-gap-frontier.json"))
    parser.add_argument("--old-library", type=Path, default=Path(
        "certificates/defense-joint-v2/structure/double-gap-static-library.json.gz"))
    parser.add_argument("--limit", type=int, default=15)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.limit <= 15:
        parser.error("new output directory and a limit between 1 and 15 are required")
    root = Path(__file__).resolve().parents[1]
    index, index_sha = read_bound(args.index)
    frontier, frontier_sha = read_bound(args.frontier, index["source_frontier_sha256"])
    old_library, old_library_sha = read_bound(args.old_library)
    if old_library.get("size") != 24:
        raise ValueError("wrong old policy library local size")
    for cert in old_library["certificates"]:
        verify_defense(24, cert)
    args.output.mkdir(parents=True)
    old_archive = args.output / "old-library.json.gz"
    with old_archive.open("xb") as stream:
        stream.write(args.old_library.read_bytes())
    positive = positive_control(args.output / "positive-control")
    matrix = {"schema": "connectplay-anchored-coverage-matrix-v1", "cases": [],
              "source_index_sha256": index_sha, "source_frontier_sha256": frontier_sha,
              "old_library": {"path": "old-library.json.gz", "sha256": old_library_sha,
                              "certificates": len(old_library["certificates"])},
              "positive_control": positive,
              "scope": "one exact fixed joint policy, physical required lines, two superperiods"}
    started = monotonic()
    for seed in index["certificates"][:args.limit]:
        number = seed["double_gap_index"]
        proof, proof_sha = read_bound(root / seed["path"], seed["sha256"])
        question = frontier["questions"][number]
        cert = proof["certificate"]
        if "double_gap_index" in proof:
            if (proof["double_gap_index"] != number
                    or proof["occurrences"] != question["occurrences"]):
                raise ValueError("joint seed occurrence mapping differs")
        elif (proof.get("schema") != "connectplay-joint-structure-screen-v1"
              or proof.get("status") != "safe_joint" or proof.get("size") != 24
              or LocalGame(24, proof["targets"]).targets
              != LocalGame(24, question["targets"]).targets):
            raise ValueError("unsupported or mismatched joint seed proof")
        if (LocalGame(24, cert["targets"]).targets
                != LocalGame(24, question["targets"]).targets):
            raise ValueError("joint seed proof and source question differ")
        verify_defense(24, cert)
        occurrence = sorted(question["occurrences"], key=lambda row: (row["case"], row["kind"]))[0]
        parent_name = next(path for path in frontier["parents"]
                           if Path(path).parent.name == occurrence["case"])
        parent, parent_sha = read_bound(root / parent_name, frontier["parents"][parent_name])
        tiling = GroupedTiling.from_dict(parent["tiling"])
        baseline = parent["baseline"]
        verify_partial(baseline)
        inherited = next(c for c in baseline["certificates"] if c["kind"] == occurrence["kind"])
        expected = ((set(inherited["targets"]) - set(occurrence["removed"]))
                    | set(occurrence["added"]))
        if LocalGame(24, expected).targets != LocalGame(24, cert["targets"]).targets:
            raise ValueError("source occurrence target changes do not reconstruct the proof")
        source = {"double_gap_index": number, "proof_path": seed["path"], "proof_sha256": proof_sha,
                  "parent_path": parent_name, "parent_sha256": parent_sha, "occurrence": occurrence}
        for columns, bands in ((2, 1), (1, 2)):
            row = prepare_case(tiling, 7, baseline["certificates"], cert, occurrence["kind"],
                               columns, bands, args.output / f"seed-{number:03d}-{columns}x{bands}",
                               source)
            matrix["cases"].append(row)
            print(json.dumps({key: row[key] for key in (
                "name", "baseline_covered", "anchored_covered", "total", "gained", "lost",
                "strict_preflight_status", "lost_lines_without_unfixed_intersection")}),
                flush=True)
    matrix["preparation_seconds"] = round(monotonic() - started, 3)
    write_record(args.output / "matrix.json", matrix)
    print(json.dumps({"cases": len(matrix["cases"]),
                      "positive_control": positive["expected_status"],
                      "seconds": matrix["preparation_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
