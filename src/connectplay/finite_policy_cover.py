"""Exact finite-period coverage with explicit projection and a replayable branch DAG.

No local-game oracle is used. Each input option declares which physical line
classes one block policy protects. The certificate exhausts every option after
monotone, witnessed coverage pruning; an unknown search proves no exclusion.
"""

from time import monotonic

SCHEMA = "connectplay-finite-policy-cover-v1"


def fold_lines(lines, width, height, offset=(0, 0)):
    """One bit per real line class; self-overlaps fold by union, not multiplicity."""
    if width < 1 or height < 1:
        raise ValueError("positive physical period required")
    bits = 0
    for x, y, direction in lines:
        if type(direction) is not int or not 0 <= direction < 4:
            raise ValueError("invalid physical line direction")
        line = 4 * (((y + offset[1]) % height) * width + (x + offset[0]) % width)
        bits |= 1 << (line + direction)
    return bits


def compile_coverages(occurrences, policies, base_period, repetitions):
    """Project actual, previously audited intersection/line catalogs to a torus."""
    width, height = base_period
    nx, ny = repetitions
    if min(width, height, nx, ny) < 1:
        raise ValueError("positive periods required")
    if not occurrences or not policies:
        raise ValueError("physical blocks and declared policies are required")
    directions = {(1, 0): 0, (0, 1): 1, (1, 1): 2, (1, -1): 3}
    protectors = {}
    for occurrence in occurrences:
        for group in occurrence["lines_by_intersection"]:
            mask = group["mask"]
            if mask not in protectors:
                protectors[mask] = [i for i, targets in enumerate(policies)
                                    if any(target & mask == target for target in targets)]
    position_ids, coverages = [], []
    for by in range(ny):
        for bx in range(nx):
            for occurrence in occurrences:
                values = [0] * len(policies)
                for group in occurrence["lines_by_intersection"]:
                    lines = [(line["start"][0], line["start"][1],
                              directions[tuple(line["direction"])])
                             for line in group["real_lines"]]
                    bits = fold_lines(lines, nx * width, ny * height,
                                      (bx * width, by * height))
                    for policy in protectors[group["mask"]]:
                        values[policy] |= bits
                coverages.append(values)
                position_ids.append([bx, by, occurrence["kind"]])
    return position_ids, coverages


def prepare_problem(coverages, line_count, threshold, *, position_ids=None):
    """Keep source indices and a coverage-inclusion witness for every pruning."""
    if (type(line_count) is not int or line_count < 1 or type(threshold) is not int
            or not 1 <= threshold <= line_count or not coverages):
        raise ValueError("invalid finite coverage problem")
    policy_count = len(coverages[0])
    if policy_count < 1 or any(len(row) != policy_count for row in coverages):
        raise ValueError("every physical position needs the same declared policy list")
    full = (1 << line_count) - 1
    positions = []
    for row in coverages:
        if any(type(bits) is not int or bits < 0 or bits & ~full for bits in row):
            raise ValueError("coverage outside the physical line universe")
        equal = {}
        for index, bits in enumerate(row):
            equal.setdefault(bits, []).append(index)
        ordered = sorted(equal, key=lambda bits: (-bits.bit_count(), bits))
        kept = []
        for bits in ordered:
            if not any(bits & ~other == 0 for other in kept):
                kept.append(bits)
        options = [{"coverage": hex(bits), "source_policy": equal[bits][0],
                    "equal_source_policies": equal[bits]} for bits in kept]
        mapping = [next(i for i, other in enumerate(kept) if bits & ~other == 0)
                   for bits in row]
        positions.append({"options": options, "source_policy_to_superset_option": mapping})
    if position_ids is None:
        position_ids = list(range(len(positions)))
    if len(position_ids) != len(positions):
        raise ValueError("physical position identities do not match the option lists")
    result = {"schema": SCHEMA, "line_count": line_count, "threshold": threshold,
              "policy_count": policy_count, "position_ids": position_ids,
              "positions": positions}
    verify_projection(result, coverages)
    return result


def verify_projection(problem, original_coverages):
    """Check complete source-policy inclusion, not scores or a library hash alone."""
    if problem.get("schema") != SCHEMA or len(problem["positions"]) != len(original_coverages):
        raise ValueError("finite problem schema or position count mismatch")
    full = (1 << problem["line_count"]) - 1
    for position, original in zip(problem["positions"], original_coverages, strict=True):
        if len(original) != problem["policy_count"]:
            raise ValueError("source policy scope changed")
        options = position["options"]
        mapping = position["source_policy_to_superset_option"]
        if not options or len(mapping) != len(original):
            raise ValueError("a source policy or position option is missing")
        seen = set()
        for option in options:
            bits, policy = int(option["coverage"], 16), option["source_policy"]
            if (type(policy) is not int or not 0 <= policy < len(original) or
                    bits < 0 or bits & ~full or bits in seen or original[policy] != bits):
                raise ValueError("retained coverage does not equal its actual source policy")
            seen.add(bits)
            equals = [i for i, value in enumerate(original) if value == bits]
            if option["equal_source_policies"] != equals:
                raise ValueError("equal coverage provenance is incomplete")
        for bits, option_index in zip(original, mapping, strict=True):
            if (type(option_index) is not int or not 0 <= option_index < len(options) or
                    bits & ~int(options[option_index]["coverage"], 16)):
                raise ValueError("pruned source policy lacks a real coverage-superset witness")
    return True


def _domains(problem):
    return [tuple(int(option["coverage"], 16) for option in row["options"])
            for row in problem["positions"]]


def _remaining(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def _bound(domains, unions, remaining, covered):
    maxima, marginals = {}, {}
    union = covered
    for position in _remaining(remaining):
        values = [(bits & ~covered).bit_count() for bits in domains[position]]
        marginals[position] = values
        maxima[position] = max(values)
        union |= unions[position]
    bound = min(union.bit_count(), covered.bit_count() + sum(maxima.values()))
    return bound, maxima, marginals


def _greedy(domains):
    chosen, covered = [0] * len(domains), 0
    for position in sorted(range(len(domains)), key=lambda p: (len(domains[p]), p)):
        option = max(range(len(domains[position])),
                     key=lambda i: ((domains[position][i] & ~covered).bit_count(), -i))
        chosen[position] = option
        covered |= domains[position][option]
    return chosen, covered


def search_cover(problem, *, max_nodes=100_000, max_seconds=10):
    """Find threshold coverage, or retain a complete negative branching certificate."""
    if type(max_nodes) is not int or max_nodes < 0 or max_seconds <= 0:
        raise ValueError("invalid finite search budgets")
    domains = _domains(problem)
    threshold = problem["threshold"]
    unions = [0] * len(domains)
    for position, options in enumerate(domains):
        for bits in options:
            unions[position] |= bits
    started = monotonic()
    nodes, memo = [], {}
    calls = memo_hits = 0
    greedy, greedy_covered = _greedy(domains)

    class Limit(Exception):
        pass

    def visit(remaining, covered):
        nonlocal calls, memo_hits
        calls += 1
        if covered.bit_count() >= threshold:
            return []
        key = remaining, covered
        if key in memo:
            memo_hits += 1
            return None
        if len(nodes) >= max_nodes or monotonic() - started >= max_seconds:
            raise Limit
        bound, maxima, marginals = _bound(domains, unions, remaining, covered)
        if bound < threshold:
            memo[key] = len(nodes)
            nodes.append([hex(remaining), hex(covered), -1, []])
            return None
        current = covered.bit_count()
        maximum_sum = sum(maxima.values())

        def rank(position):
            viable = sum(current + value + maximum_sum - maxima[position] >= threshold
                         for value in marginals[position])
            return viable, len(domains[position]), position

        position = min(_remaining(remaining), key=rank)
        next_remaining = remaining ^ (1 << position)
        successors = {}
        for index, bits in enumerate(domains[position]):
            successors.setdefault(covered | bits, index)
        children = []
        for successor in sorted(successors, key=lambda bits: (-bits.bit_count(), bits)):
            positive = visit(next_remaining, successor)
            if positive is not None:
                return [(position, successors[successor]), *positive]
            children.append(memo[next_remaining, successor])
        # All distinct successors of all retained options have been discharged.
        memo[key] = len(nodes)
        nodes.append([hex(remaining), hex(covered), position, children])
        return None

    status, root, chosen = "unknown", None, None
    if greedy_covered.bit_count() >= threshold:
        status, chosen = "feasible", greedy
    else:
        try:
            positive = visit((1 << len(domains)) - 1, 0)
            if positive is None:
                status, root = "infeasible", memo[(1 << len(domains)) - 1, 0]
            else:
                chosen = [0] * len(domains)
                for position, option in positive:
                    chosen[position] = option
                status = "feasible"
        except Limit:
            pass
    return {"schema": SCHEMA, "status": status, "threshold": threshold,
            "root": root, "nodes": nodes, "chosen_options": chosen,
            "greedy_options": greedy, "greedy_coverage": greedy_covered.bit_count(),
            "calls": calls, "memo_hits": memo_hits, "seconds": monotonic() - started,
            "limits": {"max_nodes": max_nodes, "max_seconds": max_seconds}}


def verify_cover(problem, result):
    """Independently replay every branch and recompute every numeric upper leaf."""
    if (result.get("schema") != SCHEMA or result.get("status") not in
            ("feasible", "infeasible", "unknown") or result["threshold"] != problem["threshold"]):
        raise ValueError("finite result does not bind the requested coverage threshold")
    domains = _domains(problem)
    threshold, line_count = problem["threshold"], problem["line_count"]
    full = (1 << line_count) - 1

    def assignment(choices):
        if not isinstance(choices, list) or len(choices) != len(domains):
            raise ValueError("incomplete periodic policy assignment")
        union = 0
        for options, index in zip(domains, choices, strict=True):
            if type(index) is not int or not 0 <= index < len(options):
                raise ValueError("assignment selects an unavailable policy")
            union |= options[index]
        return union

    greedy = assignment(result["greedy_options"]).bit_count()
    if greedy != result["greedy_coverage"]:
        raise ValueError("claimed feasible starting coverage differs")
    if result["status"] == "feasible":
        covered = assignment(result["chosen_options"]).bit_count()
        if covered < threshold or result["root"] is not None:
            raise ValueError("periodic assignment misses the claimed threshold")
        return {"verified": True, "status": "feasible", "covered": covered,
                "line_count": line_count, "checked_proof_nodes": 0}
    if result["chosen_options"] is not None:
        raise ValueError("nonpositive result includes an asserted successful assignment")
    if result["status"] == "unknown":
        if result["root"] is not None:
            raise ValueError("unknown search cannot claim a complete negative root")
        return {"verified": True, "status": "unknown", "checked_proof_nodes": 0,
                "known_feasible_coverage": greedy, "coverage_upper_bound": None}
    nodes, checked = result["nodes"], set()

    def visit(index, remaining, covered):
        if type(index) is not int or not 0 <= index < len(nodes):
            raise ValueError("negative proof references a missing node")
        node = nodes[index]
        if (len(node) != 4 or int(node[0], 16) != remaining or int(node[1], 16) != covered
                or covered & ~full or remaining & ~((1 << len(domains)) - 1)
                or min(covered, remaining) < 0):
            raise ValueError("negative proof node state differs from its parent transition")
        if index in checked:
            return
        position, children = node[2], node[3]
        if type(position) is not int or not isinstance(children, list):
            raise ValueError("invalid negative proof branch")
        if position == -1:
            if children:
                raise ValueError("numeric upper-bound leaf has unexplained children")
            # Deliberately do not call the searcher's _bound helper here.
            total, possible = covered.bit_count(), covered
            for p in range(len(domains)):
                if remaining & (1 << p):
                    added = [option & ~covered for option in domains[p]]
                    total += max(bits.bit_count() for bits in added)
                    for bits in added:
                        possible |= bits
            if min(total, possible.bit_count()) >= threshold:
                raise ValueError("numeric leaf fails its claimed strict capacity upper bound")
        else:
            if not 0 <= position < len(domains) or not remaining & (1 << position):
                raise ValueError("negative proof does not consume an unassigned position")
            successors = sorted({covered | option for option in domains[position]},
                                key=lambda bits: (-bits.bit_count(), bits))
            if len(children) != len(successors):
                raise ValueError("negative proof omits a retained policy successor")
            next_remaining = remaining ^ (1 << position)
            for successor, child in zip(successors, children, strict=True):
                visit(child, next_remaining, successor)
        checked.add(index)

    visit(result["root"], (1 << len(domains)) - 1, 0)
    if len(checked) != len(nodes):
        raise ValueError("negative proof contains unreachable states")
    if greedy >= threshold:
        raise ValueError("negative result contradicts its checked feasible assignment")
    return {"verified": True, "status": "infeasible", "checked_proof_nodes": len(checked),
            "coverage_upper_bound": threshold - 1, "known_feasible_coverage": greedy,
            "finite_period_optimum_proved": greedy == threshold - 1}
