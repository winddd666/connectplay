"""Zero-Trust independent BLACK attack DAG verifier & Z^2 slanted-strip geometry auditor.

Pure Python, arbitrary-precision bitmasks, zero solver trust, zero game reductions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

# Rules-v1 canonical undirected directions (docs/RULES.md)
RULES_V1_DIRS = ((1, 0), (0, 1), (1, 1), (1, -1))
# Slanted-strip oriented directions (increasing r = x - 2y): H, D+, V, D-
STRIP_DIRS = ((1, 0), (-1, -1), (0, -1), (1, -1))


@dataclass(frozen=True)
class Plan:
    black: int   # cells that must already be Black before this node
    free: int    # cells that must still be empty before this node
    depth: int   # worst-case number of Black moves from this node to terminal
    edges: int   # bitmask of edge indices used in this sub-DAG


def verify_dag(edges: Sequence[int], rows: Sequence[Sequence[int]]) -> Plan:
    """Bottom-up (B, F) implication check generalized to arbitrary-precision int masks.

    Each row is either:
      - Leaf:     [move_v, -1 - edge_idx]
      - Internal: [move_v, child_0, child_1, ...]
    """
    if not rows:
        raise ValueError("empty DAG")
    n_edges = len(edges)
    plans: list[Plan] = []
    for idx, row in enumerate(rows):
        if len(row) < 2 or row[0] < 0:
            raise ValueError(f"row {idx}: invalid move or arity: {row}")
        v = row[0]
        x = 1 << v
        if row[1] < 0:
            j = -1 - row[1]
            if len(row) != 2 or not (0 <= j < n_edges):
                raise ValueError(f"row {idx}: invalid terminal edge index {j} (n_edges={n_edges})")
            if not (edges[j] & x):
                raise ValueError(f"row {idx}: move {v} not in terminal edge {j}")
            plans.append(Plan(black=edges[j] ^ x, free=x, depth=1, edges=1 << j))
            continue

        required = 0
        used = 0
        free = x
        common: int | None = None
        depth = 0
        for c in row[1:]:
            if not (0 <= c < len(plans)):
                raise ValueError(f"row {idx}: invalid child id {c} (have {len(plans)})")
            child = plans[c]
            if child.free & x:
                raise ValueError(f"row {idx}: move {v} reused as empty cell in child {c}")
            common = child.free if common is None else (common & child.free)
            required |= child.black
            free |= child.free
            used |= child.edges
            if child.depth > depth:
                depth = child.depth
        if common is None or common != 0:
            raise ValueError(
                f"row {idx}: White reply hits all children (common mask={common})"
            )
        req_before = required & ~x
        if req_before & free:
            raise ValueError(
                f"row {idx}: conflicting cell requirements (black & free != 0)"
            )
        plans.append(Plan(black=req_before, free=free, depth=depth + 1, edges=used))

    root = plans[-1]
    if root.black != 0:
        raise ValueError(f"root requires pre-existing Black cells: {root.black:#x}")
    return root


def mask_to_vertices(mask: int) -> list[int]:
    out = []
    while mask:
        lsb = mask & -mask
        out.append(lsb.bit_length() - 1)
        mask ^= lsb
    return out


def vertex_to_xy(v: int, width: int = 12, *, shift: bool = True) -> tuple[int, int]:
    """Reconstruct physical (x, y) in Z^2 from vertex id v = width * t + r."""
    t, r = divmod(v, width)
    y = t - (r // 2) if shift else t
    x = r + 2 * y
    assert x - 2 * y == r and 0 <= r < width
    return (x, y)


def is_subset_of_rules_v1_seven(points: Iterable[tuple[int, int]]) -> tuple[bool, tuple[int, int] | None]:
    """Check if a nonempty finite set of Z^2 points is a subset of some rules-v1 7-in-a-row line."""
    pts = sorted(set(points))
    if not pts:
        return False, None
    if len(pts) == 1:
        return True, RULES_V1_DIRS[0]
    if len(pts) > 7:
        return False, None
    p0 = pts[0]
    for dx, dy in RULES_V1_DIRS:
        ks = []
        ok = True
        for x, y in pts:
            rx, ry = x - p0[0], y - p0[1]
            if dx != 0:
                if rx % dx != 0:
                    ok = False
                    break
                k = rx // dx
                if k * dy != ry:
                    ok = False
                    break
            else:
                if rx != 0 or ry % dy != 0:
                    ok = False
                    break
                k = ry // dy
            ks.append(k)
        if ok and (max(ks) - min(ks) <= 6):
            return True, (dx, dy)
    return False, None


def build_strip_edges(
    model: Sequence[Iterable[Iterable[int]]],
    length: int,
    width: int = 12,
    *,
    shift: bool = True,
    cyclic: bool = False,
) -> list[int]:
    """Independently generate window edge masks for a 4-direction width-W strip model."""
    if shift and cyclic:
        raise ValueError("cannot set both shift=True and cyclic=True")
    edges: list[int] = []
    # Generous y range so no valid open-window edge is ever missed
    y_min = -width - 10
    y_max = length + width + 10
    for y in range(y_min, y_max):
        for (dx, dy), family in zip(STRIP_DIRS, model, strict=True):
            dr = dx - 2 * dy
            for part in sorted(sorted(p) for p in family):
                if cyclic and not (0 <= y < length):
                    continue
                mask = 0
                ok = True
                for i, r in enumerate(part):
                    if not (0 <= r < width):
                        raise ValueError(f"residue {r} out of range 0..{width - 1}")
                    if r != part[0] + i * dr:
                        raise ValueError(f"nonconsecutive residue pattern {part} for dir {(dx, dy)}")
                    t = y + i * dy + (r // 2 if shift else 0)
                    if cyclic:
                        t %= length
                    if not (0 <= t < length):
                        ok = False
                        break
                    mask |= 1 << (width * t + r)
                if ok:
                    edges.append(mask)
    return edges


def audit_open_strip_black_dag(
    edges: Sequence[int],
    rows: Sequence[Sequence[int]],
    *,
    length: int,
    width: int = 12,
    shift: bool = True,
    expected_edges: Sequence[int] | None = None,
) -> dict:
    """Full zero-trust audit of a claimed OPEN finite-window BLACK attack DAG."""
    plan = verify_dag(edges, rows)

    used_edge_indices = mask_to_vertices(plan.edges)
    used_vertices = mask_to_vertices(plan.free)

    # Check every vertex is strictly inside [0, width * length)
    max_v = width * length
    for v in used_vertices:
        if not (0 <= v < max_v):
            raise ValueError(f"vertex {v} outside open window [0, {max_v})")

    # Check every used edge is a true subset of a physical rules-v1 7-in-a-row line in S_0
    physical_edges = []
    for j in used_edge_indices:
        vs = mask_to_vertices(edges[j])
        if len(vs) < 2:
            raise ValueError(f"used edge {j} has <2 cells: {vs}")
        pts = [vertex_to_xy(v, width=width, shift=shift) for v in vs]
        for x, y in pts:
            r = x - 2 * y
            if not (0 <= r < width):
                raise ValueError(f"edge {j} point {(x, y)} outside S_0")
        ok, d = is_subset_of_rules_v1_seven(pts)
        if not ok:
            raise ValueError(f"used edge {j} points {pts} NOT subset of any rules-v1 7-in-a-row!")
        physical_edges.append((j, d, pts))

    # Verify edge list against independently reconstructed model edges if supplied
    if expected_edges is not None:
        exp_set = set(expected_edges)
        for j in used_edge_indices:
            if edges[j] not in exp_set:
                raise ValueError(f"used edge {j} (mask={edges[j]:#x}) not in expected model edges!")

    return {
        "verdict": "VERIFIED_OPEN_BLACK",
        "refutes_infinite_strip": True,
        "dag_nodes": len(rows),
        "used_edges": len(used_edge_indices),
        "used_cells": len(used_vertices),
        "max_black_moves": plan.depth,
        "first_move_v": rows[-1][0],
        "first_move_xy": vertex_to_xy(rows[-1][0], width=width, shift=shift),
    }


def audit_cyclic_strip_black_dag(
    edges: Sequence[int],
    rows: Sequence[Sequence[int]],
    *,
    length: int,
    width: int = 12,
    expected_edges: Sequence[int] | None = None,
) -> dict:
    """Zero-trust audit of a CYCLIC torus/cylinder BLACK attack DAG.

    Explicitly marks refutes_infinite_strip = False!
    """
    plan = verify_dag(edges, rows)
    used_edge_indices = mask_to_vertices(plan.edges)
    used_vertices = mask_to_vertices(plan.free)
    max_v = width * length
    for v in used_vertices:
        if not (0 <= v < max_v):
            raise ValueError(f"vertex {v} outside cyclic window [0, {max_v})")
    if expected_edges is not None:
        exp_set = set(expected_edges)
        for j in used_edge_indices:
            if edges[j] not in exp_set:
                raise ValueError(f"used edge {j} not in expected cyclic edges")
    return {
        "verdict": "VERIFIED_CYCLIC_BLACK_ONLY",
        "refutes_infinite_strip": False,
        "dag_nodes": len(rows),
        "used_edges": len(used_edge_indices),
        "used_cells": len(used_vertices),
        "max_black_moves": plan.depth,
        "first_move_v": rows[-1][0],
    }


if __name__ == "__main__":
    # Self-test against repository's existing width-8 certificate bundle!
    from pathlib import Path
    from connectplay.slanted_strip import COMPACT, label, models, reflect, targets

    bundle = Path("/home/xzq/projects/connectplay/certificates/g7-slanted-strip-v1/attacks.txt")
    text = bundle.read_text()
    CORE = 0x54F5FDEBF8
    by_label = {label(m): m for m in models()}
    checked = 0
    for block in text.strip().split("\n\n"):
        header, *lines = block.splitlines()
        key, length_s = header.split()
        length = int(length_s)
        model = by_label[key]
        rows = [list(map(int, line.split())) for line in lines]
        if model == COMPACT:
            edges = [e for i, e in enumerate(targets(model, length)) if CORE & (1 << i)]
            exp = build_strip_edges(model, length, width=8, shift=False, cyclic=False)
            res = audit_open_strip_black_dag(edges, rows, length=length, width=8, shift=False, expected_edges=exp)
        else:
            edges = targets(model, length, shift=True)
            exp = build_strip_edges(model, length, width=8, shift=True, cyclic=False)
            res = audit_open_strip_black_dag(edges, rows, length=length, width=8, shift=True, expected_edges=exp)
        assert res["verdict"] == "VERIFIED_OPEN_BLACK"
        checked += 1
    print(f"SELF-TEST PASSED: independently audited all {checked} width-8 open-strip certificates!")
