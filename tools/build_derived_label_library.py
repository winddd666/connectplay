"""Admit transported abilities from unchanged, previously fully verified pools.

No local game is re-solved or replayed here. Complete original proof bytes,
per-certificate semantic identities, original full replay reports, exact
bijective target images, and actual physical containment are checked separately.
Unmatched origins remain pending and cannot justify an admitted column.
"""

import argparse
import gzip
import hashlib
import json
import tarfile
from functools import cache
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling
from connectplay.declared_policy_release import check_release_binding
from connectplay.label_transport import (
    inverse,
    line_catalog,
    map_targets,
    protected_lines,
    semantic_sha256,
    target_family,
)
from connectplay.proof_pool_identity import (
    containment_frontier,
    match_certificate_identity,
    match_completed_replay,
)

OLD_SHA = "2c72f650880925846d415e6f9637b872cb124e8c13792fc80e562e208c4cb166"
STRONG_SHA = "127af9c6a1567436ece7e7259e056bc38605d6e2a147ad1911555d261d056686"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, row, *, compressed=False):
    if compressed:
        with path.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as stream:
            stream.write((json.dumps(row, separators=(",", ":")) + "\n").encode())
    else:
        with path.open("x") as stream:
            json.dump(row, stream, indent=2)
            stream.write("\n")


class Binder:
    def __init__(self):
        self.files = {}

    def bind(self, path, expected=None):
        path = Path(path).resolve()
        actual = digest(path)
        if expected is not None and expected != actual:
            raise ValueError("bound original bytes differ: " + str(path))
        self.files[str(path)] = actual
        return actual

    def read(self, path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if expected is not None and expected != actual:
            raise ValueError("bound small source differs: " + str(path))
        self.files[str(path)] = actual
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    def verify_unchanged(self):
        for path, sha in self.files.items():
            if digest(Path(path)) != sha:
                raise ValueError("an input changed during derived admission: " + path)


def pool_identities(binder, path, pool_sha, count):
    result = binder.read(path)
    if (
        result.get("complete") is not True
        or result["pool_sha256"] != pool_sha
        or len(result["certificates"]) != count
    ):
        raise ValueError("identity scan is incomplete or belongs to another original pool")
    binder.bind(result["pool_file"], pool_sha)
    identities = []
    for i, reference in enumerate(result["certificates"]):
        identity = binder.read(reference["path"], reference["sha256"])
        match_certificate_identity(identity, pool_sha, i, identity["targets"])
        identities.append(identity)
    return result, identities


def verify_frozen_archive_member(binder, archive_path, manifest, name, expected=None):
    binder.bind(archive_path)
    with tarfile.open(archive_path) as archive:
        raw = archive.extractfile(name).read()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != manifest["files"][name]["sha256"] or expected not in (None, actual):
        raise ValueError("prior full verifier source differs from its frozen manifest")
    return {"archive": str(archive_path.resolve()), "member": name, "sha256": actual}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path)
    parser.add_argument("scores_sha256")
    parser.add_argument("--old-identities", type=Path, required=True)
    parser.add_argument("--strengthened-identities", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    started, binder = monotonic(), Binder()
    project = Path(__file__).resolve().parents[1]
    art = project / "certificates"
    scores = binder.read(args.scores, args.scores_sha256)
    old = binder.read(
        art / "defense-policy-capacity-v1/downloaded/policy-targets.json",
        "77ec8deb1bb2712fee6536155ae7ab95494b0002258a0588f82d09df16b852cf",
    )
    finite = binder.read(
        art / "defense-label-transport-v1/finite-index/transported-policy-targets.json.gz",
        "33fa5dfb82aba982048c286297af54afb1d255b1ddadc7a7f46ae16c963e6ad4",
    )
    if scores["permutations"] != finite["permutations"]:
        raise ValueError("scored and source-indexed permutations differ")
    sources, pending, bases, alias_sources = {}, [], {}, {}

    def remember(name, identity, basis, **extra):
        value = {
            "source_id": name,
            "size": 24,
            "targets": identity["targets"],
            "certificate_semantic_sha256": identity["certificate_semantic_sha256"],
            "original_full_pool": {
                "path": identity["ordinary_full_proof_retained_in"],
                "sha256": identity["ordinary_full_pool_sha256"],
            },
            "pool_index": identity["pool_index"],
            "checked_states": identity["checked_states"],
            "prior_full_verification_basis": basis,
            **extra,
        }
        if name in sources and sources[name] != value:
            raise ValueError("same source identifier has different complete proof identity")
        sources[name] = value
        return name

    old_ready, strong_ready = {}, {}
    try:
        _old_scan, old_identities = pool_identities(binder, args.old_identities, OLD_SHA, 163)
        base = art / "defense-policy-cuda-partial30-verify-v1"
        report_path = base / "downloaded/independent-verification.json"
        previous = binder.read(
            report_path, "5a4cebbdc0768380613fc25a275934ca502e262cb14ed2c41a454b0491c522fe"
        )
        lifecycle = binder.read(base / "downloaded/exit.json")
        if (
            previous.get("verified") is not True
            or previous["library_sha256"] != OLD_SHA
            or (lifecycle.get("successful") is not True or lifecycle["remaining_members"] != 0)
        ):
            raise ValueError("old full-pool replay has not completed")
        manifest = binder.read(base / "downloaded/source-manifest.json")
        verifier = verify_frozen_archive_member(
            binder,
            base / "source.tar.gz",
            manifest,
            "tools/search_policy_recombine.py",
            "f5a7e7c8c4dd393be444cb02f61806eecd9a82288a697ffd7b9b5edc83f9a113",
        )
        bases["old-pool-full-replay"] = {
            "verification_kind": "previous-full-pool-replay",
            "full_report": previous,
            "report_path": str(report_path.resolve()),
            "report_sha256": binder.files[str(report_path.resolve())],
            "pool_sha256": OLD_SHA,
            "certificate_count": 163,
            "frozen_verifier": verifier,
            "scope_audit": (
                "The frozen verify_run loops over every library certificate and calls "
                "verify_defense before checking the 30 physical result cases. The incomplete "
                "192-case geometry campaign does not limit this full-pool proof replay."
            ),
            "identity_scan": {
                "path": str(args.old_identities.resolve()),
                "sha256": binder.files[str(args.old_identities.resolve())],
            },
        }
        for i, identity in enumerate(old_identities):
            old_ready[i] = remember(f"old-pool:{i:04d}", identity, "old-pool-full-replay")
    except (ValueError, KeyError, OSError) as error:
        pending.append({"source_group": "old-pool", "reason": str(error)})

    try:
        strong_scan, strong_identities = pool_identities(
            binder, args.strengthened_identities, STRONG_SHA, 117
        )
        base = art / "defense-target-export-v1"
        down = base / "downloaded"
        manifest = binder.read(down / "artifact-manifest.json")
        export = binder.read(
            down / "export-result.json",
            "776007bf9eb63a882a2343261b4c9f93672c8d5406fee69cc7f508f76121220f",
        )
        index = binder.read(
            down / "policy-index.json",
            "870bf689307311e57b61062e564da878f7aecad3221f054bde622c999627dbd4",
        )
        snapshot = binder.read(
            down / "answer-snapshot.json", manifest["files"]["answer-snapshot.json"]["sha256"]
        )
        source_manifest = binder.read(down / "source-manifest.json")
        source_post = binder.read(base / "post-run-source-verification.json")
        if (
            source_post.get("verified") is not True
            or source_post["source_manifest_sha256"]
            != binder.files[str((down / "source-manifest.json").resolve())]
            or source_post["files"] != source_manifest["files"]
        ):
            raise ValueError("strengthening export source integrity audit differs")
        verifier = verify_frozen_archive_member(
            binder, base / "source.tar.gz", source_manifest, "tools/export_target_strengthening.py"
        )
        lifecycle = binder.read(down / "exit.json")
        if (
            export.get("verified") is not True
            or export.get("all_safe_sources_replayed") is not True
            or (
                export["libraries"]["defense-pool-maximal.json.gz"]["sha256"] != STRONG_SHA
                or lifecycle.get("successful") is not True
                or lifecycle["remaining_members"] != 0
            )
        ):
            raise ValueError("strengthening full export was not completely verified")
        meta = strong_scan["pool_metadata"]
        retained = index["retained_policy_indices"]
        if (
            meta["sources"] != index["sources"]
            or meta["policy_indices_in_full_library"] != retained
            or (
                meta["policy_sources"] != [index["policies"][i]["source_indices"] for i in retained]
                or meta["answer_snapshot_sha256"]
                != manifest["files"]["answer-snapshot.json"]["sha256"]
            )
        ):
            raise ValueError(
                "complete strengthened proof pool provenance differs from its full replay index"
            )
        snap = {r["candidate_id"]: r for r in snapshot["answers"]}
        checked_sources = {}
        for source_index, report in enumerate(index["sources"]):
            name = f"replays/{report['candidate_id']}.json"
            raw_report = binder.read(down / name, manifest["files"][name]["sha256"])
            original = snap[report["candidate_id"]]
            if (
                raw_report != report
                or report.get("verified") is not True
                or (
                    report.get("status") != "independently_replayed_safe"
                    or original["status"] != "safe"
                    or any(
                        original[k] != report[k]
                        for k in ("path", "sha256", "bytes", "seed", "matrix_sha256")
                    )
                )
            ):
                raise ValueError(
                    "full original answer snapshot and independent replay report differ"
                )
            checked_sources[source_index] = {
                "path": str((down / name).resolve()),
                "sha256": manifest["files"][name]["sha256"],
                "original_answer_path": report["path"],
                "original_answer_sha256": report["sha256"],
            }
        bases["strengthening-full-export"] = {
            "verification_kind": "previous-full-source-replays-and-hash-bound-streamed-export",
            "export_result_path": str((down / "export-result.json").resolve()),
            "export_result_sha256": binder.files[str((down / "export-result.json").resolve())],
            "policy_index_path": str((down / "policy-index.json").resolve()),
            "policy_index_sha256": binder.files[str((down / "policy-index.json").resolve())],
            "original_full_replay_reports": checked_sources,
            "complete_safe_source_count": len(checked_sources),
            "pool_sha256": STRONG_SHA,
            "certificate_count": 117,
            "frozen_exporter": verifier,
            "scope_audit": (
                "The frozen exporter checks every original answer hash before complete proof "
                "replay, checks its hash again, then checks the same answer hash before "
                "serializing its exact representative certificate into this hash-bound pool."
            ),
            "identity_scan": {
                "path": str(args.strengthened_identities.resolve()),
                "sha256": binder.files[str(args.strengthened_identities.resolve())],
            },
        }
        for pool_index, full_index in enumerate(retained):
            try:
                policy = index["policies"][full_index]
                identity = strong_identities[pool_index]
                match_certificate_identity(
                    identity, STRONG_SHA, pool_index, policy["target_identity"]
                )
                representative = policy["representative_source"]
                match_completed_replay(identity, index["sources"][representative])
                for other in policy["source_indices"]:
                    if target_family(24, index["sources"][other]["targets"]) != tuple(
                        identity["targets"]
                    ):
                        raise ValueError("equivalent source replay has another target family")
                strong_ready[pool_index] = remember(
                    f"strengthened-pool:{pool_index:04d}",
                    identity,
                    "strengthening-full-export",
                    full_library_index=full_index,
                    representative_source_index=representative,
                    representative_full_replay=checked_sources[representative],
                    equivalent_full_replay_source_indices=policy["source_indices"],
                )
            except (ValueError, KeyError, OSError) as error:
                pending.append(
                    {
                        "source_group": "strengthened-pool",
                        "pool_index": pool_index,
                        "reason": str(error),
                    }
                )
    except (ValueError, KeyError, OSError) as error:
        pending.append({"source_group": "strengthened-pool", "reason": str(error)})

    for i, row in enumerate(old["policies"]):
        admitted = []
        for origin in row["sources"]:
            if "old_library_policy_index" in origin:
                name = old_ready.get(origin["old_library_policy_index"])
                sha = OLD_SHA
            else:
                name = strong_ready.get(origin["maximal_library_policy_index"])
                sha = STRONG_SHA
            if (
                name is not None
                and origin["library_sha256"] == sha
                and target_family(24, row["targets"]) == tuple(sources[name]["targets"])
            ):
                admitted.append(name)
        alias_sources[("old-280", i)] = admitted
        if not admitted:
            pending.append(
                {
                    "source_group": "old-280-scalar",
                    "source_policy_index": i,
                    "reason": "no exact admitted original pool member",
                }
            )

    report_paths = [
        art
        / "defense-local-capacity-v2/deployment-amax77/terminal-evidence"
        / "results/universe-000/verification.json",
        art
        / "defense-local-capacity-v2/deployment-amax77/terminal-evidence"
        / "results/universe-002/verification.json",
        art
        / "defense-local-capacity90-v2/deployment-amax77/terminal-evidence"
        / "result/verification.json",
        art
        / "defense-local-capacity91-v1/deployment-amax77/terminal-evidence"
        / "result/verification.json",
        art
        / "defense-local-capacity92-v1/deployment-amax77/terminal-evidence"
        / "result/verification.json",
    ]
    reports_by_sha = {digest(path): path for path in report_paths if path.exists()}
    prepared = Path(finite["prepared_path"])
    release_inputs = [
        (
            "finite-index",
            row["policy_index"],
            prepared / row["source_release_file"],
            row["source_release_sha256"],
            prepared / row["source_policy_file"],
            row["targets"],
        )
        for row in finite["source_policies"]
    ]
    release_inputs += [
        (
            "extra-release",
            i,
            Path(row["path"]),
            row["sha256"],
            Path(row["path"]).parent / "policy.json.gz",
            row["targets"],
        )
        for i, row in enumerate(scores["extra_releases"])
    ]
    for group, index, release_path, release_sha, pool_path, expected_targets in release_inputs:
        try:
            release = binder.read(release_path, release_sha)
            check_release_binding(release)
            report_sha = release["source_verification"]["sha256"]
            report_path = reports_by_sha[report_sha]
            report = binder.read(report_path, report_sha)
            if report != release["source_verification"]["full_report"]:
                raise ValueError("released full report differs from its original file")
            pool = binder.read(pool_path, release["policy_file"]["sha256"])
            if pool["size"] != 24 or len(pool["certificates"]) != 1:
                raise ValueError("ordinary release contains another complete proof pool")
            cert = pool["certificates"][0]
            if (
                cert["targets"] != release["targets"]
                or target_family(24, expected_targets) != target_family(24, cert["targets"])
                or semantic_sha256(cert) != release["certificate_semantic_sha256"]
                or (
                    cert["checked_states"] != release["certificate_checked_states"]
                    or report["defense_states"] != cert["checked_states"]
                    or pool["source_result_sha256"] != report["result_sha256"]
                    or pool["source_verification_sha256"] != report_sha
                )
            ):
                raise ValueError("ordinary complete proof or replay semantic identity differs")
            basis_id = "ordinary-release:" + release_sha
            bases[basis_id] = {
                "verification_kind": "previous-complete-local-game-proof-replay",
                "release_path": str(release_path.resolve()),
                "release_sha256": release_sha,
                "original_full_report_path": str(report_path.resolve()),
                "original_full_report_sha256": report_sha,
                "full_report": report,
            }
            identity = {
                "targets": list(target_family(24, cert["targets"])),
                "pool_index": 0,
                "certificate_semantic_sha256": release["certificate_semantic_sha256"],
                "ordinary_full_proof_retained_in": str(pool_path.resolve()),
                "ordinary_full_pool_sha256": release["policy_file"]["sha256"],
                "checked_states": cert["checked_states"],
            }
            alias_sources[(group, index)] = [remember(basis_id, identity, basis_id)]
            del pool, cert
        except (ValueError, KeyError, OSError) as error:
            alias_sources[(group, index)] = []
            pending.append(
                {"source_group": group, "source_policy_index": index, "reason": str(error)}
            )

    admitted, pending_families = [], []
    for row in scores["policies"]:
        aliases = []
        for alias in row["aliases"]:
            item = scores["permutations"][alias["permutation_index"]]
            if item["index"] != alias["permutation_index"]:
                raise ValueError("label map index differs")
            for source_id in alias_sources.get((alias["source"], alias["source_policy_index"]), []):
                source = sources[source_id]
                image = map_targets(24, source["targets"], item["permutation"])
                if list(image) != row["targets"] or map_targets(
                    24, image, inverse(item["permutation"])
                ) != tuple(source["targets"]):
                    raise ValueError("exact forward or inverse label image differs")
                aliases.append({"source_id": source_id, "permutation_index": item["index"]})
        if aliases:
            admitted.append(
                {
                    "index": len(admitted),
                    "score_index": row["index"],
                    "targets": row["targets"],
                    "targets_sha256": semantic_sha256(row["targets"]),
                    "source_transports": aliases,
                }
            )
        else:
            pending_families.append(row)

    catalog = binder.read(
        art / "defense-policy-capacity-v1/capacity-target-universes.json",
        "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245",
    )
    blocks = [r for r in catalog["physical_occurrences"] if r["geometry_index"] == 0]
    if blocks != scores["blocks"] or [r["kind"] for r in blocks] != [0, 1]:
        raise ValueError("score occurrence differs from actual g0 block")
    for block in blocks:
        tiling, tile = decode_tiling(block["tiling"]), tuple(block["tile"])
        if [list(tiling.unlocate(tile, i)) for i in range(24)] != block["cells"] or any(
            tiling.locate(tuple(p)) != (tile, block["kind"], i)
            for i, p in enumerate(block["cells"])
        ):
            raise ValueError("physical label map differs from the actual complete tiling")
    real_catalogs = [line_catalog(block["cells"]) for block in blocks]

    @cache
    def target_signature(kind, target):
        rows = real_catalogs[kind]
        signature = sum(1 << i for i, (_, _, _, mask) in enumerate(rows) if target & mask == target)
        if {row[:3] for i, row in enumerate(rows) if signature >> i & 1} != protected_lines(
            blocks[kind]["cells"], [target]
        ):
            raise ValueError("independent physical interval and box disagree")
        return signature

    signatures = [[], []]
    for row in admitted:
        row["true_line_signatures"] = []
        for kind in (0, 1):
            signature = 0
            for target in row["targets"]:
                signature |= target_signature(kind, target)
            signatures[kind].append(signature)
            row["true_line_signatures"].append(hex(signature))
    frontiers = []
    for kind in (0, 1):
        retained, witnesses = containment_frontier(signatures[kind])
        for witness in witnesses:
            weak = signatures[kind][witness["removed_policy_index"]]
            strong = signatures[kind][witness["retained_policy_index"]]
            if weak & strong != weak:
                raise ValueError("removed ability has no actual retained containment witness")
        frontier = {
            "kind": kind,
            "geometry_index": 0,
            "cells": blocks[kind]["cells"],
            "true_line_catalog": [list(row[:3]) for row in real_catalogs[kind]],
            "retained_policy_indices": retained,
            "removal_witnesses": witnesses,
            "ordinary_same_label_checker_format": False,
            "scope": (
                "These containment witnesses apply to distinct real seven-line starts on this "
                "one fixed physical block. They cannot prune policies on other geometries."
            ),
            "all_source_policies_retained_in_full_library": True,
        }
        path = args.output / f"frontier-kind-{kind}.json.gz"
        write_new(path, frontier, compressed=True)
        frontiers.append(
            {
                "kind": kind,
                "retained": len(retained),
                "removed": len(witnesses),
                "path": str(path.resolve()),
                "sha256": digest(path),
            }
        )
    binder.verify_unchanged()
    library = {
        "schema": "connectplay-derived-safe-label-ability-library-v1",
        "size": 24,
        "verified": True,
        "verification_kind": "original-pool-identity+prior-full-replay+exact-label-bijection-v1",
        "ordinary_same_label_checker_format": False,
        "source_full_proofs_replayed_here": False,
        "source_proofs_retained": True,
        "input_files": binder.files,
        "prior_full_verification_bases": bases,
        "source_certificates": sources,
        "permutations": scores["permutations"],
        "policies": admitted,
        "source_identity_failures_pending": pending,
        "unadmitted_families": pending_families,
        "all_forward_and_inverse_images_checked": True,
        "source_certificate_semantic_hashes_checked": True,
        "true_physical_interval_and_box_checks": True,
        "physical_frontiers": frontiers,
        "global_defense_claimed": False,
        "positive_construction_requires_transport_aware_full_source_proof_replay": True,
        "seconds": monotonic() - started,
    }
    path = args.output / "library.json.gz"
    write_new(path, library, compressed=True)
    summary = {
        "verified": True,
        "admitted_sources": len(sources),
        "admitted_target_families": len(admitted),
        "pending_families": len(pending_families),
        "pending_sources": pending,
        "frontiers": frontiers,
        "source_full_proofs_replayed_here": False,
        "seconds": library["seconds"],
        "library": {
            "path": str(path.resolve()),
            "sha256": digest(path),
            "bytes": path.stat().st_size,
        },
        "source_files": {
            str(p.resolve()): digest(p)
            for p in (
                Path(__file__),
                project / "src/connectplay/proof_pool_identity.py",
                project / "src/connectplay/label_transport.py",
                project / "src/connectplay/declared_policy_release.py",
            )
        },
    }
    write_new(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
