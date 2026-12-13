from connectplay.strip_edge_coupled import (
    edge_coupled_pair_parts,
    edge_coupled_pair_targets,
    verify_edge_coupled_pair_coverage,
)


def test_edge_coupled_pair_covers_physical_g7_without_endpoint_internal_targets():
    for width in range(4, 17):
        coverage = verify_edge_coupled_pair_coverage(width)
        assert coverage["complete"]
        assert coverage["covered"] == coverage["checked"] == 32 * width
        assert coverage["half_corner_counts"] == [1, 1]
        assert coverage["internal_crossing_lengths"] == [4, 4]


def test_edge_coupled_parts_bind_the_normalized_target_family():
    for width in (4, 8, 11, 16):
        targets = set(edge_coupled_pair_targets(width))
        parts = edge_coupled_pair_parts(width)
        assert set().union(*map(set, parts.values())) == targets
        assert len(parts["internal_crossings"]) == 2
        assert all(target.bit_count() == 4 for target in parts["internal_crossings"])


def test_ecp11_crossing_attack_reduces_to_two_known_corner_games():
    """Check the target identities used in the two-stage Maker argument."""
    from connectplay.strip_periodic import corner_pair_masks, strip_targets_for_corners

    parts = edge_coupled_pair_parts(11)
    corners = corner_pair_masks(11)

    def project(mask, half):
        return sum(
            1 << (11 * y + x)
            for y in range(4)
            for x in range(11)
            if mask & (1 << (22 * y + 11 * half + x))
        )

    expected = {
        (corners["upper_right"], corners["lower_left"]),
        (corners["lower_right"], corners["upper_left"]),
    }
    assert {
        (project(edge, 0), project(edge, 1)) for edge in parts["internal_crossings"]
    } == expected
    for half, side, outer, inner in (
        (0, "left", "upper_left", "right"),
        (1, "right", "upper_right", "left"),
    ):
        base = {project(edge, half) for edge in parts[side]}
        assert base == set(strip_targets_for_corners(11, [outer]))
        for height in ("upper", "lower"):
            label = f"{height}_{inner}"
            targets = base | {corners[label]}
            minimal = {t for t in targets if not any(u != t and u & t == u for u in targets)}
            assert minimal == set(strip_targets_for_corners(11, [outer, label]))
