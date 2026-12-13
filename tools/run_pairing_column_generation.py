"""Bounded alternation of exact LP witnesses and verified static-pairing columns."""

import argparse
import gzip
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from math import lcm
from pathlib import Path
from time import monotonic

try:
    from check_policy_capacity_audit import protected_lines
except ModuleNotFoundError:  # imported as tools.run_pairing_column_generation
    from tools.check_policy_capacity_audit import protected_lines

from connectplay.block_grouped import decode_tiling, verify_defense
from connectplay.declared_policy_release import check_release_binding, linked_release_sources
from connectplay.periodic_capacity import check_bound
from connectplay.periodic_capacity_highs import propose_bound_highs
from connectplay.policy_capacity import physical_line_catalog


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.name.endswith(".gz") else raw), digest(raw)


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
    return digest(path.read_bytes())


def project(cells, targets, period, catalog):
    actual = {
        (*line["start"], line["direction_index"])
        for line in catalog
        if any(target & line["intersection_mask"] == target for target in targets)
    }
    independent = protected_lines(cells, targets, 7)
    if actual != independent:
        raise ValueError("independent actual-line algorithms disagree")
    width, height = period
    counts = dict(Counter(4 * ((y % height) * width + x % width) + d for x, y, d in actual))
    return counts


def frontier(options):
    """Keep witnesses for every finite 1x1 option discarded by exact containment."""
    masks, discarded = {}, []
    for index, counts in enumerate(options):
        mask = sum(1 << line for line in counts)
        if mask in masks:
            discarded.append({"policy": index, "dominator": masks[mask]})
        else:
            masks[mask] = index
    kept = []
    for mask, index in sorted(masks.items(), key=lambda row: row[0].bit_count(), reverse=True):
        dominator = next(
            (other_index for other_mask, other_index in kept if mask | other_mask == other_mask),
            None,
        )
        if dominator is None:
            kept.append((mask, index))
        else:
            discarded.append({"policy": index, "dominator": dominator})
    return kept, discarded


def finite_candidate(counts):
    """Screen only two-kind 1x1 assignments; this does not certify candidate safety."""
    if len(counts) != 2:
        raise ValueError("this bounded driver screens exactly two physical kinds")
    frontiers = [frontier(options) for options in counts]
    best, selected, union = -1, None, None
    for first, left in frontiers[0][0]:
        for second, right in frontiers[1][0]:
            covered = first | second
            total = covered.bit_count()
            if total > best:
                best, selected, union = total, [left, right], covered
    return {
        "coverage": best,
        "selection": selected,
        "covered_line_mask": hex(union),
        "frontier_sizes": [len(item[0]) for item in frontiers],
        "containment_witnesses": [item[1] for item in frontiers],
        "scope": "Finite 1x1 literal-ability candidate; selected policies require "
        "separate full safety and global geometry verification",
    }


def price_case(input_path, output_path):
    from connectplay.static_pairing_pricing import price_above_kind_max

    problem, sha = read(input_path)
    result = price_above_kind_max(
        problem["cells"],
        problem["period"],
        problem["weights"],
        problem["old_kind_maximum"],
        timeout_ms=problem["solver_ms"],
        maximize=True,
    )
    write(output_path, {"input_sha256": sha, "result": result})


def check_pricing_identity(result, original):
    from connectplay.static_pairing_pricing import make_pairing_problem

    scale = lcm(*(Fraction(*weight).denominator for weight in original["weights"]))
    threshold = Fraction(*original["old_kind_maximum"]) + Fraction(1, scale)
    expected = make_pairing_problem(
        original["cells"], original["period"], original["weights"], threshold
    )
    if result["problem"] != expected or result["problem_sha256"] != expected["problem_sha256"]:
        raise ValueError("pricing response changed actual cells, period, weights or threshold")


def startup_controls(root):
    from connectplay.static_pairing_pricing import (
        price_static_pairing,
        verify_static_pairing_column,
    )
    from tools.run_periodic_highs_batch import controls

    report = {"highs": controls(), "static_pairing": []}
    for kind in range(2):
        example, sha = read(root / f"inputs/static-control-kind-{kind}.json")
        checked = verify_static_pairing_column(example)
        if not checked["verified"] or verify_defense(24, example["certificate"]) != 36:
            raise ValueError("real static-pairing proof control failed")
        report["static_pairing"].append({"sha256": sha, "verification": checked})
    cells = [[0, 0], [1, 0], [0, 1], [1, 1]]
    for threshold, expected in ((2, "verified_new_column"), (3, "unknown")):
        result = price_static_pairing(cells, [1, 1], [1, 0, 0, 0], threshold, k=2, timeout_ms=1000)
        if result["status"] != expected:
            raise ValueError("actual pricing proposer positive/unknown control failed")
        if expected == "verified_new_column":
            verify_static_pairing_column(result)
        report["static_pairing"].append(result)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--price-case", type=Path, nargs=2)
    args = parser.parse_args()
    if args.price_case is not None:
        price_case(*args.price_case)
        return
    root = Path(__file__).resolve().parents[1]
    if Path.cwd() != root:
        raise ValueError("column generation must run in its own frozen directory")
    matrix, matrix_sha = read(root / "matrix.json")
    guard, guard_sha = read(root / "guard-config.json")
    if not any(job["identity"]["session"] == os.getsid(0) for job in guard["jobs"]):
        raise ValueError("column generation is outside its registered research session")
    manifest, manifest_sha = read(root / "source-manifest.json")

    def unchanged():
        if read(root / "source-manifest.json")[1] != manifest_sha:
            raise ValueError("frozen manifest changed")
        for name, row in manifest["files"].items():
            raw = (root / name).read_bytes()
            if len(raw) != row["bytes"] or digest(raw) != row["sha256"]:
                raise ValueError("frozen column-generation source changed")

    unchanged()
    from connectplay.static_pairing_pricing import verify_static_pairing_column

    started = monotonic()
    output = root / "column-output"
    output.mkdir()
    write(output / "startup-controls.json", startup_controls(root))
    summary, summary_sha = read(root / "inputs/capacity/capacity-summary.json")
    library, library_sha = read(root / "inputs/capacity/policy-targets.json")
    if not summary["verified"] or summary["policy_targets_sha256"] != library_sha:
        raise ValueError("capacity geometry or base ability binding differs")
    policies = [row["targets"] for row in library["policies"]]
    references = [{"source": "base-library", "index": i} for i in range(len(policies))]
    releases = []
    for name in matrix["releases"]:
        path = root / name
        release, sha = read(path)
        linked = {
            attachment: path.with_name(path.name + ".attachments").joinpath(attachment).read_bytes()
            for attachment in linked_release_sources(release)
        }
        basis = check_release_binding(release, linked)
        policies.append(release["targets"])
        references.append({"source": "verified-release", "path": name, "sha256": sha})
        releases.append({"path": name, "sha256": sha, "verification_basis": basis})
    verified_source_count = len(policies)
    supersets = []
    for name in matrix.get("ability_supersets", []):
        extra, sha = read(root / name)
        if extra["size"] != 24:
            raise ValueError("literal candidate board size differs")
        for index, row in enumerate(extra["policies"]):
            policies.append(row["targets"])
            references.append(
                {
                    "source": "literal-superset",
                    "path": name,
                    "index": index,
                    "local_safety_asserted_by_this_driver": False,
                }
            )
        supersets.append({"path": name, "sha256": sha})
    number = matrix["column_generation"]["geometry_index"]
    source = next(row for row in summary["geometries"] if row["geometry_index"] == number)
    geometry, geometry_sha = read(root / "inputs/capacity" / source["path"])
    if geometry_sha != source["sha256"]:
        raise ValueError("physical source geometry changed")
    tiling = decode_tiling(geometry["tiling"])
    if tiling.kind_count != 2 or tiling.size != 24:
        raise ValueError("this bounded driver requires two actual 24-label blocks")
    cells = [[tiling.unlocate((0, 0, kind), label) for label in range(24)] for kind in range(2)]
    catalogs = [physical_line_catalog(points, 7) for points in cells]
    counts = [
        [project(points, targets, tiling.period, catalog) for targets in policies]
        for points, catalog in zip(cells, catalogs, strict=True)
    ]
    line_count = 4 * tiling.period[0] * tiling.period[1]
    source_identity = {
        "matrix_sha256": matrix_sha,
        "source_manifest_sha256": manifest_sha,
        "guard_config_sha256": guard_sha,
        "capacity_summary_sha256": summary_sha,
        "policy_targets_sha256": library_sha,
        "releases": releases,
        "ability_supersets": supersets,
        "verified_source_count": verified_source_count,
        "initial_literal_policy_count": len(policies),
        "geometry_sha256": geometry_sha,
    }
    write(output / "inputs.json", source_identity)
    write(output / "initial-policy-index.json", {"references": references, "targets": policies})
    initial_policy_count = len(policies)
    config = matrix["column_generation"]
    if (
        type(config["max_rounds"]) is not int
        or not 1 <= config["max_rounds"] <= 64
        or not 1 <= config["price_wall_seconds"] <= 30
        or not 1 <= config["solver_ms"] <= 10000
        or not 1 <= config["wall_seconds"] <= 1800
    ):
        raise ValueError("invalid explicit bounded iteration budgets")
    rounds, reason, latest_bound_policy_count = [], "round_limit", None
    for round_index in range(config["max_rounds"]):
        if monotonic() - started >= config["wall_seconds"]:
            reason = "wall_limit"
            break
        directory = output / f"round-{round_index:03d}"
        directory.mkdir()
        proposed = propose_bound_highs(
            counts, line_count, Fraction(11 * line_count, 12), 5000, minimize_weight=True
        )
        if proposed["certificate"] is None:
            proposed = propose_bound_highs(counts, line_count, Fraction(11 * line_count, 12), 5000)
        if proposed["certificate"] is None:
            write(directory / "no-bound.json", proposed)
            reason = "no_verified_weight_proposal"
            break
        certificate = check_bound(counts, line_count, proposed["certificate"]["weights"])
        if certificate != proposed["certificate"]:
            raise ValueError("independent exact policy maximum differs")
        bound = {
            "geometry_index": number,
            "name": geometry["name"],
            "geometry_sha256": geometry_sha,
            "tiling": geometry["tiling"],
            "period": list(tiling.period),
            "policy_count": len(policies),
            "result": proposed,
            "source_identity": source_identity,
            "new_verified_static_columns": len(policies) - initial_policy_count,
        }
        bound_sha = write(directory / "bound.json", bound)
        latest_bound_policy_count = len(policies)
        candidate = finite_candidate(counts)
        write(directory / "finite-candidate.json", candidate)
        if candidate["coverage"] > 11 * line_count // 12:
            write(
                directory / "candidate-selected-targets.json",
                {
                    "candidate": candidate,
                    "policies": [policies[i] for i in candidate["selection"]],
                    "scope": "Potential global improvement requires separate "
                    "independent certification",
                },
            )
            reason = "finite_candidate_requires_independent_verification"
            rounds.append(
                {
                    "round": round_index,
                    "bound_sha256": bound_sha,
                    "literal_policy_count": len(policies),
                    "finite_coverage": candidate["coverage"],
                }
            )
            break

        def price(kind, directory=directory, certificate=certificate, bound_sha=bound_sha):
            input_path, result_path = (
                directory / f"kind-{kind}-input.json",
                directory / (f"kind-{kind}-result.json"),
            )
            input_sha = write(
                input_path,
                {
                    "cells": cells[kind],
                    "period": list(tiling.period),
                    "weights": certificate["weights"],
                    "old_kind_maximum": certificate["kind_maxima"][kind],
                    "solver_ms": config["solver_ms"],
                    "bound_sha256": bound_sha,
                },
            )
            timeout = False
            with (directory / f"kind-{kind}.log").open("x") as log:
                process = subprocess.Popen(
                    [
                        sys.executable,
                        str(Path(__file__)),
                        "--price-case",
                        str(input_path),
                        str(result_path),
                    ],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    cwd=root,
                )
                try:
                    process.wait(timeout=config["price_wall_seconds"])
                except subprocess.TimeoutExpired:
                    timeout = True
                    process.kill()  # Direct unreaped child: PID cannot be reused.
                    process.wait()
            lifecycle = {
                "kind": kind,
                "process_exit_code": process.returncode,
                "process_timeout": timeout,
                "status": "unknown",
                "verified_column": None,
            }
            if process.returncode == 0 and not timeout and result_path.exists():
                wrapper, sha = read(result_path)
                if wrapper["input_sha256"] != input_sha:
                    raise ValueError("pricing response binds a different original input")
                result = wrapper["result"]
                check_pricing_identity(result, read(input_path)[0])
                verification = verify_static_pairing_column(result)
                if result["status"] == "verified_new_column":
                    cert = result["certificate"]
                    verify_defense(24, cert)
                    actual = project(cells[kind], cert["targets"], tiling.period, catalogs[kind])
                    actual_score = sum(
                        (
                            Fraction(*certificate["weights"][line]) * multiplicity
                            for line, multiplicity in actual.items()
                        ),
                        Fraction(0),
                    )
                    if actual_score <= Fraction(*certificate["kind_maxima"][kind]):
                        raise ValueError(
                            "claimed new pairing does not improve the exact dual maximum"
                        )
                    lifecycle.update(
                        status="verified_new_column",
                        verified_column=cert,
                        result_sha256=sha,
                        independent_verification=verification,
                        actual_score=[actual_score.numerator, actual_score.denominator],
                    )
                elif result["status"] != "unknown":
                    raise ValueError("unrecognized pairing proposal status")
            write(directory / f"kind-{kind}-lifecycle.json", lifecycle)
            return lifecycle

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(price, range(2)))
        added = []
        existing = {tuple(sorted(targets)) for targets in policies}
        for row in results:
            if row["status"] != "verified_new_column":
                continue
            cert = row["verified_column"]
            key = tuple(sorted(cert["targets"]))
            if key in existing:
                continue
            existing.add(key)
            index = len(policies)
            policies.append(cert["targets"])
            for kind in range(2):
                counts[kind].append(
                    project(cells[kind], cert["targets"], tiling.period, catalogs[kind])
                )
            cert_sha = write(directory / f"added-policy-{index:05d}.json", cert)
            references.append(
                {
                    "source": "verified-static-pairing",
                    "path": str((directory / f"added-policy-{index:05d}.json").relative_to(root)),
                    "sha256": cert_sha,
                }
            )
            added.append(
                {
                    "policy_index": index,
                    "certificate_sha256": cert_sha,
                    "kind_priced": row["kind"],
                    "actual_score": row["actual_score"],
                }
            )
        record = {
            "round": round_index,
            "bound_sha256": bound_sha,
            "upper_bound": certificate["upper_bound"],
            "kind_maxima": certificate["kind_maxima"],
            "policy_count_at_bound": bound["policy_count"],
            "added": added,
            "finite_coverage": candidate["coverage"],
            "seconds": monotonic() - started,
            "pricing_statuses": [row["status"] for row in results],
        }
        write(directory / "summary.json", record)
        rounds.append(record)
        print(json.dumps(record), flush=True)
        if not added:
            reason = (
                "pricing_worker_failure"
                if any(
                    row["process_exit_code"] != 0 and not row["process_timeout"] for row in results
                )
                else "no_new_pairing_found_within_budget"
            )
            break
    unchanged()
    final_candidate = finite_candidate(counts)
    write(output / "final-finite-candidate.json", final_candidate)
    if final_candidate["coverage"] > 11 * line_count // 12:
        write(
            output / "final-candidate-selected-targets.json",
            {
                "candidate": final_candidate,
                "policies": [policies[i] for i in final_candidate["selection"]],
                "scope": "Candidate requires separate full safety and global geometry verification",
            },
        )
        reason = "finite_candidate_requires_independent_verification"
    write(output / "final-policy-index.json", {"references": references, "targets": policies})
    write(
        output / "complete.json",
        {
            "reason": reason,
            "rounds": rounds,
            "seconds": monotonic() - started,
            "policy_count": len(policies),
            "new_verified_static_columns": len(policies) - initial_policy_count,
            "latest_bound_policy_count": latest_bound_policy_count,
            "latest_bound_covers_final_policy_set": latest_bound_policy_count == len(policies),
            "final_finite_coverage": final_candidate["coverage"],
            "bound_scope": "Each bound covers exactly its policy_count_at_bound; columns "
            "added afterwards are not covered until a later bound explicitly includes them",
            "unresolved_pairing_search_is_not_a_universal_exclusion": True,
            "global_candidate_is_not_a_verified_defense": True,
            "source_identity": source_identity,
        },
    )


if __name__ == "__main__":
    main()
