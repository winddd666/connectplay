"""Bind three proved local policies, all 212 physical blocks and the g0 weight witness."""

import argparse
import gzip
import hashlib
import json
from itertools import combinations, permutations, product
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling
from connectplay.label_transport import (
    D4,
    DIRECTIONS,
    compose,
    d4_mapping,
    protected_lines,
    score,
    semantic_sha256,
    target_family,
)

RELEASES = (
    (
        "certificates/defense-local-capacity-v2/releases/universe-000-v1",
        "af0fa77d629fa69c002b7410c9174d21c626c1d48c1d86b7824e5ccd579542f4",
    ),
    (
        "certificates/defense-local-capacity-v2/releases/universe-002-v1",
        "186dd16e9927aa83b8fd510aca0397d31719b71011c575660032a675d18341fc",
    ),
    (
        "certificates/defense-local-capacity90-v2/releases/universe-000-capacity90-v1",
        "27a9b98a00460f3757a160a5c71c4d9c5be846a918f155321f85fcb0381fdff1",
    ),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--extra-release", nargs=2, action="append", default=[], metavar=("DIRECTORY", "SHA256")
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    (args.output / "inputs").mkdir()
    project = Path(__file__).resolve().parents[1]
    started = monotonic()
    input_rows = {}

    def bind(name, path, expected=None):
        raw = path.read_bytes()
        sha = digest(raw)
        if expected is not None and sha != expected:
            raise ValueError("frozen input changed: " + str(path))
        with (args.output / "inputs" / name).open("xb") as stream:
            stream.write(raw)
        input_rows[name] = {"source": str(path), "sha256": sha, "bytes": len(raw)}
        return raw

    catalog = json.loads(
        bind(
            "catalog.json",
            project / "certificates/defense-policy-capacity-v1/capacity-target-universes.json",
            "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245",
        )
    )
    witness = json.loads(
        bind(
            "weight-witness.json",
            project / "certificates/defense-capacity89-recombine-v1"
            / "three-policy-g0-control/geometry-000.json",
            "c987ebcb6bf7d44f7cf948013225c95c2c87bbba2063598189d04e1aec4439de",
        )
    )
    audit = json.loads(
        bind(
            "weight-audit.json",
            project / "certificates/defense-capacity89-recombine-v1"
            / "three-policy-g0-control/independent-58-line-audit.json",
            "c7e474bf3a741a8a1ba8e44036581a88dfd60cc6e12ddc0c01a248925fcc404d",
        )
    )
    if (
        not audit["verified"]
        or audit["pilot_sha256"] != input_rows["weight-witness.json"]["sha256"]
        or witness["result"]["status"] != "bound_verified"
    ):
        raise ValueError("weight witness lacks its exact independent audit")
    rational_weights = witness["result"]["certificate"]["weights"]
    if any(row not in ([0, 1], [1, 1]) for row in rational_weights):
        raise ValueError("only the fixed complete binary weight witness is supported")
    weights = [row[0] for row in rational_weights]
    assert len(weights) == 192 and sum(weights) == 58 and witness["period"] == [8, 6]
    assert witness["result"]["certificate"]["kind_maxima"] == [[17, 1], [25, 1]]
    policies = []
    for index, (directory, sha) in enumerate([*RELEASES, *args.extra_release]):
        release = json.loads(
            bind(f"policy-{index:02d}-release.json", project / directory / "release.json", sha)
        )
        raw = bind(
            f"policy-{index:02d}.json.gz",
            project / directory / "policy.json.gz",
            release["policy_file"]["sha256"],
        )
        pool = json.loads(gzip.decompress(raw))
        assert pool["size"] == release["size"] == 24 and len(pool["certificates"]) == 1
        certificate = pool["certificates"][0]
        assert certificate["targets"] == release["targets"]
        assert semantic_sha256(certificate) == release["certificate_semantic_sha256"]
        assert certificate["checked_states"] == release["certificate_checked_states"]
        assert pool["source_result_sha256"] == release["source_result"]["sha256"]
        assert pool["source_verification_sha256"] == release["source_verification"]["sha256"]
        verification = release["source_verification"]["full_report"]
        assert verification["verified"] and verification["status"] == "safe"
        assert verification["defense_states"] == certificate["checked_states"]
        assert verification["result_sha256"] == pool["source_result_sha256"]
        assert (
            verification["problem_sha256"]
            == pool["problem_sha256"]
            == release["problem"]["problem_sha256"]
        )
        baseline = score(release["problem"]["cells"], certificate["targets"], [8, 6], weights)
        assert baseline["capacity"] == release["capacity"]["total"]
        assert baseline["by_direction"] == release["capacity"]["by_direction"]
        policies.append(
            {
                "policy_index": index,
                "original_capacity": baseline["capacity"],
                "targets": list(target_family(24, certificate["targets"])),
                "source_cells": release["problem"]["cells"],
                "source_certificate_sha256": semantic_sha256(certificate),
                "source_policy_file": f"inputs/policy-{index:02d}.json.gz",
                "source_policy_file_sha256": digest(raw),
                "source_release_file": f"inputs/policy-{index:02d}-release.json",
                "source_release_sha256": sha,
                "source_checked_states": certificate["checked_states"],
                "source_full_proof_replay_reused_from_bound_release": True,
            }
        )
        del certificate, pool, raw
    occurrences = catalog["physical_occurrences"]
    assert len(occurrences) == 212 and len(catalog["universes"]) == 27
    blocks = []
    pairs = [(1 << a) | (1 << b) for a, b in combinations(range(24), 2)]
    for number, row in enumerate(occurrences):
        tiling = decode_tiling(row["tiling"])
        tile = tuple(row["tile"])
        cells = [list(tiling.unlocate(tile, i)) for i in range(24)]
        assert cells == row["cells"]
        assert all(
            tiling.locate(tuple(point)) == (tile, row["kind"], i) for i, point in enumerate(cells)
        )
        keys, line_masks = [], []
        for item in row["lines_by_intersection"]:
            for line in item["real_lines"]:
                direction = DIRECTIONS.index(tuple(line["direction"]))
                x, y = line["start"]
                dx, dy = DIRECTIONS[direction]
                points = {(x + j * dx, y + j * dy) for j in range(7)}
                assert (
                    sum(1 << i for i, point in enumerate(cells) if tuple(point) in points)
                    == item["mask"]
                )
                keys.append((x, y, direction))
                line_masks.append(item["mask"])
        assert len(keys) == len(set(keys))
        assert set(keys) == protected_lines(cells, pairs)
        selected = sum(
            1 << i
            for i, (x, y, direction) in enumerate(keys)
            if weights[4 * ((y % 6) * 8 + x % 8) + direction]
        )
        blocks.append(
            {
                "occurrence_index": number,
                "geometry_index": row["geometry_index"],
                "kind": row["kind"],
                "name": row["name"],
                "universe_index": row["universe_index"],
                "cells": cells,
                "line_masks": line_masks,
                "weighted_signature": hex(selected),
                "catalog_identity": semantic_sha256(
                    {"cells": cells, "line_keys": keys, "line_masks": line_masks}
                ),
            }
        )
    coordinate_maps = {}
    aliases = []
    # Index exact normalized shapes so all 212 x 212 x D4 pairs are considered
    # without testing incongruent pairs one coordinate at a time.
    lookup = {}
    for i, block in enumerate(blocks):
        cells = block["cells"]
        xmin, ymin = min(x for x, _ in cells), min(y for _, y in cells)
        key = tuple(sorted((x - xmin, y - ymin) for x, y in cells))
        lookup.setdefault(key, []).append(i)
    for i, block in enumerate(blocks):
        for matrix_index, matrix in enumerate(D4):
            a, b, c, d = matrix
            moved = [(a * x + b * y, c * x + d * y) for x, y in block["cells"]]
            xmin, ymin = min(x for x, _ in moved), min(y for _, y in moved)
            key = tuple(sorted((x - xmin, y - ymin) for x, y in moved))
            for j in lookup.get(key, ()):
                witness_map = d4_mapping(block["cells"], blocks[j]["cells"], matrix)
                assert witness_map is not None
                mapping = tuple(witness_map["permutation"])
                if mapping not in coordinate_maps:
                    coordinate_maps[mapping] = {
                        "index": len(coordinate_maps),
                        "source_occurrence": i,
                        "destination_occurrence": j,
                        **witness_map,
                    }
                aliases.append([i, j, matrix_index, coordinate_maps[mapping]["index"]])
    write_new(
        args.output / "coordinate-maps.json",
        {
            "maps": list(coordinate_maps.values()),
            "aliases": aliases,
            "tested_ordered_shape_pairs_with_D4": 212 * 212 * 8,
            "actual_congruent_maps": len(aliases),
        },
    )
    identity = tuple(range(24))
    swap = tuple((i + 12) % 24 for i in range(24))
    base_maps = {identity: {"kind": "identity"}, swap: {"kind": "swap_two_12_cell_slots"}}
    for mapping, evidence in coordinate_maps.items():
        base_maps.setdefault(
            mapping, {"kind": "coordinate_D4_translation", "coordinate_map": evidence["index"]}
        )
    for mapping, evidence in tuple(base_maps.items()):
        base_maps.setdefault(
            compose(mapping, swap), {"kind": "coordinate_then_slot_swap", "first": evidence}
        )
    structured_maps = {}
    for rows, columns, reflect_first, reflect_second, swap_slots in product(
        permutations(range(3)), permutations(range(4)), range(4), range(4), range(2)
    ):
        mapping = []
        for index in range(24):
            slot, within = divmod(index, 12)
            row, column = divmod(within, 4)
            row, column = rows[row], columns[column]
            reflect = reflect_first if slot == 0 else reflect_second
            row = 2 - row if reflect & 1 else row
            column = 3 - column if reflect & 2 else column
            mapping.append(12 * (slot ^ swap_slots) + 4 * row + column)
        structured_maps.setdefault(
            tuple(mapping),
            {
                "kind": "slot_row_column_permutation",
                "shared_row_map": list(rows),
                "shared_column_map": list(columns),
                "slot_reflections": [reflect_first, reflect_second],
                "swap_slots": bool(swap_slots),
            },
        )
    all_maps = dict(base_maps)
    all_maps.update({p: evidence for p, evidence in structured_maps.items() if p not in all_maps})
    write_new(
        args.output / "permutations.json",
        {
            "size": 24,
            "base_count": len(base_maps),
            "structured_count": len(structured_maps),
            "all_count": len(all_maps),
            "items": [
                {
                    "index": i,
                    "permutation": list(p),
                    "description": evidence,
                    "coordinate_or_slot_base": p in base_maps,
                }
                for i, (p, evidence) in enumerate(all_maps.items())
            ],
        },
    )
    write_new(
        args.output / "prepared.json",
        {
            "schema": "connectplay-label-transport-input-v1",
            "size": 24,
            "policies": policies,
            "blocks": blocks,
            "period": [8, 6],
            "weights": weights,
            "g0_occurrence_indices": [
                i for i, row in enumerate(blocks) if row["geometry_index"] == 0
            ],
            "g0_breakthrough_thresholds": [18, 26],
            "source_bindings": input_rows,
            "proofs_replayed_in_preparation": False,
            "source_safety_basis": (
                "Full original proofs preserved; exact already-replayed release "
                "identities bound above."
            ),
            "seconds": monotonic() - started,
        },
    )
    write_new(
        args.output / "summary.json",
        {
            "policies": len(policies),
            "blocks": len(blocks),
            "coordinate_maps": len(coordinate_maps),
            "congruent_aliases": len(aliases),
            "base_permutations": len(base_maps),
            "structured_permutations": len(structured_maps),
            "all_permutations": len(all_maps),
            "seconds": monotonic() - started,
            "files": {
                name: digest((args.output / name).read_bytes())
                for name in ("prepared.json", "permutations.json", "coordinate-maps.json")
            },
        },
    )
    print((args.output / "summary.json").read_text())


if __name__ == "__main__":
    main()
