from connectplay.twelve_shape_scope import (
    canonical_d4,
    raw_profiles,
    row_profile_cells,
    shape_classes,
    verify_shape_scope,
)


def test_complete_equal_row_width_scope():
    rows = shape_classes()
    assert verify_shape_scope(rows) == {"raw_profiles": 430, "shape_classes": 130}
    assert len(list(raw_profiles())) == 430
    assert len({tuple(map(tuple, row["cells"])) for row in rows}) == 130


def test_staircase_has_one_class_and_a_translation_tiling():
    staircase = canonical_d4([(x + y, y) for y in range(3) for x in range(4)])
    rows = [row for row in shape_classes() if tuple(map(tuple, row["cells"])) == staircase]
    assert len(rows) == 1
    assert rows[0]["class_index"] == 16
    assert {member["width"] for member in rows[0]["members"]} == {4}
    assert canonical_d4(row_profile_cells(4, (0, 1, 2))) == staircase
