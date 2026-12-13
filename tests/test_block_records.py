import gzip

import pytest

from connectplay.block_records import open_records


def test_compressed_append_and_ambiguous_archive(tmp_path):
    with gzip.open(tmp_path / "results.jsonl.gz", "wt", encoding="ascii") as stream:
        stream.write('{"case_index":0}\n')
    with open_records(tmp_path, "a") as stream:
        stream.write('{"case_index":1}\n')
    with open_records(tmp_path) as stream:
        assert list(stream) == ['{"case_index":0}\n', '{"case_index":1}\n']
    (tmp_path / "results.jsonl").write_text("stale")
    with pytest.raises(ValueError, match="ambiguous"):
        open_records(tmp_path)
