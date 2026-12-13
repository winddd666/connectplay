"""Project a transported defense to complete actual seven-line intersections."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

from audit_label_column_generation import bbox

from connectplay.block_grouped import decode_tiling, verify_defense
from connectplay.block_proof_cache import LOCAL_PROOF_CACHE
from connectplay.label_transport import protected_lines, semantic_sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pool", type=Path)
    parser.add_argument("verification", type=Path)
    parser.add_argument("bound", type=Path)
    parser.add_argument("kind", type=int, choices=(0, 1))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bindings = {}

    def read(path, expected=None):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("frozen source bytes differ")
        bindings[str(path.resolve())] = digest
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    def write(path, value):
        raw = (json.dumps(value, indent=2) + "\n").encode()
        with path.open("xb") as stream:
            stream.write(gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw)

    prior = read(args.verification)
    original = read(args.pool, prior["policy_file_sha256"])
    bound = read(args.bound)
    if (
        original["size"] != 24
        or len(original["certificates"]) != 1
        or prior["existing_component_checker_called"] is not True
        or prior["component_checker_states"] != 123630
    ):
        raise ValueError("one fully replayed 24-cell component transport required")
    source = original["certificates"][0]
    if (
        semantic_sha256(source) != prior["certificate_semantic_sha256"]
        or len(source["components"]) != 1
        or sorted(source["components"][0]["cells"]) != list(range(24))
        or source["targets"] != prior["transport_report"]["targets"]
    ):
        raise ValueError("unchanged complete source and explicit label bijection required")
    tiling = decode_tiling(bound["tiling"])
    cells = [tiling.unlocate((0, 0, args.kind), i) for i in range(24)]
    all_lines = bbox(cells)
    selected = [row for row in all_lines if any(t & row[3] == t for t in source["targets"])]
    top = sorted({row[3] for row in selected}, key=lambda t: (t.bit_count(), t))
    containment = {str(t): min(p for p in source["targets"] if p & t == p) for t in top}
    actual_universe = {row[3] for row in all_lines}
    original_lines = {row[:3] for row in selected}
    new_lines = {row[:3] for row in all_lines if any(t & row[3] == t for t in top)}
    if (
        not top
        or not set(top) <= actual_universe
        or original_lines != new_lines
        or new_lines != set(protected_lines(cells, top))
    ):
        raise ValueError("complete actual intersections changed the physical line union")
    minimal = [t for t in top if not any(p != t and p & t == p for p in top)]
    if set(protected_lines(cells, minimal)) != new_lines:
        raise ValueError("minimal actual-intersection subfamily changes coverage")
    certificate = {
        "targets": top,
        "components": source["components"],
        "checked_states": source["checked_states"],
    }
    width, height = bound["period"]
    weights = bound["pricing"]["integer_weights"]
    score = sum(weights[4 * ((y % height) * width + x % width) + d] for x, y, d in new_lines)
    threshold = bound["pricing"]["strict_integer_thresholds"][args.kind]
    if score < threshold:
        raise ValueError("this actual-intersection projection is not a positive pricing example")
    before = LOCAL_PROOF_CACHE.stats
    started = monotonic()
    checked = verify_defense(24, certificate)
    seconds = monotonic() - started
    if checked != source["checked_states"]:
        raise ValueError("projected component full replay count differs")
    pool = {
        "schema": "local-defense-pool-v1",
        "size": 24,
        "certificates": [certificate],
        "actual_intersection_projection_binding": bindings,
    }
    write(args.output / "policy.json.gz", pool)
    report = {
        "verified": True,
        "verification_kind": "full-component-proof-replay+actual-intersection-projection-v1",
        "geometry_index": bound["geometry_index"],
        "kind": args.kind,
        "targets": top,
        "canonical_minimal_actual_targets": minimal,
        "original_transport_targets": source["targets"],
        "complete_actual_intersection_universe": sorted(actual_universe),
        "each_top_target_contains_original_transport_target": containment,
        "actual_source_lines": [
            {"line": list(row[:3]), "intersection_mask": row[3]} for row in selected
        ],
        "protected_real_lines": [list(line) for line in sorted(new_lines)],
        "raw": len(new_lines),
        "score": score,
        "scale": bound["pricing"]["weight_scale"],
        "threshold": threshold,
        "threshold_reached": True,
        "component_checker_states": checked,
        "component_checker_seconds": seconds,
        "proof_cache_before": before,
        "proof_cache_after": LOCAL_PROOF_CACHE.stats,
        "complete_original_child_preserved_exactly": True,
        "candidate_targets_all_in_actual_intersection_universe": True,
        "certificate_semantic_sha256": semantic_sha256(certificate),
        "policy_file_sha256": hashlib.sha256(
            (args.output / "policy.json.gz").read_bytes()
        ).hexdigest(),
        "input_files": bindings,
        "full_game_solve_performed": False,
        "frozen11020_inputs_modified": False,
        "projector_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    for path, expected in bindings.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("source changed during actual-intersection replay")
    write(args.output / "verification.json", report)
    print(
        json.dumps(
            {
                "output": str(args.output),
                "targets": len(top),
                "minimal_targets": len(minimal),
                "score": score,
                "raw": len(new_lines),
                "states": checked,
                "seconds": seconds,
                "pool_sha256": report["policy_file_sha256"],
                "verification_sha256": hashlib.sha256(
                    (args.output / "verification.json").read_bytes()
                ).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
