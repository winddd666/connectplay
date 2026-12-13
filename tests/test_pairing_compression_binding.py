"""The exact previously replayed report must remain bound throughout conversion."""

import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from connectplay.wide_residual import replay_wide_residual


@pytest.mark.parametrize("change_report", [False, True])
def test_source_report_snapshot_and_concurrent_change_rejection(
    tmp_path, monkeypatch, change_report
):
    project = Path(__file__).resolve().parents[1]
    path = project / "tools/compress_residual_pairing.py"
    spec = importlib.util.spec_from_file_location("pairing_binding_control", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    proof = {"format": "residual-hypergraph-potential64-v1", "size": 4,
             "targets": [3], "defender": True, "choices": []}
    assert replay_wide_residual(4, [3], proof, True) == 1
    source = tmp_path / "source.json.gz"
    with gzip.open(source, "xt") as stream:
        json.dump(proof, stream)
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    verification = tmp_path / "previous-verification.json"
    original_report = json.dumps({"verified": True, "output_file_sha256": source_sha}).encode()
    verification.write_bytes(original_report)
    original_convert = module.compress_defense

    def conversion(*args, **kwargs):
        result = original_convert(*args, **kwargs)
        if change_report:
            # A new byte version can retain exactly the same JSON meaning.
            with verification.open("a") as stream:
                stream.write("\n")
        return result

    monkeypatch.setattr(module, "compress_defense", conversion)
    output = tmp_path / "output"
    monkeypatch.setattr("sys.argv", [str(path), str(source), str(output), "--source-sha256",
                                    source_sha, "--source-verification", str(verification)])
    if change_report:
        with pytest.raises(ValueError, match="changed during conversion"):
            module.main()
        assert not (output / "result.json").exists()
        assert json.loads((output / "failure.json").read_text())["verified"] is False
    else:
        module.main()
        assert json.loads((output / "result.json").read_text())["verified"] is True
    assert (output / "source-verification.json").read_bytes() == original_report
    assert (output / "certificate.json.gz").is_file()
