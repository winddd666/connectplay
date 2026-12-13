"""Check disjoint residual component proofs with explicit neutral-cell accounting.

Every component receives an even local board and a Maker-first safe strategy.
An odd active component consumes one distinct real neutral cell. The remaining
neutral cells can be paired; on Breaker's turn one is first consumed to leave
an even number. All component strategies are then played in immediate reply to
Maker within the component Maker chose. Child proofs are recursively replayed,
and strictly smaller local board sizes make their shared proof DAG acyclic.
"""

from connectplay.pairing_residual import verify_pairing
from connectplay.wide_residual import _family, _normalize, _validated_targets, potential_safe

FORMAT = "residual-hypergraph-components64-v1"


def connected_components(edges):
    """Bit-mask component proposal; it is not trusted by the set-based checker."""
    edges = tuple(edges)
    active = 0
    for edge in edges:
        if type(edge) is not int or edge <= 0 or edge >> 64:
            raise ValueError("component detection needs positive 64-bit masks")
        active |= edge
    remaining, parts = active, []
    while remaining:
        component = remaining & -remaining
        while True:
            extended = component
            for edge in edges:
                if edge & component:
                    extended |= edge
            if extended == component:
                break
            component = extended
        parts.append(component)
        remaining &= ~component
    return tuple(sorted(parts))


def component_subgames(empty_count, edges, parts):
    """Independently validate the partition and its actual neutral-cell demand."""
    if type(empty_count) is not int or not 0 < empty_count <= 64:
        raise ValueError("invalid component board size")
    if (not isinstance(edges, (list, tuple)) or any(
            type(edge) is not int or edge <= 0 or edge >> empty_count for edge in edges)):
        raise ValueError("invalid component target masks")
    if (not isinstance(parts, (list, tuple)) or len(parts) < 2 or any(
            type(part) is not int or part <= 0 or part >> empty_count for part in parts)):
        raise ValueError("a component leaf must contain at least two nonempty parts")
    family = _family(edges)
    active = set().union(*family)
    used, subgames = set(), []
    memberships = {edge: 0 for edge in family}
    for mask in parts:
        cells = frozenset(i for i in range(empty_count) if mask & (1 << i))
        if not cells <= active or cells & used:
            raise ValueError("components overlap or use nonactive cells")
        used.update(cells)
        local = frozenset(edge for edge in family if edge <= cells)
        if not local or set().union(*local) != cells:
            raise ValueError("a component contains cells outside its full target support")
        for edge in local:
            memberships[edge] += 1
        count = len(cells) + len(cells) % 2
        if count >= empty_count:
            raise ValueError("component proof does not strictly decrease the board size")
        subgames.append((count, _normalize(local)))
    if used != active or any(value != 1 for value in memberships.values()):
        raise ValueError("a live target crosses components or is unassigned")
    # This accounts for distinct real neutral cells, without inventing passes.
    if sum(count for count, _ in subgames) > empty_count:
        raise ValueError("insufficient real neutral cells for the odd components")
    return tuple(subgames)


def replay_component_residual(size, targets, certificate, defender, *, stats=None):
    """Replay all opponent moves and validate every reached symbolic leaf."""
    if type(size) is not int or not 2 <= size <= 64 or size % 2:
        raise ValueError("component proof needs an even board of 2 to 64 cells")
    if type(defender) is not bool:
        raise ValueError("invalid proof side")
    root = _validated_targets(size, targets)
    if (not isinstance(certificate, dict) or certificate.get("format") != FORMAT
            or type(certificate.get("size")) is not int or certificate.get("size") != size
            or certificate.get("defender") is not defender):
        raise ValueError("component proof identity mismatch")
    if _validated_targets(size, certificate.get("targets")) != root:
        raise ValueError("component proof target mismatch")
    tables = {}
    for field in ("choices", "pairing_leaves", "component_leaves"):
        rows = certificate.get(field)
        if not isinstance(rows, list):
            raise ValueError("missing component proof rows")
        table = tables[field] = {}
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                raise ValueError("invalid component proof row")
            count, edges, value = row
            if type(count) is not int or not 0 < count <= size:
                raise ValueError("invalid residual empty-cell count")
            canonical = _validated_targets(count, edges)
            if not canonical or tuple(edges) != canonical:
                raise ValueError("noncanonical or terminal component state")
            key = count, canonical
            if key in table:
                raise ValueError("duplicate component proof state")
            if field == "choices":
                if (count % 2 == 0) == defender:
                    raise ValueError("choice recorded for the wrong side")
                active = set().union(*_family(edges))
                if type(value) is not int or (value not in active and not (
                        value == -1 and len(active) < count)):
                    raise ValueError("choice is not an available cell")
            else:
                if not defender:
                    raise ValueError("an attack cannot claim a safe structural leaf")
                if field == "pairing_leaves":
                    verify_pairing(count, edges, value)
                else:
                    component_subgames(count, edges, value)
            table[key] = value
    choices, leaves, components = (tables["choices"], tables["pairing_leaves"],
                                  tables["component_leaves"])
    if (choices.keys() & leaves.keys() or choices.keys() & components.keys()
            or leaves.keys() & components.keys()):
        raise ValueError("state has conflicting choice or structural leaf rows")
    seen, used_choices, used_leaves, used_components = set(), set(), set(), set()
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
        if key in components:
            used_components.add(key)
            for local_count, local_edges in component_subgames(count, edges, components[key]):
                visit(local_count, local_edges)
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
    if (used_choices != choices.keys() or used_leaves != leaves.keys()
            or used_components != components.keys()):
        raise ValueError("unreachable residual proof row")
    if stats is not None:
        stats.update(states=len(seen), pairing_leaves=len(used_leaves),
                     component_leaves=len(used_components),
                     potential_leaves=potential_count, choices=len(used_choices))
    return len(seen)
