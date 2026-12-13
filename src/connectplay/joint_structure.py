"""Small, independently checked structural strategies for finite safety games.

These routines deliberately search restricted strategy families.  Failure to
find a split strategy is never reported as a general Maker win.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations, product
from time import monotonic

from connectplay.block_grouped import verify_defense
from connectplay.block_search import LocalGame, SearchLimit, bits, replay_local


def normalized_targets(size, targets):
    full = (1 << size) - 1
    raw = sorted(set(targets), key=lambda t: (t.bit_count(), t))
    if any(type(t) is not int or t <= 0 or t & ~full for t in raw):
        raise ValueError("invalid target")
    return tuple(t for t in raw if not any(s != t and s & t == s for s in raw))


def relabel_mask(mask, cells):
    return sum(1 << i for i, cell in enumerate(cells) if mask >> cell & 1)


def hypergraph_isomorphism(size, left, right):
    """Return a checked cell bijection, or None after exact incidence search.

    Joint colour refinement only removes impossible bijections; individualizing
    one cell in both graphs then explores every colour-compatible image.
    """
    left = normalized_targets(size, left)
    right = normalized_targets(size, right)
    if len(left) != len(right):
        return None

    def graph(edges):
        adjacency = [set() for _ in range(size + len(edges))]
        for i, target in enumerate(edges, size):
            for bit in bits(target):
                cell = bit.bit_length() - 1
                adjacency[i].add(cell)
                adjacency[cell].add(i)
        return adjacency

    first, second = graph(left), graph(right)
    initial = [0] * size + [1 + t.bit_count() for t in left]
    other = [0] * size + [1 + t.bit_count() for t in right]

    def refine(a, b):
        while True:
            signatures = [[(colours[i], tuple(sorted(colours[j] for j in neighbours)))
                           for i, neighbours in enumerate(adjacency)]
                          for colours, adjacency in ((a, first), (b, second))]
            palette = {value: i for i, value in enumerate(sorted(
                {value for side in signatures for value in side}))}
            aa, bb = [[palette[value] for value in side] for side in signatures]
            if Counter(aa) != Counter(bb):
                return None
            if len(set(aa)) == len(set(a)) and len(set(bb)) == len(set(b)):
                return aa, bb
            a, b = aa, bb

    def search(a, b):
        result = refine(a, b)
        if result is None:
            return None
        a, b = result
        classes = {}
        for cell, colour in enumerate(a[:size]):
            classes.setdefault(colour, []).append(cell)
        ambiguous = [group for group in classes.values() if len(group) > 1]
        if not ambiguous:
            image = {colour: i for i, colour in enumerate(b[:size])}
            mapping = [image[colour] for colour in a[:size]]
            translated = {sum(1 << mapping[i] for i in range(size) if target >> i & 1)
                          for target in left}
            return mapping if translated == set(right) else None
        source = min(ambiguous, key=lambda group: (len(group), group))[0]
        fresh = max(max(a), max(b)) + 1
        for target in range(size):
            if b[target] != a[source]:
                continue
            aa, bb = a.copy(), b.copy()
            aa[source] = bb[target] = fresh
            mapping = search(aa, bb)
            if mapping is not None:
                return mapping
        return None

    return search(initial, other)


def isomorphism_classes(size, questions):
    result = []
    for index, question in enumerate(questions):
        for group in result:
            mapping = hypergraph_isomorphism(size, group["targets"], question["targets"])
            if mapping is not None:
                group["members"].append({"index": index, "mapping": mapping})
                break
        else:
            result.append({"representative": index, "targets": question["targets"],
                           "members": [{"index": index, "mapping": list(range(size))}]})
    return result


def gap_exchange_questions(result, *, min_additions=2, max_additions=2, max_removed_pairs=4):
    """Enumerate simultaneous gap repairs while preserving all longer old tasks.

    The input is an existing joint-repair result; its finite declared gap masks
    define the scope.  Removed masks must be two-cell inherited obligations.
    """
    if not 1 <= min_additions <= max_additions or max_removed_pairs < 0:
        raise ValueError("invalid gap exchange scope")
    size = len(result["baseline"]["certificates"][0]["components"][0]["cells"]) * 2
    questions = {}
    for certificate in result["baseline"]["certificates"]:
        kind = certificate["kind"]
        old = certificate["targets"]
        pairs = [target for target in old if target.bit_count() == 2]
        added_pool = sorted({row["added"] for row in result["planned"]
                             if row["kind"] == kind and row["removed"] is None})
        for count in range(min_additions, max_additions + 1):
            for added in combinations(added_pool, count):
                for removed_count in range(max_removed_pairs + 1):
                    for removed in combinations(pairs, removed_count):
                        targets = normalized_targets(size, [*added, *[
                            target for target in old if target not in removed]])
                        occurrence = {"kind": kind, "added": list(added),
                                      "removed": list(removed)}
                        questions.setdefault(targets, {"targets": list(targets),
                                                       "occurrences": []})["occurrences"].append(
                                                           occurrence)
    return list(questions.values())


def static_pairing(size, targets, *, max_nodes=1_000_000, deadline=None):
    """Complete backtracking for the restricted static-pairing family."""
    targets = normalized_targets(size, targets)
    if size % 2:
        raise ValueError("pairing requires an even board")
    nodes = 0
    failed = set()

    def search(available, pending):
        nonlocal nodes
        nodes += 1
        if nodes > max_nodes or (deadline is not None and monotonic() >= deadline):
            raise SearchLimit("static pairing budget exhausted")
        if not pending:
            rest = [b.bit_length() - 1 for b in bits(available)]
            return [rest[i:i + 2] for i in range(0, len(rest), 2)]
        key = available, pending
        if key in failed:
            return None
        target = min(pending, key=lambda t: ((t & available).bit_count(), t)) & available
        if target.bit_count() < 2:
            failed.add(key)
            return None
        for a, b in combinations(bits(target), 2):
            pair = a | b
            remaining = tuple(t for t in pending if t & pair != pair)
            answer = search(available ^ pair, remaining)
            if answer is not None:
                return [[a.bit_length() - 1, b.bit_length() - 1], *answer]
        failed.add(key)
        return None

    pairs = search((1 << size) - 1, targets)
    if pairs is not None:
        verify_pairing(size, targets, pairs)
    return {"status": "safe" if pairs is not None else "no_static_pairing",
            "nodes": nodes, "pairs": pairs}


def verify_pairing(size, targets, pairs):
    cells = [cell for pair in pairs for cell in pair]
    if any(len(pair) != 2 for pair in pairs) or sorted(cells) != list(range(size)):
        raise ValueError("invalid pairing partition")
    masks = [sum(1 << cell for cell in pair) for pair in pairs]
    if any(not any(target & pair == pair for pair in masks) for target in targets):
        raise ValueError("pairing leaves a target unprotected")


def root_split_certificate(size, requested, strategy, *, mapping=None, expanded=False):
    """Export a static split into the existing compositional certificate format."""
    if strategy["type"] != "split":
        raise ValueError("only a root split has an ordinary component certificate")
    mapping = list(range(size)) if mapping is None else mapping
    if sorted(mapping) != list(range(size)):
        raise ValueError("invalid cell permutation")
    components = [{"cells": [mapping[c] for c in child["cells"]],
                   "certificate": child["certificate"]} for child in strategy["components"]]
    protected = [sum(1 << part["cells"][i] for i in range(len(part["cells"])) if t >> i & 1)
                 for part in components for t in part["certificate"]["targets"]]
    if any(not any(t & p == p for p in protected) for t in requested):
        raise ValueError("mapped split does not protect the requested targets")
    certificate = {"targets": sorted(normalized_targets(size, protected)) if expanded
                   else list(requested), "components": components,
                   "checked_states": sum(p["certificate"]["checked_states"] for p in components)}
    verify_defense(size, certificate)
    return certificate


def candidate_partitions(size, black, white, *, max_swaps=0):
    """Near-inherited even splits after a balanced history.

    For odd residual halves move one remaining cell across the boundary first.
    ``max_swaps`` then permits that many additional exchanges in both directions.
    Every yielded pair covers exactly the current empty cells.
    """
    half = size // 2
    empty = ((1 << size) - 1) ^ (black | white)
    low = empty & ((1 << half) - 1)
    high = empty ^ low
    bases = [(low, high)]
    if low.bit_count() % 2:
        bases = [(low ^ bit, high | bit) for bit in bits(low)]
        bases.extend((low | bit, high ^ bit) for bit in bits(high))
    seen = set()
    for left, right in bases:
        for count in range(max_swaps + 1):
            for a in combinations(bits(left), count):
                aa = sum(a)
                for b in combinations(bits(right), count):
                    bb = sum(b)
                    partition = left ^ aa ^ bb, right ^ aa ^ bb
                    if partition in seen or any(not p or p.bit_count() % 2 for p in partition):
                        continue
                    seen.add(partition)
                    yield tuple(tuple(bit.bit_length() - 1 for bit in bits(p)) for p in partition)


class SplitSearch:
    """Search depth-limited replies followed by independent exact small games."""

    def __init__(self, size, targets, *, max_states=500_000, max_swaps=0,
                 seconds=60, game_factory=LocalGame, cache=None):
        if size < 4 or size % 4:
            raise ValueError("inherited halves must have positive even size")
        self.size = size
        self.full = (1 << size) - 1
        self.targets = normalized_targets(size, targets)
        self.max_states = max_states
        self.max_swaps = max_swaps
        self.deadline = monotonic() + seconds
        self.game_factory = game_factory
        self.games = {}
        # Shared entries contain checked positive certificates or exact negative
        # decisions only, never a deadline-bound solver or a resource-limit result.
        self.shared_cache = {} if cache is None else cache
        self.states = {}
        self.stats = Counter()

    def budget(self):
        if monotonic() >= self.deadline:
            raise SearchLimit("structural search time exhausted")

    def child(self, size, targets):
        self.budget()
        targets = normalized_targets(size, targets)
        key = size, targets
        if key in self.games:
            self.stats["child_cache_hits"] += 1
            return self.games[key]
        if key in self.shared_cache:
            self.stats["shared_cache_hits"] += 1
            return self.shared_cache[key]
        game = self.game_factory(size, targets, self.max_states, deadline=self.deadline)
        self.stats["child_calls"] += 1
        try:
            safe = game.safe()
            self.stats["child_states"] += game.visited
        except SearchLimit:
            self.stats["child_unknown"] += 1
            self.games[key] = None
            return None
        # Only a successful construction needs a certificate.  Unsafe children
        # merely reject this particular split, never the original full game.
        self.games[key] = {"safe": safe, "game": game}
        if not safe:
            self.shared_cache[key] = {"safe": False}
        return self.games[key]

    def split(self, black, white):
        residual = normalized_targets(
            self.size, [t & ~black for t in self.targets if not t & white])
        if any(t.bit_count() < 2 for t in residual):
            return None
        for partition in candidate_partitions(self.size, black, white, max_swaps=self.max_swaps):
            self.budget()
            self.stats["partitions"] += 1
            masks = [sum(1 << c for c in cells) for cells in partition]
            fixed = [set(), set()]
            ambiguous = []
            for target in residual:
                choices = [(i, relabel_mask(target & mask, partition[i]))
                           for i, mask in enumerate(masks) if (target & mask).bit_count() >= 2]
                if not choices:
                    break
                if len(choices) == 1:
                    fixed[choices[0][0]].add(choices[0][1])
                else:
                    ambiguous.append(sorted(choices, key=lambda p: (-p[1].bit_count(), p)))
            else:
                answer = self.assign(partition, fixed, ambiguous, 0)
                if answer is not None:
                    return answer
        return None

    def assign(self, partition, requested, ambiguous, index):
        children = [self.child(len(cells), targets)
                    for cells, targets in zip(partition, requested, strict=True)]
        if any(child is None or not child["safe"] for child in children):
            return None
        if index < len(ambiguous):
            for side, target in ambiguous[index]:
                after = [targets.copy() for targets in requested]
                after[side].add(target)
                answer = self.assign(partition, after, ambiguous, index + 1)
                if answer is not None:
                    return answer
            return None
        components = []
        for cells, child in zip(partition, children, strict=True):
            if "certificate" not in child:
                rows = child["game"].certificate(True)
                checked = replay_local(len(cells), list(child["game"].targets), rows, True)
                child["certificate"] = {"targets": list(child["game"].targets),
                                        "defense": rows, "checked_states": checked}
                key = len(cells), tuple(child["game"].targets)
                self.shared_cache[key] = {"safe": True, "certificate": child["certificate"]}
            components.append({"cells": list(cells), "certificate": child["certificate"]})
        return {"type": "split", "components": components}

    def solve(self, depth=1, black=0, white=0):
        self.budget()
        key = black, white, depth
        if key in self.states:
            self.stats["state_cache_hits"] += 1
            return self.states[key]
        self.stats["states"] += 1
        if any(black & t == t for t in self.targets):
            return None
        if all(white & t for t in self.targets):
            return {"type": "blocked"}
        if any(not t & white and (t & ~black).bit_count() < 2 for t in self.targets):
            return None
        split = self.split(black, white)
        if split is not None:
            self.states[key] = split
            return split
        if not depth:
            self.states[key] = None
            return None
        empty = self.full ^ (black | white)
        replies = []
        ordered = sorted(bits(empty), key=lambda b: -sum(
            (self.size + 1) ** (t & black).bit_count() for t in self.targets
            if not t & white and t & b))
        for b in ordered:
            after = black | b
            if any(after & t == t for t in self.targets):
                self.states[key] = None
                return None
            live = [t for t in self.targets if not t & white]
            threats = {t & ~after for t in live if (t & ~after).bit_count() == 1}
            if len(threats) > 1:
                self.states[key] = None
                return None
            whites = threats or set(bits(empty ^ b))
            whites = sorted(whites, key=lambda w: (-sum(
                (self.size + 1) ** (t & after).bit_count() for t in live if t & w), w))
            for w in whites:
                child = self.solve(depth - 1, after, white | w)
                if child is not None:
                    replies.append({"black": b.bit_length() - 1,
                                    "white": w.bit_length() - 1, "next": child})
                    break
            else:
                self.states[key] = None
                return None
        result = {"type": "replies", "replies": sorted(replies, key=lambda row: row["black"])}
        self.states[key] = result
        return result


def static_split_defense(size, targets, *, game_factory=LocalGame, cache=None,
                         max_states=100_000, seconds=0.25):
    """Fast constructive prefilter; None/SearchLimit both mean use another oracle.

    ``cache`` may be retained across calls.  Its positive entries always contain
    replayed child certificates.  The returned object is compatible with the
    existing ``block_grouped.verify_defense`` and partial-coverage libraries.
    """
    search = SplitSearch(size, targets, game_factory=game_factory, cache=cache,
                         max_states=max_states, seconds=seconds, max_swaps=0)
    strategy = search.solve(0)
    if strategy is None:
        return None
    if strategy["type"] == "blocked":
        return {"targets": [], "defense": [], "checked_states": 1}
    return root_split_certificate(size, targets, strategy, expanded=True)


def static_split_allocations(size, targets):
    """All full-intersection allocations for the original two equal halves."""
    half = size // 2
    low = (1 << half) - 1
    options = []
    for target in normalized_targets(size, targets):
        choices = []
        for side, mask in ((0, target & low), (1, target >> half)):
            if mask.bit_count() >= 2:
                choices.append((side, mask))
        if not choices:
            return []
        options.append(choices)
    allocations = {}
    for choices in product(*options):
        sides = tuple(tuple(normalized_targets(half, [mask for s, mask in choices if s == side]))
                      for side in range(2))
        allocations[sides] = sides
    return list(allocations)


def refute_static_split(size, targets, *, game_factory=LocalGame, max_states=500_000):
    """Produce small attacks refuting every prescribed independent allocation.

    This is a negative certificate for the static 12+12 decomposition method,
    and intentionally says nothing about the full 24-cell game's value.
    """
    half = size // 2
    allocations = static_split_allocations(size, targets)
    rows = []
    for index, sides in enumerate(allocations):
        for side, local_targets in enumerate(sides):
            game = game_factory(half, local_targets, max_states)
            if game.safe():
                continue
            core = list(game.targets)
            for target in core.copy():
                smaller = [t for t in core if t != target]
                child = game_factory(half, smaller, max_states)
                if not child.safe():
                    core, game = smaller, child
            attack = game.certificate(False)
            checked = replay_local(half, list(game.targets), attack, False)
            rows.append({"allocation": index, "side": side, "targets": list(game.targets),
                         "attack": attack, "checked_states": checked})
            break
        else:
            return None
    result = {"format": "static-equal-split-refutation-v1", "size": size,
              "targets": list(targets), "allocations": len(allocations), "attacks": rows}
    verify_static_split_refutation(result)
    return result


def verify_static_split_refutation(proof):
    """Independently enumerate the assignments and replay the excluding attacks."""
    if proof.get("format") != "static-equal-split-refutation-v1":
        raise ValueError("invalid split refutation")
    size, targets = proof["size"], proof["targets"]
    if type(size) is not int or size < 4 or size % 4:
        raise ValueError("invalid equal split size")
    cells = [set(range(size // 2)), set(range(size // 2, size))]
    normalized = normalized_targets(size, targets)
    edges = [{i for i in range(size) if t >> i & 1} for t in normalized]
    options = [[(side, edge & component) for side, component in enumerate(cells)
                if len(edge & component) >= 2] for edge in edges]
    seen_allocations = {}
    for assignment in product(*options):
        families = []
        for side in range(2):
            edges_here = [frozenset(i - side * (size // 2) for i in edge)
                          for component, edge in assignment if component == side]
            minimal = {edge for edge in edges_here
                       if not any(other < edge for other in edges_here)}
            masks = tuple(sorted((sum(1 << i for i in edge) for edge in minimal),
                                 key=lambda t: (t.bit_count(), t)))
            families.append(masks)
        key = tuple(families)
        seen_allocations[key] = key
    allocations = list(seen_allocations)
    if proof["allocations"] != len(allocations) or len(proof["attacks"]) != len(allocations):
        raise ValueError("incomplete static split refutation")
    indices, checked = set(), 0
    for attack in proof["attacks"]:
        index, side = attack["allocation"], attack["side"]
        if index not in range(len(allocations)) or index in indices or side not in (0, 1):
            raise ValueError("duplicate or invalid allocation witness")
        indices.add(index)
        if not set(attack["targets"]) <= set(allocations[index][side]):
            raise ValueError("attack escapes its assigned obligations")
        count = replay_local(size // 2, attack["targets"], attack["attack"], False)
        if count != attack["checked_states"]:
            raise ValueError("split attack replay mismatch")
        checked += count
    return {"allocations": len(allocations), "checked_attack_states": checked}


def verify_structure(size, targets, strategy):
    """Check all adversarial moves and replay every independent leaf policy.

    This checker does not call the synthesis routines, their state pruning, or
    their target-allocation machinery.  Leaf protection is checked as set
    containment against every original live target.
    """
    targets = normalized_targets(size, targets)
    universe = frozenset(range(size))
    edges = [frozenset(i for i in universe if t >> i & 1) for t in targets]
    checked_children = {}
    stats = Counter()

    def visit(black, white, node):
        stats["tree_nodes"] += 1
        if black & white or len(black) != len(white):
            raise ValueError("invalid structural state")
        if any(edge <= black for edge in edges):
            raise ValueError("Black completed a target")
        live = [edge - black for edge in edges if not edge & white]
        if node["type"] == "blocked":
            if live:
                raise ValueError("false fully blocked leaf")
            return
        empty = universe - black - white
        if node["type"] == "split":
            stats["split_leaves"] += 1
            occupied, protected = set(), []
            for part in node["components"]:
                cells = part["cells"]
                if (not cells or len(cells) % 2 or len(cells) != len(set(cells))
                        or occupied.intersection(cells) or not set(cells) <= empty):
                    raise ValueError("invalid residual component partition")
                occupied.update(cells)
                certificate = part["certificate"]
                rows = certificate["defense"]
                cache_key = (len(cells), tuple(certificate["targets"]),
                             tuple(tuple(row) for row in rows))
                if cache_key not in checked_children:
                    checked_children[cache_key] = replay_local(
                        len(cells), certificate["targets"], rows, True)
                    stats["child_states"] += checked_children[cache_key]
                if checked_children[cache_key] != certificate["checked_states"]:
                    raise ValueError("child replay count mismatch")
                protected.extend(frozenset(cells[i] for i in range(len(cells)) if t >> i & 1)
                                 for t in certificate["targets"])
            if occupied != empty:
                raise ValueError("split does not cover exactly the remaining cells")
            if any(not any(protected_edge <= edge for protected_edge in protected)
                   for edge in live):
                raise ValueError("live target lacks a protected residual subset")
            return
        if node["type"] != "replies":
            raise ValueError("unknown structural node")
        replies = node["replies"]
        if len(replies) != len(empty) or {row["black"] for row in replies} != empty:
            raise ValueError("missing or duplicate black branch")
        for row in replies:
            b, w = row["black"], row["white"]
            if type(b) is not int or type(w) is not int or w not in empty - {b}:
                raise ValueError("occupied or invalid response")
            after = black | {b}
            if any(edge <= after for edge in edges):
                raise ValueError("Black wins before response")
            visit(after, white | {w}, row["next"])

    visit(frozenset(), frozenset(), strategy)
    stats["distinct_children"] = len(checked_children)
    return dict(stats)
