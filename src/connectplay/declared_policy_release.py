"""Check exact provenance of declared abilities without re-solving source games.

Transport releases are supported by their separately completed full source
replay and an exact 24-label bijection. They are never presented as ordinary
same-label defense certificates. These checks bind small original evidence
files; callers retain the source full-proof paths and hashes for any later
positive construction's complete replay.
"""

import hashlib
import json

TRANSPORT_KIND = "full-source-replay+exact-label-bijection+physical-line-audit-v1"
TRANSPORT_SCHEMA = "connectplay-transported-safe-ability-release-v1"


def canonical_sha256(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()


def target_family(targets):
    if (not isinstance(targets, list) or not targets or any(
            type(t) is not int or t <= 0 or t >= 1 << 24 or t.bit_count() < 2
            for t in targets)):
        raise ValueError("declared ability must contain complete valid 24-cell targets")
    return sorted(set(targets), key=lambda t: (t.bit_count(), t))


def linked_release_sources(release):
    """Small exact original files required to bind a transported declaration."""
    if release.get("schema") != TRANSPORT_SCHEMA:
        return {}
    record = release["transport_record"]
    return {"verification.json": {key: release["source_verification"][key]
                                  for key in ("path", "sha256")},
            "transport.json": {key: release["transport_file"][key]
                               for key in ("path", "sha256")},
            "source-release.json": {"path": record["source_release_file"],
                                    "sha256": record["source_release_sha256"]}}


def check_release_binding(release, linked_bytes=None, catalog=None):
    """Validate an ordinary replay binding or the explicit transport evidence.

    `linked_bytes` maps the three names from `linked_release_sources` to their
    exact original bytes. No filesystem access or full-proof parsing occurs.
    An optional full physical catalog checks the source occurrence as well.
    """
    if type(release.get("size")) is not int or release["size"] != 24:
        raise ValueError("released ability has a different board size")
    target_family(release["targets"])
    checked = release["source_verification"]["full_report"]
    if release.get("schema") != TRANSPORT_SCHEMA:
        if release.get("verification_kind") not in (None, "full-local-game-proof-replay"):
            raise ValueError("unsupported declared ability verification kind")
        if (checked.get("verified") is not True or checked.get("status") != "safe"
                or checked.get("result_sha256") != release["source_result"]["sha256"]
                or checked.get("capacity") != release["capacity"]):
            raise ValueError("ordinary ability lacks a bound full safe-game replay")
        return {"verification_kind": "full-local-game-proof-replay",
                "source_result": release["source_result"],
                "source_verification_sha256": release["source_verification"]["sha256"],
                "full_game_replayed_by_this_reader": False}

    if (release.get("verification_kind") != TRANSPORT_KIND
            or release.get("ordinary_same_label_checker_format") is not False):
        raise ValueError("transport must explicitly retain its distinct proof basis")
    links = linked_release_sources(release)
    if not isinstance(linked_bytes, dict) or set(linked_bytes) != set(links):
        raise ValueError("all exact transport evidence attachments are required")
    parsed = {}
    for name, source in links.items():
        raw = linked_bytes[name]
        if not isinstance(raw, bytes) or hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError("transport evidence attachment bytes differ")
        parsed[name] = json.loads(raw)
    record = release["transport_record"]
    if (parsed["verification.json"] != checked or parsed["transport.json"] != record
            or canonical_sha256(record) != release["transport_record_canonical_sha256"]
            or checked.get("record_sha256") != release["transport_file"]["sha256"]
            or record.get("schema") != "connectplay-physical-label-transport-v1"):
        raise ValueError("embedded transport or fresh replay differs from its exact original")
    source = parsed["source-release.json"]
    if source.get("schema") == TRANSPORT_SCHEMA:
        raise ValueError("this finite reader requires a directly replayed ordinary source")
    source_basis = check_release_binding(source)
    proof, transport = checked["proof"], record["transport"]
    mapping = transport["permutation"]
    if (not isinstance(mapping, list) or len(mapping) != 24
            or any(type(i) is not int for i in mapping) or set(mapping) != set(range(24))
            or transport.get("format") != "connectplay-label-permutation-defense-v1"
            or transport.get("size") != 24 or transport.get("defender") is not True):
        raise ValueError("source labels are not an exact complete-board bijection")
    source_targets = target_family(source["targets"])
    image = sorted({sum(1 << mapping[i] for i in range(24) if mask >> i & 1)
                    for mask in source_targets}, key=lambda t: (t.bit_count(), t))
    if (transport["source_targets"] != source_targets or release["targets"] != image
            or transport["targets"] != image or record["targets"] != image
            or checked.get("targets") != image or release["permutation"] != mapping
            or checked.get("permutation") != mapping
            or canonical_sha256(image) != release["targets_sha256"]
            or proof.get("transported_targets_sha256") != release["targets_sha256"]):
        raise ValueError("declared targets do not equal the exact source target image")
    source_certificate = source["certificate_semantic_sha256"]
    if (checked.get("verified") is not True or proof.get("verified") is not True
            or checked.get("full_source_proof_replayed") is not True
            or checked.get("exact_box_and_interval_line_sets_equal") is not True
            or proof.get("source_certificate_sha256") != source_certificate
            or transport["source_certificate_sha256"] != source_certificate
            or release["source_certificate_sha256"] != source_certificate
            or type(proof.get("source_proof_replayed_states")) is not int
            or proof["source_proof_replayed_states"] < 1
            or proof["source_proof_replayed_states"] != release[
                "source_certificate_replayed_states"]
            or proof["source_proof_replayed_states"] != source["certificate_checked_states"]):
        raise ValueError("transport does not bind the fully replayed source certificate")
    pool_sha = source["policy_file"]["sha256"]
    if (release["source_policy_file"] != {"path": record["source_policy_file"], "sha256": pool_sha}
            or record["source_policy_file_sha256"] != pool_sha
            or checked["input_files"].get(record["source_policy_file"]) != pool_sha
            or checked["input_files"].get(record["source_release_file"]) != links[
                "source-release.json"]["sha256"]):
        raise ValueError("fresh replay input list does not bind the original complete proof")
    if any(release[key] != record[key] or release[key] != checked[key]
           for key in ("geometry_index", "kind", "capacity", "weighted_score")):
        raise ValueError("released source geometry or score differs from its replay")
    if (record["catalog_sha256"] not in checked["input_files"].values()
            or record["weight_witness_sha256"] not in checked["input_files"].values()):
        raise ValueError("physical replay omitted its complete catalog or weight source")
    if catalog is not None:
        index = record["occurrence_index"]
        if type(index) is not int or not 0 <= index < len(catalog["physical_occurrences"]):
            raise ValueError("transport source occurrence is outside the physical catalog")
        occurrence = catalog["physical_occurrences"][index]
        if (occurrence["cells"] != record["block"]["cells"]
                or occurrence["geometry_index"] != release["geometry_index"]
                or occurrence["kind"] != release["kind"]):
            raise ValueError("source occurrence labels differ from the actual physical block")
    return {"verification_kind": TRANSPORT_KIND,
            "source_verification_sha256": release["source_verification"]["sha256"],
            "source_policy_file": release["source_policy_file"],
            "source_certificate_sha256": source_certificate,
            "source_certificate_replayed_states": proof["source_proof_replayed_states"],
            "permutation": mapping, "targets_sha256": release["targets_sha256"],
            "transport_file": release["transport_file"], "linked_sources": links,
            "ordinary_source_basis": source_basis,
            "source_physical_occurrence_checked": catalog is not None,
            "ordinary_same_label_checker_format": False,
            "full_game_replayed_by_this_reader": False}
