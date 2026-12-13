"""Generated periodic matchings use physical adjacency across period boundaries."""

from connectplay.block_grouped import GroupedTiling, audit_geometry
from connectplay.block_search import BandTiling
from tools.prepare_joint_campaign import canonical_groups, random_groups


def test_matching_geometry_roundtrip_and_connectivity():
    for phase in range(4):
        base = BandTiling(4, (0, 1, 2), signs=(1, -1), phases=(0, phase))
        for columns, bands in ((2, 2), (4, 2), (4, 4)):
            groups = random_groups(base, columns, bands, seed=phase + bands)
            audit = audit_geometry(GroupedTiling(base, columns, bands, groups))
            assert all(audit["edge_connected"])
            shifted = [((b[0] + columns, b[1] - bands), (a[0] + columns, a[1] - bands))
                       for a, b in reversed(groups)]
            assert canonical_groups(shifted, columns, bands) == groups
