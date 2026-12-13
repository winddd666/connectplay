import copy
import gzip
import json
from pathlib import Path

import pytest

from tools.audit_four_tile_probes import audit_probe_result, row_key

ROOT = Path(__file__).resolve().parents[1]
SCREEN = (
    ROOT
    / "certificates/defense-four-tile-defense-v1/exploratory-screen-v1/screen.json"
)
PROBES = (
    ROOT / "certificates/defense-four-tile-defense-v1/exact-probes-top12-v1"
)


def load_scope():
    screen = json.loads(SCREEN.read_text())
    rows = {row_key(row): row for row in screen["rows"]}
    manifest = json.loads((PROBES / "manifest.json").read_text())
    results = []
    for summary in manifest["cases"]:
        with gzip.open(PROBES / summary["result_file"], "rt") as stream:
            results.append(json.load(stream))
    return rows, results


def test_cold_probe_audit_replays_excluded_and_unknown_results():
    rows, results = load_scope()
    excluded = next(row for row in results if row["search"]["status"].startswith("excluded_"))
    unknown = next(row for row in results if row["search"]["status"].startswith("unknown_"))
    checked_excluded = audit_probe_result(excluded, rows[row_key(excluded["screen_row"])])
    checked_unknown = audit_probe_result(unknown, rows[row_key(unknown["screen_row"])])
    assert checked_excluded["final_unsat"] is True
    assert checked_excluded["attack_states"] > 0
    assert checked_unknown["residual_cover_sat"] is True
    assert checked_unknown["final_unsat"] is False


def test_cold_probe_audit_rejects_a_tampered_wide_certificate():
    rows, results = load_scope()
    changed = copy.deepcopy(results[0])
    changed["search"]["cores"][0]["attack"]["defender"] = True
    with pytest.raises(ValueError):
        audit_probe_result(changed, rows[row_key(changed["screen_row"])])
