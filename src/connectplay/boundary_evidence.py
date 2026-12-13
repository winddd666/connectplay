"""Boundary policies with immutable proof references and sequential replay.

References keep the complete original proofs on disk. They are not safety
evidence until their hash, local game identity and ordinary proof all pass the
existing independent checker. A partial defense combines only disjoint tiles;
its physical line coverage is recomputed from the replayed protected targets.
"""

import hashlib
from pathlib import Path

from connectplay.block_coverage import line_report
from connectplay.block_grouped import verify_defense
from connectplay.block_residual import FORMAT, replay_residual
from connectplay.block_search import BandTiling
from connectplay.boundary_extension import read_record, tiling_data

PARTIAL_SCHEMA = "connectplay-boundary-reference-partial-v1"


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(data)
    return value.hexdigest()


def reference(path, certificate, *, selector=(), witness=False, sha256=None):
    path = Path(path).resolve(strict=True)
    return {"targets": certificate["targets"], "checked_states": certificate["checked_states"],
            "source": {"path": str(path), "sha256": sha256 or digest(path),
                       "selector": list(selector), "witness": witness}}


def load_policy(policy, size):
    source = policy["source"]
    path = Path(source["path"])
    if digest(path) != source["sha256"]:
        raise ValueError("referenced boundary proof hash mismatch")
    record = read_record(path)
    for field in source["selector"]:
        record = record[field]
    if source["witness"]:
        if record["defender"] is not True or record["size"] != size:
            raise ValueError("referenced boundary witness identity mismatch")
        record = {"targets": record["targets"], "defense": record["proof"],
                  "checked_states": record["checked_states"]}
    if (record["targets"] != policy["targets"]
            or record["checked_states"] != policy["checked_states"]):
        raise ValueError("referenced boundary policy metadata mismatch")
    return record


def replay_policy(policy, size):
    certificate = load_policy(policy, size)
    proof = certificate.get("defense")
    if isinstance(proof, dict) and proof.get("format") == FORMAT:
        count = replay_residual(size, certificate["targets"], proof, True)
        if count != certificate["checked_states"]:
            raise ValueError("referenced boundary replay count mismatch")
    else:
        count = verify_defense(size, certificate)
    return {"targets": certificate["targets"], "checked_states": count,
            "source": policy["source"], "verified": True}


def reference_partial(tiling, k, policies):
    """Build a claim; verify_reference_partial or isolated replay supplies evidence."""
    return {"schema": PARTIAL_SCHEMA, "tiling": tiling_data(tiling), "k": k,
            "certificates": policies, "coverage": line_report(tiling, k, policies)}


def verify_reference_partial(record, *, replay=replay_policy):
    if record.get("schema") != PARTIAL_SCHEMA:
        raise ValueError("invalid boundary reference partial schema")
    tiling = BandTiling.from_dict(record["tiling"])
    kinds = 1 if tiling.shared else len(tiling.signs) * tiling.column_period
    if sorted(policy["kind"] for policy in record["certificates"]) != list(range(kinds)):
        raise ValueError("boundary reference partial must provide every strategy kind")
    for policy in record["certificates"]:
        replay(policy, tiling.size)
    if line_report(tiling, record["k"], record["certificates"]) != record["coverage"]:
        raise ValueError("referenced boundary coverage was altered")
    return True


class BoundaryPolicyManager:
    """Keep only metadata resident after each complete independent policy replay."""

    def __init__(self):
        self.checked = set()

    @staticmethod
    def identity(policy, size):
        source = policy["source"]
        return (size, source["path"], source["sha256"], tuple(source["selector"]),
                source["witness"], tuple(policy["targets"]), policy["checked_states"])

    def verify(self, policy, size):
        identity = self.identity(policy, size)
        if identity not in self.checked:
            replay_policy(policy, size)
            self.checked.add(identity)
        elif digest(policy["source"]["path"]) != policy["source"]["sha256"]:
            raise ValueError("a previously replayed policy file changed")
        return policy["checked_states"]

    def verify_partial(self, record):
        return verify_reference_partial(record, replay=self.verify)

    def partial(self, tiling, k, policies):
        result = reference_partial(tiling, k, policies)
        self.verify_partial(result)
        return result

    @staticmethod
    def restrict(size, targets, policy):
        if all(any(protected & target == protected for protected in policy["targets"])
               for target in targets):
            # The complete verified policy protects at least the requested tasks.
            return policy
        return None

    def capture(self, size, certificate, saved):
        if not saved or set(saved) != {"path", "sha256"}:
            raise ValueError("reference search requires a persisted independently checked witness")
        policy = reference(Path(saved["path"]), certificate, witness=True, sha256=saved["sha256"])
        if digest(policy["source"]["path"]) != policy["source"]["sha256"]:
            raise ValueError("newly persisted boundary proof hash mismatch")
        # capture is called only after the ordinary independent replay succeeds,
        # and the caller saves that exact proof payload before discarding it.
        self.checked.add(self.identity(policy, size))
        return policy
