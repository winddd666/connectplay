import copy
import gzip
import hashlib
import json

import pytest

from connectplay.block_coverage import line_report, verify_partial
from connectplay.block_search import BandTiling
from connectplay.proof_artifacts import ProofArtifacts


def record():
    from dataclasses import asdict

    tiling = BandTiling(2, (0,), signs=(1,), phases=(0,), shared=True)
    certificate = {"kind": 0, "targets": [3],
                   "defense": [[1, 0, 1], [2, 0, 0]], "checked_states": 3}
    return {"schema": "connectplay-partial-defense-v1", "tiling": asdict(tiling), "k": 7,
            "certificates": [certificate], "defense_pool": [copy.deepcopy(certificate)],
            "coverage": line_report(tiling, 7, [certificate]),
            "unresolved": [{"kind": 0, "requested": [3], "targets": [3],
                            "selection": [[0, 3]], "proof_status": "unresolved",
                            "skip_scope": "local_target_supersets",
                            "candidate_sha256": hashlib.sha256(b"[[0,3]]").hexdigest()}]}


def test_roundtrip_replays_and_preserves_unknown(tmp_path):
    store = ProofArtifacts(tmp_path / "objects", 2)
    source = record()
    store.write(tmp_path / "snapshot.json.gz", source)
    restored = store.read(tmp_path / "snapshot.json.gz")
    assert restored == json.loads(json.dumps(source))
    verify_partial(restored)
    assert len(list(store.directory.glob("*.gz"))) == 1
    assert restored["certificates"][0]["defense"] is restored["defense_pool"][0]["defense"]


def test_missing_and_tampered_objects_rejected(tmp_path):
    store = ProofArtifacts(tmp_path / "objects", 2)
    encoded = store.encode(record())
    ref = encoded["record"]["certificates"][0]
    path = store.directory / (ref["$local_proof"] + ".json.gz")
    missing = copy.deepcopy(encoded)
    missing["record"]["certificates"][0]["$local_proof"] = "0" * 64
    with pytest.raises(FileNotFoundError):
        store.decode(missing)
    payload = json.loads(gzip.decompress(path.read_bytes()))
    payload["certificate"]["defense"][0][2] = 0
    path.write_bytes(gzip.compress(json.dumps(payload).encode()))
    with pytest.raises(ValueError, match="hash mismatch"):
        store.decode(encoded)


def test_role_board_path_and_truncated_snapshot_rejected(tmp_path):
    store = ProofArtifacts(tmp_path / "objects", 2)
    encoded = store.encode(record())
    wrong_side = copy.deepcopy(encoded)
    wrong_side["record"]["attack_pool"] = wrong_side["record"].pop("certificates")
    with pytest.raises(ValueError, match="proof role"):
        store.decode(wrong_side)
    wrong_board = copy.deepcopy(encoded)
    wrong_board["size"] = 4
    with pytest.raises(ValueError, match="board size"):
        store.decode(wrong_board)
    wrong_path = copy.deepcopy(encoded)
    wrong_path["record"]["certificates"][0]["$local_proof"] = "../source"
    with pytest.raises(ValueError, match="object name"):
        store.decode(wrong_path)
    path = tmp_path / "truncated.json.gz"
    path.write_bytes(gzip.compress(json.dumps(encoded).encode())[:-5])
    with pytest.raises(EOFError):
        store.read(path)
