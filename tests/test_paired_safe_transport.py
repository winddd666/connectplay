from tools.audit_paired_safe_transport_screen import cold_arbitrary_transport_status
from tools.screen_paired_safe_transport import (
    arbitrary_transport_status,
    covers,
    static_pairing_status,
)


def test_static_pairing_requires_disjoint_pairs():
    assert static_pairing_status(((3,),) * 96)["status"] == "sat"
    assert static_pairing_status(((3,), (5,)) * 48)["status"] == "unsat"


def test_arbitrary_transport_returns_and_checks_complete_bijection():
    family = [{"targets": [3]}]
    lines = ((3,),) * 96
    result = arbitrary_transport_status(lines, family, 1_000)
    assert result["status"] == "sat"
    assert set(result["permutation"]) == set(range(24))
    moved_pair = 1 << result["permutation"][0] | 1 << result["permutation"][1]
    assert covers(lines, (moved_pair,))


def test_arbitrary_transport_rejects_parts_smaller_than_every_target():
    result = arbitrary_transport_status(((1,),) * 96, [{"targets": [3]}], 1_000)
    assert result["status"] == "unsat"


def test_cold_transport_audit_has_independent_sat_and_unsat_paths():
    family = [{"targets": [3]}]
    sat = cold_arbitrary_transport_status(((3,),) * 96, family, 1_000)
    assert sat["status"] == "sat"
    assert set(sat["permutation"]) == set(range(24))
    assert cold_arbitrary_transport_status(((1,),) * 96, family, 1_000)["status"] == "unsat"
