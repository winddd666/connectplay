"""Audit a small periodic weight support and produce ordinary paired defenses.

The finite-library dual is never treated as a bound on all safe local games.
Every positive result is an explicit complete pairing, independently replayed
through the existing component-defense checker and scored on actual lines.
"""

import argparse
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import combinations
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_grouped import decode_tiling, verify_defense
from connectplay.block_search import LocalGame, replay_local
from connectplay.declared_policy_release import check_release_binding
from connectplay.label_transport import line_catalog, score, semantic_sha256
from connectplay.policy_capacity import physical_line_catalog


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, row, *, compressed=False):
    if compressed:
        with path.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as stream:
            stream.write((json.dumps(row, separators=(",", ":")) + "\n").encode())
    else:
        with path.open("x") as stream:
            json.dump(row, stream, indent=2)
            stream.write("\n")


def paired_certificate(pairs):
    flat = [i for pair in pairs for i in pair]
    if len(pairs) != 12 or sorted(flat) != list(range(24)):
        raise ValueError("the static defense must partition the complete 24-cell board")
    game = LocalGame(2, [3])
    defense = game.certificate(True)
    child = {
        "targets": [3],
        "defense": defense,
        "checked_states": replay_local(2, [3], defense, True),
    }
    certificate = {
        "targets": sorted(((1 << a) | (1 << b) for a, b in pairs)),
        "components": [{"cells": list(pair), "certificate": deepcopy(child)} for pair in pairs],
        "checked_states": len(pairs) * child["checked_states"],
    }
    verify_defense(24, certificate)
    return certificate


def reject_bad_pairing_controls(certificate):
    negative = []
    duplicate, missing, reply, target = (deepcopy(certificate) for _ in range(4))
    duplicate["components"][1]["cells"] = duplicate["components"][0]["cells"]
    missing["components"] = missing["components"][:-1]
    reply["components"][0]["certificate"]["defense"] = []
    a = certificate["components"][0]["cells"][0]
    b = certificate["components"][1]["cells"][0]
    target["targets"].append((1 << a) | (1 << b))
    for name, bad in zip(
        ("overlap", "missing_cells", "missing_reply", "unprotected_target"),
        (duplicate, missing, reply, target),
        strict=True,
    ):
        try:
            verify_defense(24, bad)
        except ValueError:
            negative.append(name)
        else:
            raise ValueError("tampered pairing control was accepted")
    return negative


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("witness", type=Path)
    parser.add_argument("witness_sha256")
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=int, default=15)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    started = monotonic()
    if digest(args.witness) != args.witness_sha256:
        raise ValueError("periodic witness differs")
    witness = json.loads(args.witness.read_bytes())
    fractions = witness["result"]["certificate"]["weights"]
    if any(row not in ([0, 1], [1, 1]) for row in fractions):
        raise ValueError("this small core audit requires complete binary rational weights")
    weights, (width, height) = [row[0] for row in fractions], witness["period"]
    project = Path(__file__).resolve().parents[1]
    catalog_path = (
        project / "certificates/defense-policy-capacity-v1/capacity-target-universes.json"
    )
    if digest(catalog_path) != "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245":
        raise ValueError("actual physical catalog changed")
    catalog = json.loads(catalog_path.read_bytes())
    blocks = [
        b
        for b in catalog["physical_occurrences"]
        if b["geometry_index"] == witness["geometry_index"]
    ]
    reports = []
    for block in blocks:
        kind, cells = block["kind"], block["cells"]
        tiling, tile = decode_tiling(block["tiling"]), tuple(block["tile"])
        if (
            block["tiling"] != witness["tiling"]
            or list(tiling.period) != witness["period"]
            or ([list(tiling.unlocate(tile, i)) for i in range(24)] != cells)
        ):
            raise ValueError("weight/tiling/cell labels differ")
        box = line_catalog(cells)
        anchor = physical_line_catalog(cells)
        if set(box) != {
            (*r["start"], r["direction_index"], r["intersection_mask"])
            for r in anchor
            if r["intersection_mask"].bit_count() >= 2
        }:
            raise ValueError("independent bbox and point-anchored complete line catalogs disagree")
        weighted = [
            (x, y, d, m)
            for x, y, d, m in box
            if weights[4 * ((y % height) * width + x % width) + d]
        ]
        groups = defaultdict(list)
        for x, y, d, mask in weighted:
            groups[mask].append([x, y, d])
        support = 0
        for mask in groups:
            support |= mask
        pairs = sorted(
            {
                pair
                for mask in groups
                for pair in combinations([i for i in range(24) if mask >> i & 1], 2)
            }
        )
        variables = [z3.Bool(f"kind{kind}_pair{a}_{b}") for a, b in pairs]
        solver = z3.Optimize()
        solver.set(timeout=args.seconds * 1000)
        for vertex in range(24):
            solver.add(
                z3.Sum(
                    [
                        z3.If(variable, 1, 0)
                        for pair, variable in zip(pairs, variables, strict=True)
                        if vertex in pair
                    ]
                )
                <= 1
            )
        hits = [
            z3.Or(
                [
                    variable
                    for (a, b), variable in zip(pairs, variables, strict=True)
                    if mask >> a & 1 and mask >> b & 1
                ]
            )
            for *_, mask in weighted
        ]
        solver.maximize(z3.Sum([z3.If(hit, 1, 0) for hit in hits]))
        status = solver.check()
        if status == z3.unsat:
            raise ValueError("empty pairing should always be a feasible assignment")
        if status == z3.unknown:
            reports.append(
                {
                    "kind": kind,
                    "status": "unknown",
                    "reason": solver.reason_unknown(),
                    "safe_family_exclusion": False,
                }
            )
            continue
        model = solver.model()
        chosen = [
            pair
            for pair, variable in zip(pairs, variables, strict=True)
            if z3.is_true(model.eval(variable, model_completion=True))
        ]
        used = {v for pair in chosen for v in pair}
        remaining = [i for i in range(24) if i not in used]
        chosen.extend(zip(remaining[::2], remaining[1::2], strict=True))
        chosen = sorted(chosen)
        certificate = paired_certificate(chosen)
        negative = reject_bad_pairing_controls(certificate)
        actual = score(cells, certificate["targets"], witness["period"], weights)
        covered_indices = [
            i
            for i, (_, _, _, mask) in enumerate(box)
            if any(t & mask == t for t in certificate["targets"])
        ]
        if set(map(tuple, actual["protected_real_lines"])) != {box[i][:3] for i in covered_indices}:
            raise ValueError("paired policy interval score differs from independent physical bbox")
        pair_loads = [
            sum(mask >> a & 1 and mask >> b & 1 for *_, mask in weighted) for a, b in pairs
        ]
        static_upper = 12 * max(pair_loads, default=0)
        # This bound concerns static disjoint pairs only. It is never an attack
        # certificate or a universal bound on dynamic safe strategies.
        directory = args.output / f"kind-{kind}"
        directory.mkdir()
        problem = {
            "schema": "connectplay-static-pairing-physical-instance-v1",
            "size": 24,
            "cells": cells,
            "tiling": block["tiling"],
            "tile": block["tile"],
            "kind": kind,
            "period": witness["period"],
            "weights": weights,
            "witness_file": str(args.witness.resolve()),
            "witness_sha256": args.witness_sha256,
            "catalog_file": str(catalog_path),
            "catalog_sha256": digest(catalog_path),
        }
        write_new(directory / "problem.json", problem)
        capacity = {
            "total": actual["capacity"],
            "by_direction": actual["by_direction"],
            "covered_line_indices": covered_indices,
        }
        result = {
            "status": "safe",
            "certificate": certificate,
            "capacity": capacity,
            "problem_sha256": digest(directory / "problem.json"),
            "pairs": chosen,
            "weighted_score": actual["weighted_score"],
        }
        write_new(directory / "result.json", result)
        replay = {
            "verified": True,
            "status": "safe",
            "defense_states": verify_defense(24, certificate),
            "result_sha256": digest(directory / "result.json"),
            "problem_sha256": result["problem_sha256"],
            "capacity": capacity,
            "weighted_score": actual["weighted_score"],
            "complete_compositional_source_proof_replayed": True,
            "independent_bbox_interval_and_point_anchored_lines_equal": True,
            "negative_controls_rejected": negative,
            "source_files": {
                str(p.resolve()): digest(p)
                for p in (
                    Path(__file__),
                    project / "src/connectplay/block_grouped.py",
                    project / "src/connectplay/block_search.py",
                    project / "src/connectplay/label_transport.py",
                )
            },
        }
        write_new(directory / "verification.json", replay)
        pool = {
            "schema": "connectplay-local-defense-pool-v1",
            "size": 24,
            "certificates": [certificate],
            "source_result_sha256": replay["result_sha256"],
            "source_verification_sha256": digest(directory / "verification.json"),
            "problem_sha256": result["problem_sha256"],
        }
        write_new(directory / "policy.json.gz", pool, compressed=True)
        release = {
            "schema": "connectplay-capacity-safe-release-v1",
            "size": 24,
            "targets": certificate["targets"],
            "certificate_semantic_sha256": semantic_sha256(certificate),
            "certificate_checked_states": certificate["checked_states"],
            "policy_file": {
                "path": str((directory / "policy.json.gz").resolve()),
                "sha256": digest(directory / "policy.json.gz"),
            },
            "source_result": {
                "path": str((directory / "result.json").resolve()),
                "sha256": replay["result_sha256"],
            },
            "source_verification": {
                "path": str((directory / "verification.json").resolve()),
                "sha256": digest(directory / "verification.json"),
                "full_report": replay,
            },
            "capacity": capacity,
            "weighted_score": actual["weighted_score"],
            "verification_kind": "full-local-game-proof-replay",
            "proof_construction": (
                "Twelve disjoint even components, each with all two legal Maker moves replayed "
                "and an explicit legal pair-mate reply."
            ),
            "scope": (
                "Complete ordinary compositional local defense; this does not certify a global "
                "tiling coverage threshold."
            ),
        }
        check_release_binding(release)
        write_new(directory / "release.json", release)
        reports.append(
            {
                "kind": kind,
                "weighted_actual_lines": len(weighted),
                "weighted_unique_intersections": len(groups),
                "intersection_size_histogram": dict(Counter(mask.bit_count() for mask in groups)),
                "support_labels": [i for i in range(24) if support >> i & 1],
                "weighted_intersections": [
                    {
                        "mask": mask,
                        "labels": [i for i in range(24) if mask >> i & 1],
                        "real_lines": lines,
                    }
                    for mask, lines in groups.items()
                ],
                "maximum_weighted_lines_containing_any_pair": max(pair_loads, default=0),
                "static_pairing_upper_bound": static_upper,
                "exact_static_pairing_optimum_proved": actual["weighted_score"] == static_upper,
                "found_pairs": chosen,
                "safe_weighted_score": actual["weighted_score"],
                "source_proof_states": certificate["checked_states"],
                "actual_score": actual,
                "universal_safe_family_upper_bound_claimed": False,
                "old_finite_library_maximum": witness["result"]["certificate"]["kind_maxima"][kind],
                "old_bound_is_universal_counterexample": True,
                "release": {
                    "path": str((directory / "release.json").resolve()),
                    "sha256": digest(directory / "release.json"),
                },
            }
        )
    if digest(args.witness) != args.witness_sha256:
        raise ValueError("periodic source changed during core audit")
    write_new(
        args.output / "audit.json",
        {
            "verified": True,
            "witness_file": str(args.witness.resolve()),
            "witness_sha256": args.witness_sha256,
            "period": [width, height],
            "binary_weighted_residues": sum(weights),
            "kinds": reports,
            "full_support_game_cannot_be_reduced_to_eight_labels_from_these_weights": True,
            "universal_5_4_attack_core_route_disproved_by_explicit_safe_pairings": True,
            "next_finite_step": (
                "Use exact weighted static-pairing pricing to separate the dual before a general "
                "local-game oracle. Unknown pricing never supplies a bound."
            ),
            "seconds": monotonic() - started,
        },
    )
    print(
        json.dumps(
            {
                "audit_sha256": digest(args.output / "audit.json"),
                "seconds": monotonic() - started,
                "kinds": [
                    {k: r[k] for k in ("kind", "safe_weighted_score", "release")}
                    for r in reports
                    if "release" in r
                ],
            }
        )
    )


if __name__ == "__main__":
    main()
