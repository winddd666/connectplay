"""Reuse independently verified target-line sets when projecting large libraries."""

from collections import Counter
from functools import cache

from connectplay.policy_capacity import physical_line_catalog


def project_policy_library(cells, policies, period, *, independent_lines, k=7):
    """Preserve every real line, with two distinct enumerations per unique target."""
    width, height = period
    if (type(width) is not int or type(height) is not int or min(width, height) < 1
            or not cells or len(set(map(tuple, cells))) != len(cells)):
        raise ValueError("invalid actual block or geometric period")
    catalog = physical_line_catalog(cells, k)

    @cache
    def target_lines(target):
        if type(target) is not int or target <= 0 or target >> len(cells):
            raise ValueError("invalid target of this actual block")
        actual = frozenset((*line["start"], line["direction_index"]) for line in catalog
                           if target & line["intersection_mask"] == target)
        expected = frozenset(independent_lines(cells, [target], k))
        if actual != expected:
            raise ValueError("independent target-line enumeration mismatch")
        return actual, expected

    def fold(lines):
        return dict(Counter(4 * ((y % height) * width + x % width) + direction
                            for x, y, direction in lines))

    primary, independent = [], []
    for policy in policies:
        actual, expected = set(), set()
        for target in policy:
            first, second = target_lines(target)
            actual.update(first)
            expected.update(second)
        primary.append(fold(actual))
        independent.append(fold(expected))
    if primary != independent:
        raise ValueError("independent folded policy counts differ")
    return primary, independent, {
        "unique_targets_independently_checked": target_lines.cache_info().currsize,
        "policies_assembled_from_both_target_unions": len(policies),
        "actual_line_catalog_size": len(catalog),
        "distinct_actual_lines_folded_with_multiplicity": True,
    }
