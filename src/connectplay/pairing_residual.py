"""Residual proof leaves certified by disjoint pairs, with an independent replay.

If every live target contains a whole pair, Breaker answers a move in an
untouched pair by taking its mate. A move in a broken pair or outside the
pairing permits any legal reply. Breaker moving first can take any available
cell, then use the same rule on the surviving pairs. Thus such a leaf is safe
for either turn parity. Finding no pairing is not a statement about the game.
"""

from itertools import combinations
from time import monotonic

from connectplay.wide_residual import _family, _normalize, _validated_targets, potential_safe

FORMAT = "residual-hypergraph-pairing64-v1"


def find_pairing(edges, *, max_nodes=128, stats=None):
    """Bounded bit-mask matching search; return pairs or None without an upper bound."""
    if type(max_nodes) is not int or max_nodes < 0:
        raise ValueError("pairing search needs a nonnegative integer budget")
    edges = tuple(edges)
    if any(type(edge) is not int or edge < 0 or edge >> 64 for edge in edges):
        raise ValueError("pairing search needs 64-bit target masks")
    visited = 0

    def visit(remaining, used):
        nonlocal visited
        if not remaining:
            return ()
        if visited >= max_nodes:
            return None
        visited += 1
        edge = min(remaining, key=lambda value: ((value & ~used).bit_count(), value))
        available = edge & ~used
        if available.bit_count() < 2:
            return None
        vertices = [i for i in range(available.bit_length()) if available & (1 << i)]
        candidates = []
        for a, b in combinations(vertices, 2):
            pair = (1 << a) | (1 << b)
            covered = sum(value & pair == pair for value in remaining)
            candidates.append((-covered, a, b, pair))
        for _, a, b, pair in sorted(candidates):
            child = visit(tuple(value for value in remaining if value & pair != pair),
                          used | pair)
            if child is not None:
                return ((a, b), *child)
        return None

    answer = visit(tuple(sorted(set(edges))), 0)
    if stats is not None:
        stats["nodes"] = visited
        stats["budget_exhausted"] = answer is None and visited >= max_nodes
    return answer


def verify_pairing(empty_count, edges, pairs):
    """Check the leaf using sets, without calling the bit-mask matching search."""
    if type(empty_count) is not int or not 0 < empty_count <= 64:
        raise ValueError("invalid pairing board size")
    if not isinstance(pairs, (list, tuple)):
        raise ValueError("invalid pairing rows")
    if not isinstance(edges, (list, tuple)) or any(
        type(edge) is not int or edge < 0 or edge >> empty_count for edge in edges
    ):
        raise ValueError("pairing target outside the residual board")
    family = _family(edges)
    active = set().union(*family)
    used, checked = set(), []
    for pair in pairs:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(type(vertex) is not int for vertex in pair)):
            raise ValueError("a pairing row must contain two integer cells")
        cells = set(pair)
        if len(cells) != 2 or not cells <= active or cells & used:
            raise ValueError("pairing cells are unavailable or not disjoint")
        used.update(cells)
        checked.append(cells)
    if any(not any(pair <= edge for pair in checked) for edge in family):
        raise ValueError("pairing leaves a live target uncovered")
    return True


def replay_pairing_residual(size, targets, certificate, defender, *, stats=None):
    """Replay all opponent moves and validate every reached symbolic leaf."""
    if type(size) is not int or not 2 <= size <= 64 or size % 2:
        raise ValueError("pairing proof needs an even board of 2 to 64 cells")
    if type(defender) is not bool:
        raise ValueError("invalid proof side")
    root = _validated_targets(size, targets)
    if (not isinstance(certificate, dict) or certificate.get("format") != FORMAT
            or certificate.get("size") != size or certificate.get("defender") is not defender):
        raise ValueError("pairing proof identity mismatch")
    if _validated_targets(size, certificate.get("targets")) != root:
        raise ValueError("pairing proof target mismatch")
    tables = {}
    for field in ("choices", "pairing_leaves"):
        rows = certificate.get(field)
        if not isinstance(rows, list):
            raise ValueError("missing pairing proof rows")
        table = tables[field] = {}
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                raise ValueError("invalid pairing proof row")
            count, edges, value = row
            if type(count) is not int or not 0 < count <= size:
                raise ValueError("invalid residual empty-cell count")
            canonical = _validated_targets(count, edges)
            if not canonical or tuple(edges) != canonical:
                raise ValueError("noncanonical or terminal pairing state")
            key = count, canonical
            if key in table:
                raise ValueError("duplicate pairing proof state")
            if field == "choices":
                if (count % 2 == 0) == defender:
                    raise ValueError("choice recorded for the wrong side")
                active = set().union(*_family(edges))
                if type(value) is not int or (value not in active and not (
                        value == -1 and len(active) < count)):
                    raise ValueError("choice is not an available cell")
            else:
                if not defender:
                    raise ValueError("an attack cannot claim a safe pairing leaf")
                verify_pairing(count, edges, value)
            table[key] = value
    choices, leaves = tables["choices"], tables["pairing_leaves"]
    if choices.keys() & leaves.keys():
        raise ValueError("state has both a choice and a pairing leaf")
    seen, used_choices, used_leaves = set(), set(), set()
    potential_count = 0

    def visit(count, edges):
        nonlocal potential_count
        key = count, edges
        if key in seen:
            return
        seen.add(key)
        if 0 in edges:
            if defender:
                raise ValueError("Maker completed a residual target")
            return
        if not edges:
            if not defender:
                raise ValueError("attack reached an empty target family")
            return
        if count <= 0:
            raise ValueError("nonterminal exhausted board")
        family = _family(edges)
        active = set().union(*family)
        if len(active) > count:
            raise ValueError("too many active cells")
        if potential_safe(count, edges):
            if not defender:
                raise ValueError("attack reached a potential defense")
            potential_count += 1
            return
        if key in leaves:
            used_leaves.add(key)
            return
        maker = count % 2 == 0
        if maker != defender:
            if key not in choices:
                raise ValueError("missing residual proof choice")
            used_choices.add(key)
            moves = [choices[key]]
        else:
            moves = sorted(active)
            if len(active) < count:
                moves.append(-1)
        for move in moves:
            after = (frozenset(edge - {move} for edge in family) if maker else
                     frozenset(edge for edge in family if move not in edge))
            visit(count - 1, _normalize(after))

    visit(size, root)
    if used_choices != choices.keys() or used_leaves != leaves.keys():
        raise ValueError("unreachable residual proof row")
    if stats is not None:
        stats.update(states=len(seen), pairing_leaves=len(used_leaves),
                     potential_leaves=potential_count, choices=len(used_choices))
    return len(seen)


def compress_defense(size, targets, original, *, pairing_nodes=128,
                     max_states=5_000_000, deadline=None):
    """Retain old winning replies and truncate at independently checkable leaves.

    This function does not establish the result: callers must run the separate
    replay on its output. It never solves an unknown game or trusts an omitted
    opponent move. Original choices that become unreachable are not copied.
    """
    root = _validated_targets(size, targets)
    if (original.get("size") != size or original.get("defender") is not True
            or _validated_targets(size, original.get("targets")) != root
            or original.get("format") not in {
                "residual-hypergraph-v1", "residual-hypergraph-potential64-v1"}):
        raise ValueError("unsupported source defense identity")
    old = {}
    for count, edges, move in original["choices"]:
        key = count, tuple(edges)
        if key in old:
            raise ValueError("duplicate source choice")
        old[key] = move
    seen, choices, leaves = set(), [], []

    def visit(count, edges):
        key = count, edges
        if key in seen:
            return
        if len(seen) >= max_states or (deadline is not None and monotonic() >= deadline):
            raise TimeoutError("proof conversion budget exhausted")
        seen.add(key)
        if not edges:
            return
        if 0 in edges:
            raise ValueError("source defense permits a completed target")
        if potential_safe(count, edges):
            return
        pairs = find_pairing(edges, max_nodes=pairing_nodes)
        if pairs is not None:
            leaves.append([count, list(edges), [list(pair) for pair in pairs]])
            return
        maker = count % 2 == 0
        family = _family(edges)
        active = set().union(*family)
        if maker:
            moves = sorted(active)
            if len(active) < count:
                moves.append(-1)
        else:
            move = old[key]
            if type(move) is not int or (move not in active and not (
                    move == -1 and len(active) < count)):
                raise ValueError("source defense uses an unavailable cell")
            choices.append([count, list(edges), move])
            moves = [move]
        for move in moves:
            after = (frozenset(edge - {move} for edge in family) if maker else
                     frozenset(edge for edge in family if move not in edge))
            visit(count - 1, _normalize(after))

    visit(size, root)
    return {"format": FORMAT, "size": size, "targets": list(targets), "defender": True,
            "choices": choices, "pairing_leaves": leaves}
