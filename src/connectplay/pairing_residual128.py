"""Independent Python-int replay for residual certificates up to 128 cells."""

from __future__ import annotations

import hashlib
import json

FORMAT128 = "residual-hypergraph-pairing128-v1"


def _sets(masks):
    return frozenset(
        frozenset(index for index in range(mask.bit_length()) if mask & (1 << index))
        for mask in masks
    )


def _minimal_dense(family) -> tuple[int, ...]:
    minimal = [edge for edge in family if not any(other < edge for other in family)]
    vertices = sorted(set().union(*minimal))
    dense = {vertex: index for index, vertex in enumerate(vertices)}
    return tuple(
        sorted(sum(1 << dense[vertex] for vertex in edge) for edge in minimal)
    )


def _raw_targets(size: int, targets) -> tuple[int, ...]:
    if not isinstance(targets, (list, tuple)) or any(
        type(mask) is not int or mask <= 0 or mask >> size for mask in targets
    ):
        raise ValueError("invalid pairing128 targets")
    return tuple(targets)


def raw_targets_sha256(targets) -> str:
    """Hash an ordered physical target-mask list without canonical relabeling."""
    return hashlib.sha256(
        json.dumps(list(targets), separators=(",", ":")).encode()
    ).hexdigest()


def _targets(size: int, targets) -> tuple[int, ...]:
    return _minimal_dense(_sets(_raw_targets(size, targets)))


def _potential_safe(empty_count: int, edges: tuple[int, ...]) -> bool:
    family = _sets(edges)
    if not family:
        return True
    if frozenset() in family:
        return False
    exponent = max(map(len, family))
    weights = {edge: 1 << (exponent - len(edge)) for edge in family}
    total = sum(weights.values())
    if empty_count % 2 == 0:
        active = set().union(*family)
        total += max(
            sum(weight for edge, weight in weights.items() if vertex in edge)
            for vertex in active
        )
    return total < 1 << exponent


def _verify_pairs(empty_count: int, edges, pairs) -> None:
    if not isinstance(pairs, (list, tuple)):
        raise ValueError("invalid pairing128 leaf")
    family = _sets(edges)
    active = set().union(*family)
    used: set[int] = set()
    checked = []
    for row in pairs:
        if (
            not isinstance(row, (list, tuple))
            or len(row) != 2
            or any(type(cell) is not int for cell in row)
        ):
            raise ValueError("invalid pairing128 row")
        pair = set(row)
        if (
            len(pair) != 2
            or not pair <= active
            or pair & used
            or any(not 0 <= cell < empty_count for cell in pair)
        ):
            raise ValueError("unavailable or overlapping pairing128 cells")
        used.update(pair)
        checked.append(pair)
    if any(not any(pair <= edge for pair in checked) for edge in family):
        raise ValueError("pairing128 leaf leaves a target uncovered")


def replay_pairing_residual128(
    size: int, targets, certificate: dict, defender: bool, *, stats: dict | None = None
) -> int:
    """Replay every opponent branch using sets and arbitrary precision integers."""
    if type(size) is not int or not 2 <= size <= 128 or size % 2:
        raise ValueError("pairing128 proof needs an even board of 2 to 128 cells")
    if type(defender) is not bool:
        raise ValueError("invalid pairing128 proof side")
    raw_root = _raw_targets(size, targets)
    root = _minimal_dense(_sets(raw_root))
    certificate_targets = (
        certificate.get("targets") if isinstance(certificate, dict) else None
    )
    if (
        not isinstance(certificate, dict)
        or certificate.get("format") != FORMAT128
        or certificate.get("size") != size
        or certificate.get("defender") is not defender
        or _raw_targets(size, certificate_targets) != raw_root
        or certificate.get("raw_targets_sha256")
        != raw_targets_sha256(raw_root)
    ):
        raise ValueError("pairing128 proof identity mismatch")

    tables = {}
    for field in ("choices", "pairing_leaves"):
        rows = certificate.get(field)
        if not isinstance(rows, list):
            raise ValueError("missing pairing128 proof rows")
        table = tables[field] = {}
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                raise ValueError("invalid pairing128 proof row")
            count, edges, value = row
            if type(count) is not int or not 0 < count <= size:
                raise ValueError("invalid pairing128 residual count")
            canonical = _targets(count, edges)
            if not canonical or tuple(edges) != canonical:
                raise ValueError("noncanonical or terminal pairing128 state")
            key = count, canonical
            if key in table:
                raise ValueError("duplicate pairing128 proof state")
            if field == "choices":
                if (count % 2 == 0) == defender:
                    raise ValueError("pairing128 choice is recorded for the wrong side")
                active = set().union(*_sets(edges))
                if type(value) is not int or (
                    value not in active
                    and not (value == -1 and len(active) < count)
                ):
                    raise ValueError("pairing128 choice is unavailable")
            else:
                if not defender:
                    raise ValueError("an attack cannot use a pairing128 safe leaf")
                _verify_pairs(count, edges, value)
            table[key] = value

    choices, leaves = tables["choices"], tables["pairing_leaves"]
    if choices.keys() & leaves.keys():
        raise ValueError("pairing128 state is both a choice and a leaf")
    seen: set[tuple[int, tuple[int, ...]]] = set()
    used_choices: set[tuple[int, tuple[int, ...]]] = set()
    used_leaves: set[tuple[int, tuple[int, ...]]] = set()
    potential_leaves = 0

    def visit(count: int, edges: tuple[int, ...]) -> None:
        nonlocal potential_leaves
        key = count, edges
        if key in seen:
            return
        seen.add(key)
        if 0 in edges:
            if defender:
                raise ValueError("Maker completed a pairing128 target")
            return
        if not edges:
            if not defender:
                raise ValueError("pairing128 attack reached an empty family")
            return
        if count <= 0:
            raise ValueError("pairing128 board exhausted before a terminal")
        family = _sets(edges)
        active = set().union(*family)
        if len(active) > count:
            raise ValueError("too many pairing128 active cells")
        if _potential_safe(count, edges):
            if not defender:
                raise ValueError("pairing128 attack reached a potential defense")
            potential_leaves += 1
            return
        if key in leaves:
            used_leaves.add(key)
            return
        maker_turn = count % 2 == 0
        if maker_turn != defender:
            if key not in choices:
                raise ValueError("missing pairing128 strategy choice")
            used_choices.add(key)
            moves = [choices[key]]
        else:
            moves = sorted(active)
            if len(active) < count:
                moves.append(-1)
        for move in moves:
            if maker_turn:
                after = frozenset(edge - {move} for edge in family)
            else:
                after = frozenset(edge for edge in family if move not in edge)
            visit(count - 1, _minimal_dense(after))

    visit(size, root)
    if used_choices != choices.keys() or used_leaves != leaves.keys():
        raise ValueError("unreachable pairing128 proof row")
    if stats is not None:
        stats.update(
            states=len(seen),
            choices=len(used_choices),
            pairing_leaves=len(used_leaves),
            potential_leaves=potential_leaves,
        )
    return len(seen)
