"""Release proved target abilities with explicit source-proof transport evidence."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.label_transport import semantic_sha256, target_family

CASES = (
    ("p0-o000-m0002", "p0-o000", "finite-search-v2", "u0-89-kind0"),
    ("p0-o001-m0003", "p0-o001-m0003", "finite-search-v2", "u0-89-kind1"),
    ("p2-o000-m0002", "p2-o000-m0002", "finite-search-v2", "u0-90-kind0"),
    ("p2-o001-m0003", "p2-o001-m0003", "finite-search-v2", "u0-90-kind1"),
    ("p3-o000-m0002", "p3-o000-m0002", "finite-search-with91", "u0-91-kind0"),
    ("p3-o001-m0003", "p3-o001-m0003", "finite-search-with91", "u0-91-kind1"),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--count", type=int, choices=(4, 6), default=6)
    args = parser.parse_args()
    output = args.root / "releases"
    output.mkdir(exist_ok=True)
    rows = []
    for index, (name, verification_name, directory, label) in enumerate(CASES[: args.count]):
        path = args.root / directory / "transports" / (name + ".json")
        report_path = args.root / "verified" / (verification_name + ".json")
        raw, report_raw = path.read_bytes(), report_path.read_bytes()
        record, report = json.loads(raw), json.loads(report_raw)
        assert report["verified"] is True and report["full_source_proof_replayed"] is True
        assert report["record_sha256"] == digest(raw)
        assert report["targets"] == record["targets"] == record["transport"]["targets"]
        assert list(target_family(24, report["targets"])) == report["targets"]
        assert report["permutation"] == record["transport"]["permutation"]
        assert (
            report["proof"]["source_certificate_sha256"]
            == record["transport"]["source_certificate_sha256"]
        )
        for key in ("source_policy_file", "source_release_file"):
            source = Path(record[key])
            sha_key = (
                "source_policy_file_sha256"
                if key == "source_policy_file"
                else "source_release_sha256"
            )
            assert (
                digest(source.read_bytes()) == record[sha_key] == report["input_files"][str(source)]
            )
        release = {
            "schema": "connectplay-transported-safe-ability-release-v1",
            "size": 24,
            "targets": report["targets"],
            "targets_sha256": semantic_sha256(report["targets"]),
            "verification_kind": "full-source-replay+exact-label-bijection+physical-line-audit-v1",
            "source_verification": {
                "path": str(report_path.resolve()),
                "sha256": digest(report_raw),
                "full_report": report,
            },
            "transport_file": {
                "path": str(path.resolve()),
                "sha256": digest(raw),
                "bytes": len(raw),
            },
            "transport_record": record,
            "transport_record_canonical_sha256": semantic_sha256(record),
            "source_policy_file": {
                "path": record["source_policy_file"],
                "sha256": record["source_policy_file_sha256"],
            },
            "source_certificate_sha256": report["proof"]["source_certificate_sha256"],
            "source_certificate_replayed_states": report["proof"]["source_proof_replayed_states"],
            "permutation": report["permutation"],
            "capacity": report["capacity"],
            "weighted_score": report["weighted_score"],
            "geometry_index": report["geometry_index"],
            "kind": report["kind"],
            "ordinary_same_label_checker_format": False,
            "scope": (
                "Declared safe 24-cell target ability proved by exact transport of the full source "
                "strategy; physical score belongs to the bound g0 block and 58-line weights, "
                "not a global defense."
            ),
        }
        release_path = output / f"release-{index:02d}-{label}.json"
        encoded = (json.dumps(release, indent=2) + "\n").encode()
        if release_path.exists():
            assert release_path.read_bytes() == encoded
        else:
            with release_path.open("xb") as stream:
                stream.write(encoded)
        rows.append(
            {
                "recommended_order": index,
                "path": str(release_path),
                "sha256": digest(encoded),
                "bytes": len(encoded),
                "source": label,
                "weighted_score": report["weighted_score"],
                "capacity": report["capacity"],
                "fresh_full_source_replay": True,
                "transport_file_sha256": digest(raw),
                "full_verification_sha256": digest(report_raw),
            }
        )
    manifest = output / f"manifest-{args.count:02d}.json"
    with manifest.open("x") as stream:
        json.dump(
            {"verified": True, "releases": rows, "proof_format_distinction_explicit": True},
            stream,
            indent=2,
        )
        stream.write("\n")
    print(
        json.dumps(
            {"manifest": str(manifest), "sha256": digest(manifest.read_bytes()), "releases": rows}
        )
    )


if __name__ == "__main__":
    main()
