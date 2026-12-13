"""Read small real release evidence; reject changed proof bases and attachments."""

import copy
import hashlib
import json
from pathlib import Path

import pytest

from connectplay.declared_policy_release import (
    TRANSPORT_KIND,
    canonical_sha256,
    check_release_binding,
    linked_release_sources,
)

PROJECT = Path(__file__).resolve().parents[1]
RELEASES = PROJECT / "certificates/defense-label-transport-v1/releases"


def read_transport():
    release = json.loads((RELEASES / "release-00-u0-89-kind0.json").read_bytes())
    linked = {name: Path(source["path"]).read_bytes()
              for name, source in linked_release_sources(release).items()}
    catalog = {"physical_occurrences": [{"geometry_index": 0, "kind": 0,
                "cells": copy.deepcopy(release["transport_record"]["block"]["cells"])}]}
    return release, linked, catalog


def retie_transport_bytes(release, linked):
    """Preserve valid hashes when testing the distinct semantic checks."""
    record = release["transport_record"]
    linked["transport.json"] = json.dumps(record, sort_keys=True).encode()
    sha = hashlib.sha256(linked["transport.json"]).hexdigest()
    release["transport_file"]["sha256"] = sha
    release["transport_record_canonical_sha256"] = canonical_sha256(record)
    report = release["source_verification"]["full_report"]
    report["record_sha256"] = sha
    linked["verification.json"] = json.dumps(report, sort_keys=True).encode()
    release["source_verification"]["sha256"] = hashlib.sha256(
        linked["verification.json"]).hexdigest()


def test_all_six_real_transports_bind_their_exact_originals():
    paths = sorted(RELEASES.glob("release-*.json"))
    assert len(paths) == 6
    for path in paths:
        release = json.loads(path.read_bytes())
        linked = {name: Path(source["path"]).read_bytes()
                  for name, source in linked_release_sources(release).items()}
        checked = check_release_binding(release, linked)
        assert checked["verification_kind"] == TRANSPORT_KIND
        assert not checked["ordinary_same_label_checker_format"]
        assert not checked["full_game_replayed_by_this_reader"]
        source = json.loads(linked["source-release.json"])
        assert check_release_binding(source)["verification_kind"] == "full-local-game-proof-replay"


@pytest.mark.parametrize("change", ["missing", "altered_bytes", "different_embedded_report",
                                   "different_embedded_transport", "ordinary_format",
                                   "unknown_kind"])
def test_false_attachment_or_proof_basis_is_rejected(change):
    release, linked, catalog = read_transport()
    if change == "missing":
        linked.pop("verification.json")
    elif change == "altered_bytes":
        linked["verification.json"] += b"\n"
    elif change == "different_embedded_report":
        release["source_verification"]["full_report"]["seconds"] += 1
    elif change == "different_embedded_transport":
        release["transport_record"]["capacity"] += 1
    elif change == "ordinary_format":
        release["ordinary_same_label_checker_format"] = True
    else:
        release["verification_kind"] = "hash_only"
    with pytest.raises(ValueError):
        check_release_binding(release, linked, catalog)


@pytest.mark.parametrize("change", ["not_bijection", "wrong_image", "wrong_source_proof",
                                   "false_replay", "wrong_state_count", "wrong_pool",
                                   "wrong_geometry"])
def test_self_consistent_hashes_do_not_bypass_semantic_bindings(change):
    release, linked, catalog = read_transport()
    record = release["transport_record"]
    report = release["source_verification"]["full_report"]
    if change in ("not_bijection", "wrong_image"):
        mapping = record["transport"]["permutation"]
        if change == "not_bijection":
            mapping[0] = mapping[1]
        else:
            mapping[0], mapping[1] = mapping[1], mapping[0]
        release["permutation"] = report["permutation"] = mapping
    elif change == "wrong_source_proof":
        fake = "0" * 64
        record["transport"]["source_certificate_sha256"] = fake
        report["proof"]["source_certificate_sha256"] = fake
        release["source_certificate_sha256"] = fake
    elif change == "false_replay":
        report["full_source_proof_replayed"] = False
    elif change == "wrong_state_count":
        report["proof"]["source_proof_replayed_states"] += 1
        release["source_certificate_replayed_states"] += 1
    elif change == "wrong_pool":
        report["input_files"][record["source_policy_file"]] = "0" * 64
    else:
        record["block"]["cells"][0][0] += 1
    retie_transport_bytes(release, linked)
    with pytest.raises(ValueError):
        check_release_binding(release, linked, catalog)
