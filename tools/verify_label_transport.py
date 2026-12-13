"""Independently verify a transported policy using its full unchanged source proof."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling
from connectplay.label_transport import line_catalog, score, semantic_sha256, verify_transport


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--weight-witness", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = monotonic()
    paths = {}

    def read(path, expected=None):
        raw = path.read_bytes()
        sha = digest(raw)
        if expected is not None and sha != expected:
            raise ValueError("bound proof or physical input bytes differ")
        paths[path] = sha
        return raw

    record = json.loads(read(args.record))
    if record.get("schema") != "connectplay-physical-label-transport-v1":
        raise ValueError("unexpected physical transport schema")
    source_path = Path(record["source_policy_file"])
    release_path = Path(record["source_release_file"])
    pool = json.loads(gzip.decompress(read(source_path, record["source_policy_file_sha256"])))
    release = json.loads(read(release_path, record["source_release_sha256"]))
    if (
        pool["size"] != 24
        or len(pool["certificates"]) != 1
        or release["policy_file"]["sha256"] != record["source_policy_file_sha256"]
    ):
        raise ValueError("source release and full proof pool differ")
    source = pool["certificates"][0]
    if (
        semantic_sha256(source) != release["certificate_semantic_sha256"]
        or source["targets"] != release["targets"]
        or source["checked_states"] != release["certificate_checked_states"]
        or pool["source_result_sha256"] != release["source_result"]["sha256"]
        or pool["source_verification_sha256"] != release["source_verification"]["sha256"]
    ):
        raise ValueError("source complete proof identity differs from release")
    catalog = json.loads(read(args.catalog, record["catalog_sha256"]))
    actual_block = catalog["physical_occurrences"][record["occurrence_index"]]
    tiling = decode_tiling(actual_block["tiling"])
    tile = tuple(actual_block["tile"])
    cells = [list(tiling.unlocate(tile, i)) for i in range(24)]
    if (
        cells != actual_block["cells"]
        or cells != record["block"]["cells"]
        or actual_block["geometry_index"] != record["geometry_index"]
        or actual_block["kind"] != record["kind"]
        or any(
            tiling.locate(tuple(point)) != (tile, actual_block["kind"], i)
            for i, point in enumerate(cells)
        )
    ):
        raise ValueError("actual physical block or labels differ")
    witness = json.loads(read(args.weight_witness, record["weight_witness_sha256"]))
    rational = witness["result"]["certificate"]["weights"]
    if (
        any(row not in ([0, 1], [1, 1]) for row in rational)
        or [row[0] for row in rational] != record["weights"]
        or witness["period"] != record["period"]
    ):
        raise ValueError("complete periodic weight function differs")
    targets = record["transport"]["targets"]
    if targets != record["targets"]:
        raise ValueError("outer target family differs from transported proof")
    actual = score(cells, targets, record["period"], record["weights"])
    box_lines = {
        (x, y, direction)
        for x, y, direction, mask in line_catalog(cells)
        if any(target & mask == target for target in targets)
    }
    if (
        set(map(tuple, actual["protected_real_lines"])) != box_lines
        or actual != record["score"]
        or actual["capacity"] != record["capacity"]
        or actual["weighted_score"] != record["weighted_score"]
    ):
        raise ValueError("independent true-line geometry/score mismatch")
    replay_started = monotonic()
    proof = verify_transport(24, targets, record["transport"], source)
    replay_seconds = monotonic() - replay_started
    for path, sha in paths.items():
        if digest(path.read_bytes()) != sha:
            raise ValueError("bound input changed during complete verification")
    sources = (
        Path(__file__),
        Path(__file__).resolve().parents[1] / "src/connectplay/label_transport.py",
        Path(__file__).resolve().parents[1] / "src/connectplay/block_residual.py",
        Path(__file__).resolve().parents[1] / "src/connectplay/block_grouped.py",
    )
    result = {
        "verified": True,
        "full_source_proof_replayed": True,
        "proof": proof,
        "source_replay_seconds": replay_seconds,
        "record_sha256": paths[args.record],
        "targets": targets,
        "permutation": record["transport"]["permutation"],
        "geometry_index": record["geometry_index"],
        "kind": record["kind"],
        "capacity": actual["capacity"],
        "weighted_score": actual["weighted_score"],
        "exact_box_and_interval_line_sets_equal": True,
        "source_files": {str(path): digest(path.read_bytes()) for path in sources},
        "input_files": {str(path): sha for path, sha in paths.items()},
        "seconds": monotonic() - started,
        "full_global_defense_claimed": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
