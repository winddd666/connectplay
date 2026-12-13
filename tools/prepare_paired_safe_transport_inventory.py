"""Freeze proved source families and paired geometries for transport search."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.block_grouped import verify_defense
from connectplay.immutable_records import write_record
from connectplay.label_transport import semantic_sha256, target_family
from tools.screen_paired_safe_transport import (
    ROOT,
    load_high_families,
    load_paired_rows,
    real_lines,
    row_identity,
)

ADMITTED = ROOT / (
    "certificates/defense-label-transport-v1/derived-library-v1/"
    "admitted-run01/library.json.gz"
)
ADMITTED_SHA256 = "b8643d91be57f5b890c5a6e849db79cbd02036a21c35162ab7f68870ffc1eb34"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1 << 20):
            value.update(chunk)
    return value.hexdigest()


def dominates(stronger: tuple[int, ...], weaker: tuple[int, ...]) -> bool:
    """Universal target containment, preserved under a common permutation."""
    return all(any(left & right == left for left in stronger) for right in weaker)


def protected_basis(certificate: dict, size: int = 24) -> tuple[int, ...]:
    """Expose the exact targets protected by a component policy, recursively."""
    if "components" not in certificate:
        return target_family(size, certificate["targets"])
    targets = []
    for component in certificate["components"]:
        cells = component["cells"]
        for target in protected_basis(component["certificate"], len(cells)):
            targets.append(
                sum(1 << cells[index] for index in range(len(cells)) if target >> index & 1)
            )
    return target_family(size, targets)


def load_fresh_small_pool_sources(existing: set[tuple[int, ...]]) -> list[dict]:
    """Replay locally retained standalone pools absent from the admitted source set."""
    choices = {}
    for path in ROOT.glob("certificates/**/policy.json.gz"):
        if path.stat().st_size > 10_000_000:
            continue
        try:
            raw = path.read_bytes()
            pool = json.loads(gzip.decompress(raw))
        except (OSError, ValueError, gzip.BadGzipFile, json.JSONDecodeError):
            continue
        if pool.get("size") != 24 or not isinstance(pool.get("certificates"), list):
            continue
        for certificate_index, certificate in enumerate(pool["certificates"]):
            basis = protected_basis(certificate)
            if basis not in existing and basis not in choices:
                choices[basis] = (path, raw, certificate_index, certificate)
    sources = []
    for basis, (path, raw, certificate_index, certificate) in choices.items():
        states = verify_defense(24, certificate)
        sources.append(
            {
                "source_kind": "fresh-standalone-pool-replay",
                "source_id": f"standalone:{digest(path)}:{certificate_index}",
                "targets": list(basis),
                "declared_certificate_targets": list(target_family(24, certificate["targets"])),
                "basis_exposed_from_components": "components" in certificate,
                "certificate_semantic_sha256": semantic_sha256(certificate),
                "checked_states": certificate["checked_states"],
                "fresh_replayed_states": states,
                "pool_file": str(path.relative_to(ROOT)),
                "pool_sha256": hashlib.sha256(raw).hexdigest(),
                "pool_index": certificate_index,
            }
        )
    return sources


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output = args.output.resolve()
    if args.output.exists():
        parser.error("output must be new")
    args.output.mkdir(parents=True)

    raw = ADMITTED.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ADMITTED_SHA256:
        raise ValueError("admitted transport-aware library bytes changed")
    admitted = json.loads(gzip.decompress(raw))
    if (
        admitted.get("schema") != "connectplay-derived-safe-label-ability-library-v1"
        or admitted.get("verified") is not True
        or admitted.get("size") != 24
        or admitted.get("source_identity_failures_pending") != []
        or admitted.get("unadmitted_families") != []
        or admitted.get("source_full_proofs_replayed_here") is not False
        or len(admitted.get("source_certificates", {})) != 285
    ):
        raise ValueError("admitted source-family scope or proof basis differs")
    pool_bindings = {}
    for source in admitted["source_certificates"].values():
        pool = source["original_full_pool"]
        path = Path(pool["path"])
        if not path.is_file() or digest(path) != pool["sha256"]:
            raise ValueError("an admitted complete source-proof pool changed")
        pool_bindings[str(path.relative_to(ROOT))] = pool["sha256"]

    candidates = []
    for source_id, source in admitted["source_certificates"].items():
        targets = target_family(24, source["targets"])
        candidates.append(
            {
                "source_kind": "admitted-prior-full-replay",
                "source_id": source_id,
                "targets": targets,
                "certificate_semantic_sha256": source["certificate_semantic_sha256"],
                "checked_states": source["checked_states"],
                "prior_full_verification_basis": source["prior_full_verification_basis"],
                "pool_file": str(Path(source["original_full_pool"]["path"]).relative_to(ROOT)),
                "pool_sha256": source["original_full_pool"]["sha256"],
                "pool_index": source["pool_index"],
            }
        )
    for source in load_high_families():
        candidates.append(
            {
                "source_kind": "canonical-high-capacity-release",
                **{key: value for key, value in source.items() if key != "certificate"},
            }
        )
    existing = {tuple(source["targets"]) for source in candidates}
    candidates.extend(load_fresh_small_pool_sources(existing))

    exact = {}
    for source in candidates:
        key = tuple(source["targets"])
        if key not in exact:
            exact[key] = {"targets": key, "sources": []}
        exact[key]["sources"].append(
            {key: value for key, value in source.items() if key != "targets"}
        )
    families = list(exact.values())
    removed = {}
    for weaker_index, weaker in enumerate(families):
        for stronger_index, stronger in enumerate(families):
            if weaker_index == stronger_index:
                continue
            if dominates(stronger["targets"], weaker["targets"]) and (
                not dominates(weaker["targets"], stronger["targets"])
                or stronger_index < weaker_index
            ):
                removed[weaker_index] = stronger_index
                break
    retained = [
        {**family, "original_exact_family_index": index}
        for index, family in enumerate(families)
        if index not in removed
    ]
    retained.sort(
        key=lambda family: (
            -sum(mask.bit_count() == 2 for mask in family["targets"]),
            -sum(mask.bit_count() == 3 for mask in family["targets"]),
            -len(family["targets"]),
            family["targets"],
        )
    )
    for index, family in enumerate(retained):
        family["search_index"] = index
        family["targets"] = list(family["targets"])
        family["target_size_counts"] = dict(
            sorted(Counter(mask.bit_count() for mask in family["targets"]).items())
        )

    rows, screen_sources = load_paired_rows()
    ordered_rows = sorted(
        enumerate(rows),
        key=lambda item: (
            len(item[1]["skeleton"]["model_targets"]),
            item[1]["skeleton"]["target_variables"],
            -item[1]["geometry"]["unique_protectable_line_classes"],
            item[1]["shape_class"],
            item[0],
        ),
    )
    input_path = args.output / "search.input"
    with input_path.open("x") as stream:
        stream.write(f"PAIRED_SAFE_TRANSPORT_HEURISTIC_V1 24 {len(retained)} {len(rows)}\n")
        for family in retained:
            stream.write(
                f"{family['search_index']} {len(family['targets'])} "
                + " ".join(map(str, family["targets"]))
                + "\n"
            )
        for row_index, row in ordered_rows:
            lines = real_lines(row)
            stream.write(f"{row_index} {len(lines)}\n")
            for line in lines:
                stream.write(f"{len(line)} " + " ".join(map(str, line)) + "\n")

    inventory = {
        "schema": "connectplay-paired-safe-family-inventory-v1",
        "scope": (
            "285 admitted source proofs, seven canonical capacity-90-or-higher releases, "
            "and freshly replayed standalone proof pools under ten MB"
        ),
        "admitted_library": {
            "file": str(ADMITTED.relative_to(ROOT)),
            "sha256": ADMITTED_SHA256,
            "source_certificates": len(admitted["source_certificates"]),
            "transported_policy_images_not_repeated": len(admitted["policies"]),
            "verification_kind": admitted["verification_kind"],
            "source_full_proofs_replayed_here": admitted["source_full_proofs_replayed_here"],
            "prior_full_verification_bases": list(admitted["prior_full_verification_bases"]),
        },
        "complete_pool_bindings": pool_bindings,
        "candidate_source_rows": len(candidates),
        "exact_target_families": len(families),
        "identity_containment_dominated": len(removed),
        "retained_search_families": len(retained),
        "dominance_witnesses": [
            {"weaker_exact_index": weaker, "stronger_exact_index": stronger}
            for weaker, stronger in sorted(removed.items())
        ],
        "families": retained,
        "paired_screen_sources": screen_sources,
        "paired_skeleton_sat_rows": len(rows),
        "row_order": [row_identity(index, row) for index, row in ordered_rows],
        "search_input": {
            "file": str(input_path.relative_to(ROOT)),
            "sha256": digest(input_path),
            "bytes": input_path.stat().st_size,
        },
        "search_is_proposal_only": True,
        "a_positive_needs_full_source_replay_and_independent_96_line_check": True,
        "identity_dominance_is_preserved_by_every_common_24_label_permutation": True,
        "source_files": {
            str(Path(__file__).relative_to(ROOT)): digest(Path(__file__)),
            "tools/search_paired_safe_transport.cpp": digest(
                ROOT / "tools/search_paired_safe_transport.cpp"
            ),
        },
    }
    write_record(args.output / "inventory.json", inventory)
    print(
        json.dumps(
            {
                key: inventory[key]
                for key in (
                    "candidate_source_rows",
                    "exact_target_families",
                    "identity_containment_dominated",
                    "retained_search_families",
                    "paired_skeleton_sat_rows",
                    "search_input",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
