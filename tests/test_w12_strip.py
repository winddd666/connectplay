from tools.audit_w12_strip import audit_pareto_bundle, audit_transfer_bundle


def test_w12_pareto_open_window_witnesses():
    res = audit_pareto_bundle()
    assert res["witnesses_verified"] == 176
    assert res["canonical_counts"] == {0: 315, 1: 3750, 2: 21867}
    assert res["refuted_counts"] == {0: 272, 1: 3112, 2: 17075}
    assert res["ge4_core_counts"] == {0: 1, 1: 8, 2: 68}


def test_w12_1d_transfer_universal_boundary_obstruction():
    res = audit_transfer_bundle()
    assert res["cases_verified"] == 10
    assert res["total_dags_verified"] >= 1000
    assert res["universal_3row_boundary_cores"] == {
        "s1d_P1_L8_s0_m3s2": 29,
        "s1d_P1_L10_s0_m3s2": 30,
    }
