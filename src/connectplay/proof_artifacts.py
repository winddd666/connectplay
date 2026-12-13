"""Immutable per-run proof objects and compact, lossless result references.

The caller supplies the object-store directory. Records cannot select arbitrary
filesystem paths. Hash validation is transport integrity, never a substitute
for replaying the reconstructed ordinary certificate with verify_partial.
Each store has one writer; completed objects and numbered snapshots are retained.
"""

import gzip
import hashlib
import json
import re
from pathlib import Path

OBJECT_SCHEMA = "connectplay-local-proof-object-v1"
RECORD_SCHEMA = "connectplay-proof-reference-record-v1"


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class ProofArtifacts:
    def __init__(self, directory, size):
        if type(size) is not int or not 2 <= size <= 32 or size % 2:
            raise ValueError("proof objects require a supported even local board")
        self.directory, self.size = Path(directory), size
        self.directory.mkdir(parents=True, exist_ok=True)

    def _put(self, certificate, defender):
        body = {key: value for key, value in certificate.items() if key != "kind"}
        payload = {"schema": OBJECT_SCHEMA, "size": self.size,
                   "defender": defender, "certificate": body}
        raw = canonical_bytes(payload)
        digest = hashlib.sha256(raw).hexdigest()
        path = self.directory / (digest + ".json.gz")
        if path.exists():
            if gzip.decompress(path.read_bytes()) != raw:
                raise ValueError("existing proof object differs from its complete payload")
        else:
            with path.open("xb") as stream:
                stream.write(gzip.compress(raw, mtime=0))
        reference = {"$local_proof": digest}
        if "kind" in certificate:
            reference["kind"] = certificate["kind"]
        return reference

    def _get(self, reference, defender, cache):
        if (not isinstance(reference, dict)
                or set(reference) not in ({"$local_proof"}, {"$local_proof", "kind"})):
            raise ValueError("invalid local proof reference")
        digest = reference["$local_proof"]
        if not isinstance(digest, str) or re.fullmatch("[0-9a-f]{64}", digest) is None:
            raise ValueError("invalid proof object name")
        if digest not in cache:
            raw = gzip.decompress((self.directory / (digest + ".json.gz")).read_bytes())
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("proof object hash mismatch")
            cache[digest] = json.loads(raw)
        payload = cache[digest]
        if (set(payload) != {"schema", "size", "defender", "certificate"}
                or payload["schema"] != OBJECT_SCHEMA or payload["size"] != self.size
                or payload["defender"] is not defender
                or not isinstance(payload["certificate"], dict)
                or "kind" in payload["certificate"]):
            raise ValueError("proof object belongs to another board or proof role")
        certificate = dict(payload["certificate"])
        if "kind" in reference:
            certificate["kind"] = reference["kind"]
        return certificate

    @staticmethod
    def _map(record, convert):
        result = dict(record)
        for field in ("certificates", "defense_pool", "baseline_certificates"):
            if field in result and result[field] is not None:
                result[field] = [convert(cert, True) for cert in result[field]]
        for field in ("attack_pool", "attacks"):
            if field in result:
                result[field] = [convert(cert, False) for cert in result[field]]
        for field, defender in (("certificate", True), ("witness", False)):
            if field in result:
                result[field] = convert(result[field], defender)
        return result

    def encode(self, record):
        return {"schema": RECORD_SCHEMA, "size": self.size,
                "record": self._map(record, self._put)}

    def decode(self, envelope):
        if (not isinstance(envelope, dict) or set(envelope) != {"schema", "size", "record"}
                or envelope["schema"] != RECORD_SCHEMA or envelope["size"] != self.size
                or not isinstance(envelope["record"], dict)):
            raise ValueError("reference record has an invalid schema or board size")
        cache = {}
        return self._map(envelope["record"], lambda ref, side: self._get(ref, side, cache))

    def write(self, path, record):
        raw = gzip.compress(canonical_bytes(self.encode(record)), mtime=0)
        with Path(path).open("xb") as stream:
            stream.write(raw)
        return hashlib.sha256(raw).hexdigest()

    def read(self, path):
        return self.decode(json.loads(gzip.decompress(Path(path).read_bytes())))
