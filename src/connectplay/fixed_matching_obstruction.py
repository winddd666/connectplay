"""Small exact matching-cover witnesses and independently checked obstructions.

An obstruction says only that no single disjoint matching contains a pair in
every supplied target. It is not an attack in the adaptive positional game.
"""

from itertools import combinations
from time import monotonic


class MatchingLimit(RuntimeError):
    pass


def _targets(size, targets):
    if type(size) is not int or not 0 <= size <= 24:
        raise ValueError("matching-cover board must have at most 24 labelled cells")
    targets = tuple(targets)
    if any(type(t) is not int or t <= 0 or t >= 1 << size for t in targets):
        raise ValueError("invalid matching-cover target")
    return tuple(sorted(set(targets), key=lambda t: (t.bit_count(), t)))


def verify_matching(size, targets, pairs):
    family = _targets(size, targets)
    occupied, masks = set(), []
    for pair in pairs:
        if (
            not isinstance(pair, (list, tuple))
            or len(pair) != 2
            or any(type(v) is not int or not 0 <= v < size for v in pair)
            or pair[0] == pair[1]
            or occupied.intersection(pair)
        ):
            raise ValueError("invalid disjoint matching")
        occupied.update(pair)
        masks.append(sum(1 << v for v in pair))
    if any(not any(pair & target == pair for pair in masks) for target in family):
        raise ValueError("matching leaves a supplied target uncovered")
    return True


def find_matching(size, targets, *, max_states=200000, deadline=None):
    """Branch on all possible covering pairs of one still-uncovered target."""
    family = _targets(size, targets)
    possibilities = [
        tuple(
            (1 << a) | (1 << b)
            for a, b in combinations([v for v in range(size) if target >> v & 1], 2)
        )
        for target in family
    ]
    nodes, cached, visited = [], {}, 0

    def visit(used, remaining):
        nonlocal visited
        if not remaining:
            return [], None
        key = used, remaining
        if key in cached:
            return None, cached[key]
        visited += 1
        if visited > max_states or (deadline is not None and monotonic() >= deadline):
            raise MatchingLimit("bounded fixed-matching search remains unknown")
        chosen = min(remaining, key=lambda i: (sum(not p & used for p in possibilities[i]), i))
        branches = []
        for pair in possibilities[chosen]:
            if pair & used:
                continue
            after = tuple(i for i in remaining if pair & family[i] != pair)
            matching, child = visit(used | pair, after)
            if matching is not None:
                return [pair, *matching], None
            branches.append([pair, child])
        index = len(nodes)
        nodes.append(
            {"used": used, "remaining": list(remaining), "selected": chosen, "branches": branches}
        )
        cached[key] = index
        return None, index

    matching, root = visit(0, tuple(range(len(family))))
    if matching is not None:
        pairs = [[v for v in range(size) if mask >> v & 1] for mask in matching]
        verify_matching(size, family, pairs)
        return {
            "status": "sat",
            "size": size,
            "targets": list(family),
            "matching": pairs,
            "states": visited,
        }
    certificate = {
        "format": "fixed-matching-cover-obstruction-v1",
        "size": size,
        "targets": list(family),
        "root": root,
        "nodes": nodes,
    }
    checked = verify_obstruction(size, family, certificate)
    return {
        "status": "unsat",
        "size": size,
        "targets": list(family),
        "certificate": certificate,
        "states": visited,
        "checked_states": checked,
    }


def verify_obstruction(size, targets, certificate):
    """Set-based replay enumerates every legal pair in the selected target."""
    family = _targets(size, targets)
    if (
        certificate.get("format") != "fixed-matching-cover-obstruction-v1"
        or certificate.get("size") != size
        or certificate.get("targets") != list(family)
        or not isinstance(certificate.get("nodes"), list)
    ):
        raise ValueError("fixed-matching obstruction identity differs")
    edges = [{v for v in range(size) if t >> v & 1} for t in family]
    seen = set()
    states = {}

    def visit(index, occupied, remaining):
        if type(index) is not int or not 0 <= index < len(certificate["nodes"]):
            raise ValueError("invalid matching obstruction node")
        key = frozenset(occupied), tuple(remaining)
        if index in states:
            if states[index] != key:
                raise ValueError("shared matching node has inconsistent state")
            return
        if not remaining:
            raise ValueError("claimed obstruction reaches a complete matching")
        row = certificate["nodes"][index]
        if (
            type(row.get("used")) is not int
            or row["used"] != sum(1 << v for v in occupied)
            or row.get("remaining") != list(remaining)
            or type(row.get("selected")) is not int
            or row["selected"] not in remaining
            or not isinstance(row.get("branches"), list)
        ):
            raise ValueError("matching obstruction state differs")
        available = edges[row["selected"]] - occupied
        expected = {frozenset(pair) for pair in combinations(sorted(available), 2)}
        actual = {}
        for branch in row["branches"]:
            if (
                not isinstance(branch, list)
                or len(branch) != 2
                or type(branch[0]) is not int
                or branch[0] <= 0
                or branch[0] >= 1 << size
            ):
                raise ValueError("invalid matching obstruction branch")
            pair = frozenset(v for v in range(size) if branch[0] >> v & 1)
            if len(pair) != 2 or pair in actual:
                raise ValueError("duplicate or malformed matching obstruction pair")
            actual[pair] = branch[1]
        if set(actual) != expected:
            raise ValueError("matching obstruction omitted or invented a possible pair")
        # Each branch covers its selected edge, so remaining strictly shrinks.
        states[index] = key
        seen.add(index)
        for pair, child in actual.items():
            after = tuple(i for i in remaining if not pair <= edges[i])
            if len(after) >= len(remaining):
                raise ValueError("matching obstruction does not strictly descend")
            visit(child, occupied | set(pair), after)

    visit(certificate.get("root"), set(), tuple(range(len(family))))
    if seen != set(range(len(certificate["nodes"]))):
        raise ValueError("unreachable matching obstruction nodes")
    return len(seen)


def minimal_obstruction(size, targets, *, max_states=200000, deadline=None):
    """Delete targets only after a complete independently replayed UNSAT result."""
    family = list(_targets(size, targets))
    first = find_matching(size, family, max_states=max_states, deadline=deadline)
    if first["status"] != "unsat":
        return {"status": "sat", "matching": first["matching"]}
    for target in tuple(family):
        trial = [t for t in family if t != target]
        result = find_matching(size, trial, max_states=max_states, deadline=deadline)
        if result["status"] == "unsat":
            family = trial
    proof = find_matching(size, family, max_states=max_states, deadline=deadline)
    witnesses = []
    for target in family:
        trial = [t for t in family if t != target]
        result = find_matching(size, trial, max_states=max_states, deadline=deadline)
        if result["status"] != "sat":
            raise ValueError("greedy obstruction is not inclusion minimal")
        witnesses.append({"removed_target": target, "matching": result["matching"]})
    return {
        "status": "unsat",
        "targets": family,
        "proof": proof,
        "one_target_deletion_matchings": witnesses,
        "inclusion_minimal": True,
        "minimum_cardinality_claimed": False,
        "adaptive_game_unsafe_claimed": False,
    }


def first_reply_matching(size, targets, *, max_states=200000, deadline=None):
    """Look for a defense that chooses once, then follows a fixed matching."""
    family = _targets(size, targets)
    cases, failures = [], []
    for maker in range(size):
        found = None
        for breaker in range(size):
            if breaker == maker:
                continue
            if any(target == 1 << maker for target in family):
                break
            cells = [v for v in range(size) if v not in (maker, breaker)]
            translate = {v: i for i, v in enumerate(cells)}
            residual = [
                sum(1 << translate[v] for v in range(size) if target >> v & 1 and v != maker)
                for target in family
                if not target >> breaker & 1
            ]
            result = find_matching(len(cells), residual, max_states=max_states, deadline=deadline)
            if result["status"] == "sat":
                pairs = [[cells[a], cells[b]] for a, b in result["matching"]]
                unmatched = [v for v in cells if all(v not in pair for pair in pairs)]
                if len(unmatched) % 2:
                    raise ValueError("first-reply defense needs an even remaining board")
                pairs += [unmatched[i : i + 2] for i in range(0, len(unmatched), 2)]
                found = {"maker": maker, "breaker": breaker, "matching": pairs}
                break
        if found is None:
            failures.append(maker)
        else:
            cases.append(found)
    record = {
        "size": size,
        "targets": list(family),
        "cases": cases,
        "failed_maker_moves": failures,
        "sufficient_strategy_found": not failures,
        "failure_is_not_an_adaptive_attack": True,
    }
    if not failures:
        verify_first_reply_matching(size, family, record)
    return record


def verify_first_reply_matching(size, targets, record):
    family = _targets(size, targets)
    if size % 2 or record.get("size") != size or record.get("targets") != list(family):
        raise ValueError("first-reply matching identity differs")
    cases = record.get("cases")
    if not isinstance(cases, list) or sorted(row["maker"] for row in cases) != list(range(size)):
        raise ValueError("first-reply strategy omitted or duplicated an initial move")
    for row in cases:
        maker, breaker, pairs = row["maker"], row["breaker"], row["matching"]
        if (
            type(maker) is not int
            or type(breaker) is not int
            or maker == breaker
            or not 0 <= breaker < size
        ):
            raise ValueError("illegal initial reply")
        verify_matching(size, [], pairs)
        covered = {v for pair in pairs for v in pair}
        if covered != set(range(size)) - {maker, breaker}:
            raise ValueError("post-reply matching does not cover exactly the remaining board")
        if any(
            not target >> breaker & 1
            and not any(all(target >> v & 1 for v in pair) for pair in pairs)
            for target in family
        ):
            raise ValueError("post-reply pairing leaves an original target unblocked")
    return True
