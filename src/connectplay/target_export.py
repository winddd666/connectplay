"""Audit finite strengthening scope and certify geometry-independent policy pruning."""

from collections import Counter

from connectplay.target_strengthening import implies


def audit_scope(matrix, summaries):
    by_seed = {row["seed"]: row for row in summaries}
    if len(by_seed) != len(summaries):
        raise ValueError("duplicate seed summaries")
    expected_seeds = {row["double_gap_index"] for row in matrix["seeds"]}
    if set(by_seed) != expected_seeds:
        raise ValueError("summary seed set differs from the frozen matrix")
    total, rows = Counter(), []
    allowed = {"safe", "unsafe", "unknown", "ineligible_by_attack_rule"}
    for seed in matrix["seeds"]:
        summary = by_seed[seed["double_gap_index"]]
        expected = {c["id"] for c in seed["candidates"]
                    if summary["phase"] == "all" or c["phase"] == 1}
        statuses = summary["candidate_statuses"]
        if not set(statuses).issubset(expected) or not set(statuses.values()).issubset(allowed):
            raise ValueError("a candidate status is outside the declared scope")
        counts = Counter(statuses.values())
        if counts != Counter(summary["counts"]):
            raise ValueError("summary counts disagree with individual candidate statuses")
        missing = sorted(expected - set(statuses))
        closed = (summary["status"] == "selected_scope_exhausted" and not missing
                  and counts["unknown"] == 0)
        if summary["closed_within_attack_guided_scope"] != closed:
            raise ValueError("reported guided closure disagrees with the complete status map")
        total.update(counts)
        rows.append({"seed": seed["double_gap_index"], "phase": summary["phase"],
                     "status": summary["status"], "declared_candidates": len(expected),
                     "counts": {key: counts[key] for key in sorted(allowed)},
                     "missing_candidate_ids": missing, "guided_only_closed": closed})
    return {"matrix_candidates": matrix["counts"]["candidate_queries"],
            "seeds": rows, "counts": {key: total[key] for key in sorted(allowed)},
            "all_declared_guided_scopes_closed": all(row["guided_only_closed"] for row in rows),
            "ineligible_is_exclusion": False, "unknown_is_exclusion": False,
            "full_one_swap_closure": False,
            "scope_note": "Ineligible removals were not searched; original unsafe proofs are "
                          "hash-bound here. The export independently replays all safe proofs."}


def maximal_targets(target_sets):
    """Prune only with subset witnesses valid for every possible physical intersection."""
    normalized = [tuple(sorted(set(targets))) for targets in target_sets]
    if len(set(normalized)) != len(normalized):
        raise ValueError("deduplicate identical target sets before dominance pruning")
    kept = []
    for index, weak in enumerate(normalized):
        dominated = any(other != index and implies(strong, weak)
                        and (not implies(weak, strong) or other < index)
                        for other, strong in enumerate(normalized))
        if not dominated:
            kept.append(index)
    witnesses = []
    for index, weak in enumerate(normalized):
        if index in kept:
            continue
        strong_index = next((j for j in kept if implies(normalized[j], weak)), None)
        if strong_index is None:
            raise ValueError("a pruned target family has no retained dominating policy")
        witnesses.append({
            "dominated_policy": index, "retained_policy": strong_index,
            "target_subset_witnesses": [
                {"weaker_target": w,
                 "stronger_target": next(s for s in normalized[strong_index] if s & w == s)}
                for w in weak],
            "valid_for_all_physical_intersections": True})
    return kept, witnesses
