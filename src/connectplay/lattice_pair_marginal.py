"""Two-site translation-consistent relaxations for exact lattice covers."""

from collections import Counter
from itertools import product

import z3

from connectplay.game import DIRECTIONS
from connectplay.lattice_cover import LatticeTiling


def raw_intersection_templates(cells, lattice, k=7):
    tiling = LatticeTiling(tuple(map(tuple, cells)), tuple(lattice))
    templates = []
    for start, direction in product(tiling.cells, DIRECTIONS):
        parts = {}
        for offset in range(k):
            point = (start[0] + offset * direction[0],
                     start[1] + offset * direction[1])
            tile, _, cell = tiling.locate(point)
            parts[tile] = parts.get(tile, 0) | 1 << cell
        templates.append(tuple(
            (tile, mask) for tile, mask in sorted(parts.items())
            if mask.bit_count() >= 2
        ))
    if len(templates) != 48 or any(not row for row in templates):
        raise ValueError("pair marginals require 48 protectable line orbits")
    return tuple(templates)


def enumerate_capacity_signatures(system):
    """Enumerate the full attack-relaxed, upward-closed capacity-48 alphabet."""
    masks = system["variables"]
    variables = {mask: z3.Bool(f"signature_{index}")
                 for index, mask in enumerate(masks)}
    solver = z3.Solver()
    for smaller in masks:
        for larger in masks:
            if smaller != larger and smaller & larger == smaller:
                solver.add(z3.Implies(variables[smaller], variables[larger]))
    for attack in system["attacks"]:
        solver.add(z3.Or([z3.Not(variables[mask]) for mask in attack]))
    multiplicities = Counter(mask for line in system["lines"] for mask in line)
    solver.add(z3.Sum([
        count * z3.If(variables[mask], 1, 0)
        for mask, count in multiplicities.items()
    ]) == 48)
    signatures = []
    while solver.check() == z3.sat:
        model = solver.model()
        signature = 0
        values = []
        for index, mask in enumerate(masks):
            selected = z3.is_true(model.eval(variables[mask], model_completion=True))
            if selected:
                signature |= 1 << index
            values.append(variables[mask] != z3.BoolVal(selected))
        signatures.append(signature)
        solver.add(z3.Or(values))
    signatures.sort()
    return tuple(signatures)


def pair_conflicts(templates, masks, displacement):
    positions = {mask: index for index, mask in enumerate(masks)}
    dx, dy = displacement
    conflicts = set()
    for template in templates:
        for left_tile, left_mask in template:
            for right_tile, right_mask in template:
                if (right_tile[0] - left_tile[0], right_tile[1] - left_tile[1]) == (dx, dy):
                    conflicts.add((positions[left_mask], positions[right_mask]))
    return tuple(sorted(conflicts))


def _strong_components(adjacency):
    size = len(adjacency)
    reverse = [[] for _ in range(size)]
    for left, targets in enumerate(adjacency):
        for right in targets:
            reverse[right].append(left)
    seen = set()
    order = []

    def visit(vertex):
        seen.add(vertex)
        for neighbor in adjacency[vertex]:
            if neighbor not in seen:
                visit(neighbor)
        order.append(vertex)

    for vertex in range(size):
        if vertex not in seen:
            visit(vertex)
    components = []
    seen.clear()

    def collect(vertex, component):
        seen.add(vertex)
        component.append(vertex)
        for neighbor in reverse[vertex]:
            if neighbor not in seen:
                collect(neighbor, component)

    for vertex in reversed(order):
        if vertex not in seen:
            component = []
            collect(vertex, component)
            components.append(tuple(sorted(component)))
    return tuple(components)


def cyclic_edges(signatures, conflicts):
    """Edges outside a directed cycle cannot carry stationary pair mass."""
    all_targets = (1 << len(signatures)) - 1
    covers = []
    width = max(
        max((signature.bit_length() for signature in signatures), default=0),
        max((max(pair) + 1 for pair in conflicts), default=0),
    )
    for mask_index in range(width):
        bits = 0
        for signature_index, signature in enumerate(signatures):
            if signature >> mask_index & 1:
                bits |= 1 << signature_index
        covers.append(bits)
    adjacency_bits = []
    for signature in signatures:
        forbidden = 0
        for left_mask, right_mask in conflicts:
            if signature >> left_mask & 1:
                forbidden |= covers[right_mask]
        adjacency_bits.append(all_targets & ~forbidden)
    adjacency = [tuple(index for index in range(len(signatures))
                       if bits >> index & 1) for bits in adjacency_bits]
    components = _strong_components(adjacency)
    component_of = {vertex: component_index
                    for component_index, component in enumerate(components)
                    for vertex in component}
    cyclic = set()
    for component in components:
        if len(component) > 1:
            cyclic.update(component)
        elif component[0] in adjacency[component[0]]:
            cyclic.add(component[0])
    return tuple(
        (left, right)
        for left, targets in enumerate(adjacency)
        for right in targets
        if (left in cyclic and right in cyclic
            and component_of[left] == component_of[right])
    )


def solve_pair_marginal(masks, templates, signatures, displacements, *, timeout_ms=30_000):
    if not signatures:
        return {"status": "pair_infeasible", "one_site_values": [],
                "pair_edges": {}, "transport_variables": {},
                "active_signatures": 0, "conflicts": {}}
    positions = {mask: index for index, mask in enumerate(masks)}
    line_counts = []
    for template in templates:
        counts = Counter(positions[mask] for _, mask in template)
        coefficients = [sum(count for mask_index, count in counts.items()
                            if signature >> mask_index & 1)
                        for signature in signatures]
        line_counts.append(coefficients)
    edge_records = {}
    conflict_records = {}
    for displacement in displacements:
        conflicts = pair_conflicts(templates, masks, displacement)
        edges = cyclic_edges(signatures, conflicts)
        conflict_records[displacement] = conflicts
        edge_records[displacement] = edges
    active = set(range(len(signatures)))
    for edges in edge_records.values():
        active &= {left for left, _ in edges} & {right for _, right in edges}

    one_site = [z3.Real(f"p_{index}") for index in range(len(signatures))]
    solver = z3.Solver()
    solver.set(timeout=timeout_ms)
    solver.add([value >= 0 for value in one_site])
    solver.add(z3.Sum(one_site) == 1)
    for index, value in enumerate(one_site):
        if index not in active:
            solver.add(value == 0)
    for coefficients in line_counts:
        solver.add(z3.Sum([
            coefficient * one_site[index]
            for index, coefficient in enumerate(coefficients) if coefficient
        ]) == 1)
    transport_variables = {}
    for displacement in displacements:
        edges = tuple((left, right) for left, right in edge_records[displacement]
                      if left in active and right in active)
        self_loops = {left for left, right in edges if left == right}
        if active <= self_loops:
            transport_variables[displacement] = 0
            continue
        outgoing = [[] for _ in signatures]
        incoming = [[] for _ in signatures]
        for edge_index, (left, right) in enumerate(edges):
            variable = z3.Real(
                f"q_{displacement[0]}_{displacement[1]}_{edge_index}"
            )
            solver.add(variable >= 0)
            outgoing[left].append(variable)
            incoming[right].append(variable)
        transport_variables[displacement] = len(edges)
        for index in range(len(signatures)):
            solver.add(z3.Sum(outgoing[index]) == one_site[index])
            solver.add(z3.Sum(incoming[index]) == one_site[index])
    verdict = solver.check()
    if verdict == z3.unsat:
        status = "pair_infeasible"
        values = []
    elif verdict == z3.sat:
        status = "pair_feasible"
        model = solver.model()
        values = []
        for index, value in enumerate(one_site):
            exact = z3.simplify(model.eval(value, model_completion=True))
            if not z3.is_rational_value(exact):
                raise ValueError("pair LP returned a non-rational marginal")
            values.append([
                index, exact.numerator_as_long(), exact.denominator_as_long()
            ])
    else:
        status = "pair_unknown"
        values = []
    return {
        "status": status,
        "one_site_values": values,
        "line_coefficients": line_counts,
        "pair_edges": {f"{dx},{dy}": len(edge_records[dx, dy])
                       for dx, dy in displacements},
        "transport_variables": {f"{dx},{dy}": transport_variables[dx, dy]
                                for dx, dy in displacements},
        "active_signatures": len(active),
        "conflicts": {f"{dx},{dy}": len(conflict_records[dx, dy])
                      for dx, dy in displacements},
    }
