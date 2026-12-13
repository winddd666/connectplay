"""Cold audit the locked two-geometry universe and three portable proofs."""

import argparse
import gzip
import hashlib
import json
from fractions import Fraction
from math import lcm
from pathlib import Path

from audit_label_column_generation import bbox, image

from connectplay.block_grouped import decode_tiling
from connectplay.static_pairing_lp import check_dual, semantic_sha256

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "certificates/defense-arbitrary-label-loop-independent-v1"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bindings = {}

    def raw_input(path, expected=None):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("frozen source bytes changed: " + str(path))
        bindings[str(path.resolve())] = digest
        return raw

    def read(path, expected=None):
        raw = raw_input(path, expected)
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    prepared = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"
    matrix = read(
        prepared / "matrix.json",
        "9aa75538643273e348fc5dfc45acfa4af2f4a65abbe163d88426af0c77f1cfd7",
    )
    source_info = matrix["sources"][0]
    pool = read(prepared / source_info["pool"]["path"], source_info["pool"]["sha256"])
    source = pool["certificates"][0]
    source_report = read(
        prepared / source_info["verification"]["path"], source_info["verification"]["sha256"]
    )
    if (
        semantic_sha256(source) != source_info["expected"]["certificate_semantic_sha256"]
        or source_report["verified"] is not True
        or source_report["defense_states"] != source["checked_states"]
        or source_report["result_sha256"] != pool["source_result_sha256"]
    ):
        raise ValueError("source complete proof identity differs from its original full replay")
    expected_hashes = [
        (
            "b729f5b7d2041efb7153f6034cc239427a80c64db789969d02ebd229b457008d",
            "396e16ae72eb81828842c01924b57026b40c368465b39b0cfa34c68dc4164eb5",
        ),
        (
            "3ce297b6666ae43471519db04441e95f05e237a0ad5f12d3c04cfd343c87f976",
            "905df106bf481890dd41040b9dc89344349197b7dc8b271f7db447d31bb00f89",
        ),
        (
            "9b9e07a60a086883a9194788eb43e72fe93773134e557ad6bae1ff8b53ce2ff7",
            "f000d6401b1b8eb8013a3d90908dbe5d72df65aa0c78463aaee7d225f3520b01",
        ),
    ]
    families, component_rows = [], []
    for index, (pool_sha, report_sha) in enumerate(expected_hashes, 11017):
        folder = WORK / f"component-releases-v1/column-{index}"
        current = read(folder / "policy.json.gz", pool_sha)
        report = read(folder / "verification.json", report_sha)
        if current["size"] != 24 or len(current["certificates"]) != 1:
            raise ValueError("ordinary transport pool has wrong size or count")
        certificate = current["certificates"][0]
        components = certificate["components"]
        if len(components) != 1 or components[0]["certificate"] != source:
            raise ValueError("portable child is not the complete unchanged original proof")
        permutation = components[0]["cells"]
        family = image(source["targets"], permutation)
        if (
            family != certificate["targets"]
            or certificate["checked_states"] != source["checked_states"]
            or semantic_sha256(certificate) != report["certificate_semantic_sha256"]
            or report["policy_file_sha256"] != pool_sha
            or report["existing_component_checker_called"] is not True
            or report["component_checker_states"] != source["checked_states"]
            or report["transport_report"]["targets"] != family
            or report["transport_report"]["permutation"] != permutation
            or report["proof_cache_before"]["hits"] != 0
            or report["proof_cache_before"]["entries"] != 0
            or report["proof_cache_after"]["misses"] != 1
            or report["proof_cache_after"]["hits"] != 0
        ):
            raise ValueError("complete component replay, mapping or semantic identity differs")
        for path, expected in report["input_files"].items():
            raw_input(Path(path), expected)
        families.append(family)
        component_rows.append(
            {
                "policy_index": index,
                "policy_path": str(folder / "policy.json.gz"),
                "policy_sha256": pool_sha,
                "verification_path": str(folder / "verification.json"),
                "verification_sha256": report_sha,
                "targets": family,
                "permutation": permutation,
                "complete_original_child_unchanged": True,
                "previous_fresh_component_replay_states": source["checked_states"],
                "previous_fresh_component_replay_seconds": report["component_checker_seconds"],
                "fresh_replay_rerun_by_this_cold_reader": False,
                "first_release_reused_without_duplicate_replay": index == 11017,
            }
        )
    wrapper_hashes = [
        "5f297b441bc57a16a5b2adb54f3cf176786a5624fd69098e976f5d68e0381e45",
        "ef5f6261ffece5b7dd32be75828bf2c7393095b0f0d666916957da4382718bbd",
    ]
    geometry_rows, shared = [], None
    for number, wrapper_sha in enumerate(wrapper_hashes):
        folder = WORK / f"final11020-v1/geometry-{number:03d}"
        wrapper = read(folder / "periodic-bound.json", wrapper_sha)
        problem = read(folder / "problem.json.gz")
        result = read(folder / "result.json")
        manifest = read(folder / "source-manifest.json")
        for name, expected in manifest.items():
            raw = (folder / "source" / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("original frozen source differs")
        original = read(
            ROOT
            / "certificates/defense-static-pairing-lp-v1/round11017-v1"
            / f"geometry-{number:03d}/problem.json.gz",
            (
                "3f1627229fa80d41f4fbc2ec5e5a711120b1f9d0df545b2bc3e1f9f2567b5212",
                "d876818bac6e970857eaa2ab48e893d7b3c3d6cd11043f3ef2548b18c6c4c83c",
            )[number],
        )
        if (
            problem["policy_targets"] != original["policy_targets"] + families
            or len(problem["policy_targets"]) != 11020
            or wrapper["policy_count"] != 11020
            or wrapper["geometry_index"] != number
            or problem["geometry_index"] != number
            or wrapper["tiling"] != problem["tiling"]
            or wrapper["period"] != problem["period"]
            or result["problem_sha256"] != semantic_sha256(problem)
        ):
            raise ValueError("terminal geometry or cumulative input identity differs")
        if shared is not None and problem["policy_targets"] != shared:
            raise ValueError("two geometries do not contain the same ordered families")
        shared = problem["policy_targets"]
        tiling = decode_tiling(problem["tiling"])
        for kind_number, kind in enumerate(problem["kinds"]):
            cells = [list(tiling.unlocate((0, 0, kind_number), i)) for i in range(24)]
            actual = bbox(cells)
            width, height = problem["period"]
            residues = [4 * ((y % height) * width + x % width) + d for x, y, d, _ in actual]
            if (
                cells != kind["cells"]
                or [list(line[:3]) for line in actual] != kind["real_lines"]
                or [line[3] for line in actual] != kind["line_masks"]
                or residues != kind["residues"]
            ):
                raise ValueError(
                    "independent actual bbox or repeated periodic line identity differs"
                )
            cache = {}
            for family, signature in zip(
                problem["policy_targets"], kind["policy_signatures"], strict=True
            ):
                expected = 0
                for target in family:
                    if target not in cache:
                        cache[target] = sum(
                            1 << i for i, line in enumerate(actual) if target & line[3] == target
                        )
                    expected |= cache[target]
                if signature != expected:
                    raise ValueError("a full cumulative family has an incorrect actual-line union")
        certificate = result["result"]["certificate"]
        exact = check_dual(problem, certificate)
        for path, expected in wrapper["extended_proof_binding"]["input_files"].items():
            raw_input(Path(path), expected)
        weights = [Fraction(*q) for q in certificate["weights"]]
        scale = lcm(*(q.denominator for q in weights))
        w = wrapper["result"]["certificate"]
        if (
            w["weights"] != certificate["weights"]
            or w["upper_bound"] != [176, 1]
            or certificate["upper_bound"] != [176, 1]
            or w["kind_maxima"] != [[242, 15], [242, 15]]
            or w["declared_policy_maxima"] != w["kind_maxima"]
            or w["all_static_pairing_upper_bounds"] != w["kind_maxima"]
            or wrapper["pricing"]["weight_scale"] != scale
            or wrapper["pricing"]["integer_weights"] != [int(q * scale) for q in weights]
            or wrapper["pricing"]["strict_integer_thresholds"]
            != [int(Fraction(242, 15) * scale) + 1] * 2
        ):
            raise ValueError("compatible pricing wrapper differs from exact all-static dual")
        geometry_rows.append(
            {
                "geometry": number,
                "wrapper_sha256": wrapper_sha,
                "weight_scale": scale,
                "exact": exact,
                "all_actual_family_signatures_recomputed": 22040,
            }
        )
    for path, expected in bindings.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("input changed during independent cold audit")
    record = {
        "verified": True,
        "geometries": geometry_rows,
        "portable_component_proofs": component_rows,
        "input_files": bindings,
        "all_static_pairings_within_each_actual_block_covered": True,
        "cross_block_static_pairings_covered": False,
        "all_label_bijections_closed": False,
        "full_game_replays_repeated_by_this_cold_reader": False,
    }
    with (args.output / "audit.json").open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                "verified": True,
                "policies": 11020,
                "portable_proofs": 3,
                "sha256": hashlib.sha256((args.output / "audit.json").read_bytes()).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
