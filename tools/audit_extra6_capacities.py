"""Two physical algorithms for six fully sourced policies on 212 actual blocks."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import audit_geometry, decode_tiling
from connectplay.label_transport import map_targets, protected_lines, semantic_sha256
from connectplay.profile_geometry import bbox_lines
from connectplay.swap_transport import source_identity

EXPECTED_EXTRA = "5a0d23e04cb394f411ed10c058ff982fe0825d5e478106dd46c5f432d72ebea9"
EXPECTED_CATALOG = "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245"
NAMES = ["transport-a", "transport-b", "g0k0", "g0k1", "g1k0", "g1k1"]


def read(path):
    raw = path.read_bytes()
    value = json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
    return value, hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extra", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True)
    started = monotonic()
    extra, extra_sha = read(args.extra)
    catalog_path = root / "certificates/defense-policy-capacity-v1/capacity-target-universes.json"
    catalog, catalog_sha = read(catalog_path)
    if (extra_sha != EXPECTED_EXTRA or catalog_sha != EXPECTED_CATALOG
            or extra["ordered_names"] != NAMES or len(extra["policies"]) != 6
            or len(catalog["physical_occurrences"]) != 212):
        raise ValueError("the complete six-policy / 212-block scope changed")
    for path, expected in extra["source_files"].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("published original source bytes changed")
    admitted = []
    for index, row in enumerate(extra["policies"]):
        pool_path, report_path = (Path(row[key]["path"])
                                  for key in ("ordinary_pool", "original_verification"))
        pool, pool_sha = read(pool_path)
        report, report_sha = read(report_path)
        if (row["name"] != NAMES[index] or pool_sha != row["ordinary_pool"]["sha256"]
                or report_sha != row["original_verification"]["sha256"]
                or report != row["full_verification_report"] or pool["size"] != 24
                or len(pool["certificates"]) != 1):
            raise ValueError("new policy identity or previous complete replay differs")
        certificate = pool["certificates"][0]
        if (semantic_sha256(certificate) != row["certificate_semantic_sha256"]
                or certificate["targets"] != row["targets"]
                or certificate["checked_states"] != row["checked_states"]):
            raise ValueError("complete ordinary proof or its targets changed")
        if index < 2:
            if (report["existing_component_checker_called"] is not True
                    or report["component_checker_states"] != row["checked_states"]
                    or report["proof_cache_after"]["hits"] != 0
                    or report["transport_report"]["targets"] != row["targets"]
                    or len(certificate["components"]) != 1):
                raise ValueError("transport lacks the exact fresh component replay")
            component = certificate["components"][0]
            if (semantic_sha256(component["certificate"]) != row["original_child_semantic_sha256"]
                    or component["cells"] != row["permutation"]
                    or list(map_targets(24, component["certificate"]["targets"],
                                        component["cells"])) != row["targets"]):
                raise ValueError("complete label transport changed the original child")
        else:
            release_path = Path(row["release"]["path"])
            identity = source_identity(release_path.read_bytes(), pool_path.read_bytes(),
                report_path.read_bytes(), {"release_sha256": row["release"]["sha256"],
                    "pool_sha256": pool_sha, "verification_sha256": report_sha,
                    "certificate_semantic_sha256": row["certificate_semantic_sha256"]})
            if set(identity["source_targets"]) != set(row["targets"]):
                raise ValueError("newly replayed native source targets differ")
        admitted.append({"name": row["name"], "column_index": 11020 + index,
            "targets": row["targets"], "pool_sha256": pool_sha,
            "original_verification_sha256": report_sha,
            "certificate_semantic_sha256": row["certificate_semantic_sha256"],
            "states_previously_fully_replayed": row["checked_states"]})
    directions = {tuple(d): i for i, d in enumerate(catalog["directions"])}
    geometries, occurrences = {}, []
    for occurrence_index, occurrence in enumerate(catalog["physical_occurrences"]):
        tiling = decode_tiling(occurrence["tiling"])
        geometry_index = occurrence["geometry_index"]
        if geometry_index not in geometries:
            geometries[geometry_index] = audit_geometry(tiling)
        cells = occurrence["cells"]
        tile = tuple(occurrence["tile"])
        if (cells != [list(tiling.unlocate(tile, i)) for i in range(24)]
                or any(tiling.locate(tuple(p)) != (tile, occurrence["kind"], i)
                       for i, p in enumerate(cells))):
            raise ValueError("a catalog block changed its actual labels")
        boxed = bbox_lines(cells)
        stored = [(line["start"][0], line["start"][1], directions[tuple(line["direction"])],
                   row["mask"]) for row in occurrence["lines_by_intersection"]
                  for line in row["real_lines"]]
        if (sorted(stored) != list(map(tuple, boxed))
                or len({row[:3] for row in stored}) != len(stored)):
            raise ValueError("complete actual line intersections or multiplicity changed")
        capacities = []
        for policy in admitted:
            actual = {(x, y, d) for x, y, d, mask in boxed
                      if any(target & mask == target for target in policy["targets"])}
            intervals = protected_lines(cells, policy["targets"], 7)
            if actual != intervals:
                raise ValueError("two complete actual physical coverage sets disagree")
            capacities.append({"name": policy["name"], "total": len(actual),
                "by_direction": [sum(d == line[2] for line in actual) for d in range(4)],
                "covered_real_lines": sorted(actual)})
        occurrences.append({"occurrence_index": occurrence_index,
            **{key: occurrence[key] for key in ("geometry_index", "name", "kind", "tile", "cells",
                                               "universe_index", "parent_sha256")},
            "policies": capacities})
    if set(geometries) != set(range(48)):
        raise ValueError("geometry enumeration omitted or changed an old geometry")
    summaries = []
    for index, policy in enumerate(admitted):
        maximum = max(row["policies"][index]["total"] for row in occurrences)
        maxima = [{"occurrence_index": row["occurrence_index"],
                   "geometry_index": row["geometry_index"], "name": row["name"],
                   "kind": row["kind"], "universe_index": row["universe_index"],
                   "by_direction": row["policies"][index]["by_direction"]}
                  for row in occurrences if row["policies"][index]["total"] == maximum]
        summaries.append({"name": policy["name"], "maximum": maximum,
                          "maximum_occurrences": maxima, "over96": maximum > 96})
    for path, expected in extra["source_files"].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("published original changed during physical audit")
    if read(args.extra)[1] != extra_sha or read(catalog_path)[1] != catalog_sha:
        raise ValueError("complete input scope changed during audit")
    report = {"verified": True, "extra6_sha256": extra_sha, "catalog_sha256": catalog_sha,
        "policy_source_admission": admitted, "geometry_count": 48, "actual_block_count": 212,
        "independently_equal_complete_physical_sets": 1272, "summaries": summaries,
        "occurrences": occurrences, "seconds": monotonic() - started,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "full_game_replayed_here": False,
        "scope": "These six exact target families on 212 exact physical blocks; both algorithms "
                 "count distinct actual seven-lines. No new permutation or new game was searched, "
                 "and no global coverage lower bound is asserted."}
    raw = (json.dumps(report, separators=(",", ":")) + "\n").encode()
    with (args.output / "audit.json.gz").open("xb") as stream:
        stream.write(gzip.compress(raw, mtime=0))
    with (args.output / "source.py").open("xb") as stream:
        stream.write(Path(__file__).read_bytes())
    brief = {"verified": True, "summaries": summaries,
             "audit_sha256": read(args.output / "audit.json.gz")[1]}
    with (args.output / "summary.json").open("x") as stream:
        json.dump(brief, stream, indent=2)
        stream.write("\n")
    print(json.dumps(brief), flush=True)


if __name__ == "__main__":
    main()
