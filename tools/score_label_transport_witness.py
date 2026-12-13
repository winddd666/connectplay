"""Score finite, provenance-indexed label images on two actual g0 blocks."""

import argparse
import gzip
import hashlib
import json
from functools import cache
from pathlib import Path
from time import monotonic

from connectplay.label_transport import (
    line_catalog,
    map_targets,
    protected_lines,
    target_family,
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, row):
    with path.open("x") as stream:
        json.dump(row, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("witness", type=Path)
    parser.add_argument("witness_sha256")
    parser.add_argument("output", type=Path)
    parser.add_argument("--extra-release", type=Path, action="append", default=[])
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    started, bindings = monotonic(), {}
    project = Path(__file__).resolve().parents[1]

    def read(path, sha=None):
        raw = path.read_bytes()
        actual = digest(raw)
        if sha is not None and sha != actual:
            raise ValueError("source bytes changed")
        bindings[str(path.resolve())] = actual
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    witness = read(args.witness, args.witness_sha256)
    weights = witness["result"]["certificate"]["weights"]
    if any(den != 1 or num not in (0, 1) for num, den in weights):
        raise ValueError("this finite score command requires binary rational weights")
    weights = [num for num, _ in weights]
    width, height = witness["period"]
    if len(weights) != width * height * 4 or witness["geometry_index"] != 0:
        raise ValueError("expected the complete g0 period")
    catalog = read(
        project / "certificates/defense-policy-capacity-v1/capacity-target-universes.json",
        "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245",
    )
    blocks = [r for r in catalog["physical_occurrences"] if r["geometry_index"] == 0]
    if [r["kind"] for r in blocks] != [0, 1] or any(
        r["tiling"] != witness["tiling"] for r in blocks
    ):
        raise ValueError("weight and physical g0 labels disagree")
    index = read(
        project
        / "certificates/defense-label-transport-v1/finite-index/transported-policy-targets.json.gz",
        "33fa5dfb82aba982048c286297af54afb1d255b1ddadc7a7f46ae16c963e6ad4",
    )
    old = read(
        project / "certificates/defense-policy-capacity-v1/downloaded/policy-targets.json",
        "77ec8deb1bb2712fee6536155ae7ab95494b0002258a0588f82d09df16b852cf",
    )
    families = {}

    def add(targets, alias):
        key = target_family(24, targets)
        if key not in families:
            families[key] = {"index": len(families), "targets": list(key), "aliases": []}
        families[key]["aliases"].append(alias)

    for row in index["policies"]:
        for alias in row["aliases"]:
            add(row["targets"], {"source": "finite-index", **alias})
    base = [p for p in index["permutations"] if p["coordinate_or_slot_base"]]
    for i, row in enumerate(old["policies"]):
        for item in base:
            add(
                map_targets(24, row["targets"], item["permutation"]),
                {
                    "source": "old-280",
                    "source_policy_index": i,
                    "permutation_index": item["index"],
                },
            )
    extra = []
    for path in args.extra_release:
        release = read(path)
        check = release["source_verification"]["full_report"]
        if check.get("verified") is not True or check.get("status") != "safe":
            raise ValueError("additional scalar release has no completed safe replay")
        number = len(extra)
        extra.append(
            {
                "path": str(path.resolve()),
                "sha256": bindings[str(path.resolve())],
                "targets": release["targets"],
                "source_certificate_sha256": release["certificate_semantic_sha256"],
            }
        )
        for item in index["permutations"]:
            add(
                map_targets(24, release["targets"], item["permutation"]),
                {
                    "source": "extra-release",
                    "source_policy_index": number,
                    "permutation_index": item["index"],
                },
            )
    actual_catalogs = [line_catalog(b["cells"]) for b in blocks]
    weight_masks = [
        sum(
            1 << i
            for i, (x, y, d, _) in enumerate(rows)
            if weights[4 * ((y % height) * width + x % width) + d]
        )
        for rows in actual_catalogs
    ]

    @cache
    def target_signature(kind, target):
        rows = actual_catalogs[kind]
        signature = sum(1 << i for i, (_, _, _, m) in enumerate(rows) if m & target == target)
        actual = {row[:3] for i, row in enumerate(rows) if signature >> i & 1}
        if actual != protected_lines(blocks[kind]["cells"], [target]):
            raise ValueError("interval and independent physical box disagree")
        return signature

    best = [{}, {}]
    for row in families.values():
        row["scores"] = []
        for kind in (0, 1):
            signature = 0
            for t in row["targets"]:
                signature |= target_signature(kind, t)
            value = {
                "capacity": signature.bit_count(),
                "weighted": (signature & weight_masks[kind]).bit_count(),
            }
            row["scores"].append(value)
            for source in {alias["source"] for alias in row["aliases"]}:
                previous = best[kind].get(source)
                key = value["weighted"], value["capacity"]
                if previous is None or key > (previous["weighted"], previous["capacity"]):
                    best[kind][source] = {
                        **value,
                        "family_index": row["index"],
                        "targets": row["targets"],
                        "aliases": row["aliases"],
                    }
    for path, sha in bindings.items():
        if digest(Path(path).read_bytes()) != sha:
            raise ValueError("source changed while scoring")
    output = {
        "schema": "connectplay-finite-transport-physical-scores-v1",
        "size": 24,
        "input_files": bindings,
        "extra_releases": extra,
        "permutations": index["permutations"],
        "period": [width, height],
        "weights": weights,
        "blocks": blocks,
        "policies": list(families.values()),
        "source_proof_admission_pending_separate_identity_audit": True,
        "physical_interval_and_box_agree_for_every_target": True,
        "best_by_source_and_kind": best,
        "seconds": monotonic() - started,
    }
    path = args.output / "scores.json.gz"
    with path.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as stream:
        stream.write((json.dumps(output, separators=(",", ":")) + "\n").encode())
    summary = {
        "policies": len(families),
        "best": best,
        "seconds": output["seconds"],
        "scores_sha256": digest(path.read_bytes()),
        "source_file_sha256": digest(Path(__file__).read_bytes()),
    }
    write_new(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
