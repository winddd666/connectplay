"""Create a new physical transport, or release its completed full verification."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from connectplay.declared_policy_release import check_release_binding, linked_release_sources
from connectplay.label_transport import make_transport, score, semantic_sha256


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, row):
    with path.open("x") as stream:
        json.dump(row, stream, indent=2)
        stream.write("\n")


def prepare(args):
    release_path = args.source_release.resolve()
    release_raw = release_path.read_bytes()
    release = json.loads(release_raw)
    check_release_binding(release)
    pool_path = release_path.parent / "policy.json.gz"
    pool_raw = pool_path.read_bytes()
    if digest(pool_raw) != release["policy_file"]["sha256"]:
        raise ValueError("source pool identity differs")
    pool = json.loads(gzip.decompress(pool_raw))
    source = pool["certificates"][0]
    if (
        len(pool["certificates"]) != 1
        or semantic_sha256(source) != release["certificate_semantic_sha256"]
        or source["targets"] != release["targets"]
    ):
        raise ValueError("source certificate differs from its completed release")
    permutations = json.loads(args.permutations.read_bytes())["items"]
    item = permutations[args.permutation]
    if item["index"] != args.permutation:
        raise ValueError("permutation index differs")
    transport = make_transport(24, source, item["permutation"])
    catalog_raw, witness_raw = args.catalog.read_bytes(), args.witness.read_bytes()
    block = json.loads(catalog_raw)["physical_occurrences"][args.occurrence]
    witness = json.loads(witness_raw)
    rational = witness["result"]["certificate"]["weights"]
    if block["tiling"] != witness["tiling"] or any(row not in ([0, 1], [1, 1]) for row in rational):
        raise ValueError("weight witness differs from this physical block")
    weights = [num for num, _ in rational]
    actual = score(block["cells"], transport["targets"], witness["period"], weights)
    write_new(
        args.output,
        {
            "schema": "connectplay-physical-label-transport-v1",
            "transport": transport,
            "source_policy_file": str(pool_path),
            "source_policy_file_sha256": digest(pool_raw),
            "source_release_file": str(release_path),
            "source_release_sha256": digest(release_raw),
            "source_proof_preserved": True,
            "source_proof_replayed_for_this_record": False,
            "source_safety_basis": (
                "Previously completed original full proof replay; fresh transport verification "
                "follows separately."
            ),
            "permutation_description": item["description"],
            "score": actual,
            "block": block,
            "period": witness["period"],
            "weights": weights,
            "targets": transport["targets"],
            "capacity": actual["capacity"],
            "weighted_score": actual["weighted_score"],
            "geometry_index": block["geometry_index"],
            "kind": block["kind"],
            "occurrence_index": args.occurrence,
            "permutation_index": args.permutation,
            "catalog_sha256": digest(catalog_raw),
            "weight_witness_sha256": digest(witness_raw),
            "permutations_file_sha256": digest(args.permutations.read_bytes()),
            "materializer_source_sha256": digest(Path(__file__).read_bytes()),
            "full_global_defense_claimed": False,
        },
    )


def release(args):
    record_raw, report_raw = args.record.read_bytes(), args.report.read_bytes()
    record, report = json.loads(record_raw), json.loads(report_raw)
    row = {
        "schema": "connectplay-transported-safe-ability-release-v1",
        "size": 24,
        "targets": record["targets"],
        "targets_sha256": semantic_sha256(record["targets"]),
        "verification_kind": "full-source-replay+exact-label-bijection+physical-line-audit-v1",
        "source_verification": {
            "path": str(args.report.resolve()),
            "sha256": digest(report_raw),
            "full_report": report,
        },
        "transport_file": {
            "path": str(args.record.resolve()),
            "sha256": digest(record_raw),
            "bytes": len(record_raw),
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
            "A complete safe local target family transported by a label bijection; physical "
            "scores refer only to the exactly bound block and periodic weights."
        ),
    }
    linked = {
        name: Path(source["path"]).read_bytes()
        for name, source in linked_release_sources(row).items()
    }
    check_release_binding(row, linked, json.loads(args.catalog.read_bytes()))
    if (
        digest(Path(record["source_policy_file"]).read_bytes())
        != record["source_policy_file_sha256"]
    ):
        raise ValueError("original full proof changed before release")
    write_new(args.output, row)
    print(
        json.dumps(
            {
                "path": str(args.output),
                "sha256": digest(args.output.read_bytes()),
                "weighted_score": row["weighted_score"],
                "capacity": row["capacity"],
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("prepare")
    create.add_argument("source_release", type=Path)
    create.add_argument("--permutations", type=Path, required=True)
    create.add_argument("--permutation", type=int, required=True)
    create.add_argument("--occurrence", type=int, required=True)
    create.add_argument("--witness", type=Path, required=True)
    finalize = commands.add_parser("release")
    finalize.add_argument("record", type=Path)
    finalize.add_argument("report", type=Path)
    for command in (create, finalize):
        command.add_argument("--catalog", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    (prepare if args.command == "prepare" else release)(args)


if __name__ == "__main__":
    main()
