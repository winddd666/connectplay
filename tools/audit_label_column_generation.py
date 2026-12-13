"""Independent physical and identity audit of the completed short label loop."""

import argparse
import gzip
import hashlib
import json
from fractions import Fraction
from math import lcm
from pathlib import Path

from connectplay.block_grouped import decode_tiling
from connectplay.static_pairing_lp import check_dual, semantic_sha256

ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def image(targets, mapping):
    if (
        len(mapping) != 24
        or any(type(i) is not int for i in mapping)
        or set(mapping) != set(range(24))
    ):
        raise ValueError("candidate is not a complete typed bijection")
    original = {frozenset(i for i in range(24) if t >> i & 1) for t in targets}
    moved = {frozenset(mapping[i] for i in group) for group in original}
    back = {new: old for old, new in enumerate(mapping)}
    if {frozenset(back[i] for i in group) for group in moved} != original:
        raise ValueError("candidate inverse loses an original target")
    return sorted((sum(1 << i for i in group) for group in moved), key=lambda t: (t.bit_count(), t))


def bbox(cells):
    lookup = {tuple(point): i for i, point in enumerate(cells)}
    if len(lookup) != 24:
        raise ValueError("actual labels overlap")
    output = []
    for x in range(min(p[0] for p in cells) - 6, max(p[0] for p in cells) + 7):
        for y in range(min(p[1] for p in cells) - 6, max(p[1] for p in cells) + 7):
            for d, (dx, dy) in enumerate(DIRECTIONS):
                ids = {
                    lookup[(x + j * dx, y + j * dy)]
                    for j in range(7)
                    if (x + j * dx, y + j * dy) in lookup
                }
                if len(ids) >= 2:
                    output.append((x, y, d, sum(1 << i for i in ids)))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("loop", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bindings = {}

    def raw(path, expected=None):
        value = path.read_bytes()
        digest = hashlib.sha256(value).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("audited frozen source bytes differ: " + str(path))
        bindings[str(path.resolve())] = digest
        return value

    def read(path, expected=None):
        value = raw(path, expected)
        return json.loads(gzip.decompress(value) if path.suffix == ".gz" else value)

    original = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"
    matrix = read(
        original / "matrix.json", "9aa75538643273e348fc5dfc45acfa4af2f4a65abbe163d88426af0c77f1cfd7"
    )
    source_targets, source_audits = [], []
    for source in matrix["sources"]:
        release, pool, report = [
            read(original / source[k]["path"], source[k]["sha256"])
            for k in ("release", "pool", "verification")
        ]
        certificate = pool["certificates"][0]
        if (
            pool["size"] != 24
            or len(pool["certificates"]) != 1
            or report["verified"] is not True
            or report["status"] != "safe"
            or release["source_verification"]["full_report"] != report
            or semantic_sha256(certificate) != release["certificate_semantic_sha256"]
            or semantic_sha256(certificate) != source["expected"]["certificate_semantic_sha256"]
            or certificate["targets"] != release["targets"]
            or certificate["checked_states"] != release["certificate_checked_states"]
            or certificate["checked_states"] != report["defense_states"]
            or pool["source_result_sha256"] != report["result_sha256"]
            or pool["source_verification_sha256"] != source["verification"]["sha256"]
            or release["source_result"]["sha256"] != report["result_sha256"]
            or release["source_verification"]["sha256"] != source["verification"]["sha256"]
            or release["policy_file"]["sha256"] != source["pool"]["sha256"]
        ):
            raise ValueError("complete original proof identity or its original replay differs")
        source_targets.append(certificate["targets"])
        source_audits.append(
            {
                "certificate_semantic_sha256": semantic_sha256(certificate),
                "pool_sha256": source["pool"]["sha256"],
                "original_complete_replay_sha256": source["verification"]["sha256"],
                "original_replayed_states": certificate["checked_states"],
            }
        )
    base = read(
        ROOT
        / "certificates/defense-static-pairing-lp-v1/round11017-v1/geometry-001/problem.json.gz",
        "d876818bac6e970857eaa2ab48e893d7b3c3d6cd11043f3ef2548b18c6c4c83c",
    )
    expected_families = base["policy_targets"].copy()
    catalog, cached_masks = [], []
    tiling = decode_tiling(base["tiling"])
    for kind in (0, 1):
        cells = [list(tiling.unlocate((0, 0, kind), i)) for i in range(24)]
        if cells != base["kinds"][kind]["cells"]:
            raise ValueError("baseline physical labels differ")
        catalog.append(bbox(cells))
        cached_masks.append({})
    rows, additions = [], []
    for folder in sorted(args.loop.glob("round-*")):
        if not (folder / "periodic-bound.json").is_file():
            continue
        problem = read(folder / "problem.json.gz")
        value = read(folder / "result.json")
        wrapper = read(folder / "periodic-bound.json")
        if problem["policy_targets"] != expected_families or problem["tiling"] != base["tiling"]:
            raise ValueError("a prior declared or newly admitted target family was lost")
        for kind, lines in enumerate(catalog):
            actual = problem["kinds"][kind]
            if [list(line[:3]) for line in lines] != actual["real_lines"] or [
                line[3] for line in lines
            ] != actual["line_masks"]:
                raise ValueError("full independent bbox line catalog differs")
            for family, signature in zip(
                problem["policy_targets"], actual["policy_signatures"], strict=True
            ):
                expected = 0
                for target in family:
                    if target not in cached_masks[kind]:
                        cached_masks[kind][target] = sum(
                            1 << i for i, line in enumerate(lines) if target & line[3] == target
                        )
                    expected |= cached_masks[kind][target]
                if signature != expected:
                    raise ValueError("cumulative family has incorrect true-line capability")
        certificate = value["result"]["certificate"]
        if value["problem_sha256"] != semantic_sha256(problem):
            raise ValueError("LP result binds another complete problem")
        exact = check_dual(problem, certificate)
        w = wrapper["result"]["certificate"]
        if (
            w["weights"] != certificate["weights"]
            or w["kind_maxima"] != [row["t"] for row in certificate["local_duals"]]
            or w["upper_bound"] != certificate["upper_bound"]
            or wrapper["extended_proof_binding"]["problem_semantic_sha256"]
            != semantic_sha256(problem)
        ):
            raise ValueError("periodic wrapper changed its extended certificate")
        weights = [Fraction(*q) for q in w["weights"]]
        scale = lcm(*(q.denominator for q in weights))
        integers = [int(q * scale) for q in weights]
        successful, failed, max_raw = 0, [], 0
        verified_candidates = {}
        for case in matrix["cases"]:
            dest = folder / case["name"]
            if not dest.is_dir():
                continue
            question = read(dest / "question.json")
            source_index, kind = case["source_index"], case["kind"]
            expected_threshold = int(Fraction(*w["kind_maxima"][kind]) * scale // 1) + 1
            if (
                question["scale"] != scale
                or question["integer_weights"] != integers
                or question["threshold"] != expected_threshold
                or question["bound_sha256"]
                != bindings[str((folder / "periodic-bound.json").resolve())]
            ):
                raise ValueError("pricing question changed the current exact q or strict threshold")
            data = raw(dest / "native.jsonl")
            if not data:
                failed.append(
                    {
                        "case": case["name"],
                        "stderr": raw(dest / "native.stderr").decode(),
                        "unknown_is_not_no_improving_permutation": True,
                    }
                )
                continue
            proposals = [json.loads(line) for line in data.splitlines()]
            for proposal in proposals:
                targets = image(source_targets[source_index], proposal["permutation"])
                covered = [
                    line
                    for line in catalog[kind]
                    if any(target & line[3] == target for target in targets)
                ]
                width, height = problem["period"]
                score = sum(
                    integers[4 * ((y % height) * width + x % width) + d] for x, y, d, _ in covered
                )
                if (score, len(covered)) != (proposal["score"], proposal["raw"]):
                    raise ValueError("native score is not the actual bbox union")
                max_raw = max(max_raw, len(covered))
            report_path = dest / "verification.json"
            report = read(report_path)
            if (
                report["targets"] != targets
                or report["permutation"] != proposals[-1]["permutation"]
                or report["physical_score"]["score"] != score
                or report["threshold_reached"] != (score >= expected_threshold)
            ):
                raise ValueError("native final proposal differs from its source-image report")
            verified_candidates[str(report_path.resolve())] = (targets, score >= expected_threshold)
            successful += 1
        new = read(folder / "added.json") if (folder / "added.json").is_file() else []
        for item in new:
            path = Path(item["path"])
            report = read(path, item["sha256"])
            targets, exceeds = verified_candidates[str(path.resolve())]
            if not exceeds or report["targets"] != targets or targets in expected_families:
                raise ValueError(
                    "admission lacks a new complete source image above the current bound"
                )
            if item["policy_index"] != len(expected_families):
                raise ValueError("new column index changed")
            expected_families.append(targets)
            additions.append(
                {
                    "source_index": item["source_index"],
                    "kind": item["kind"],
                    "targets": targets,
                    "permutation": report["permutation"],
                    "verification_path": str(path),
                    "verification_sha256": item["sha256"],
                }
            )
        rows.append(
            {
                "round": folder.name,
                "policy_count": len(problem["policy_targets"]),
                "exact_upper_bound": exact["upper_bound"],
                "q_lcm": scale,
                "successful_short_native_cases": successful,
                "native_failures": failed,
                "independently_verified_new_columns": len(new),
                "raw_maximum": max_raw,
                "all_static_pairings_within_each_block_included": True,
            }
        )
    summary = read(args.loop / "summary.json")
    final = read(args.loop / "final-policy-targets.json")
    if (
        final != expected_families
        or summary["final_policy_count"] != len(final)
        or summary["added_columns"] != len(additions)
    ):
        raise ValueError("final cumulative library differs from the independently admitted columns")
    for path, expected in bindings.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("audited source changed")
    report = {
        "verified": True,
        "source_proof_identities": source_audits,
        "rounds": rows,
        "new_columns": additions,
        "final_policy_count": len(final),
        "all_original_and_new_true_physical_capabilities_checked": True,
        "large_games_replayed_here": False,
        "all_arbitrary_bijections_excluded": False,
        "input_files": bindings,
        "auditor_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    with (args.output / "audit.json").open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                "verified": True,
                "new_columns": len(additions),
                "final_count": len(final),
                "native_successes": [row["successful_short_native_cases"] for row in rows],
                "native_failures": [len(row["native_failures"]) for row in rows],
                "sha256": hashlib.sha256((args.output / "audit.json").read_bytes()).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
