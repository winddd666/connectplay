"""First-response cuts in a connected simple graph of two/three-cell targets.

Each triple is (u, v, private_cell); each pair is (u, v). Cell identifiers
are integers. Apply separately on the first local move in each component.
See docs/G7_CYCLE_DEFENSE.md for the exact scope and proof.
"""

from collections import deque


def _graph(edges):
    adj = {}
    private = set()
    for edge in edges:
        if len(edge) not in (2, 3) or any(type(i) is not int for i in edge):
            raise ValueError("need two or three integer labels per target")
        u, v = edge[:2]
        if u == v or v in adj.get(u, {}):
            raise ValueError("loops and parallel edges are not supported")
        z = edge[2] if len(edge) == 3 else None
        if z is not None:
            if z in private:
                raise ValueError("repeated private cell")
            private.add(z)
        adj.setdefault(u, {})[v] = z
        adj.setdefault(v, {})[u] = z
    if not adj or private.intersection(adj):
        raise ValueError("need a nonempty graph with genuinely private cells")
    todo = [next(iter(adj))]
    seen = set(todo)
    while todo:
        for v in adj[todo.pop()]:
            if v not in seen:
                seen.add(v)
                todo.append(v)
    if len(seen) != len(adj):
        raise ValueError("analyze each connected component separately")
    return adj


def _forest_after(adj, cut):
    seen = set()
    for vertex in adj:
        if vertex == cut or vertex in seen:
            continue
        todo = [(vertex, None)]
        seen.add(vertex)
        while todo:
            u, parent = todo.pop()
            for v in adj[u]:
                if v in (cut, parent):
                    continue
                if v in seen:
                    return False
                seen.add(v)
                todo.append((v, u))
    return True


def cut_points(edges):
    """Return every permitted universal first reply. Fewer than two means unsafe."""
    adj = _graph(edges)
    pairs = [e for e in edges if len(e) == 2]
    if len(pairs) > 1:
        return ()
    candidates = pairs[0] if pairs else adj
    return tuple(sorted(x for x in candidates if _forest_after(adj, x)))


def cut_and_pair(edges, black):
    """Return the first white cell and disjoint residual pairs for this component."""
    adj = _graph(edges)
    cuts = cut_points(edges)
    if len(cuts) < 2:
        raise ValueError("component cannot be defended")
    if not any(black in e for e in edges):
        raise ValueError("black move outside component")
    white = next(x for x in cuts if x != black)
    seen = {white}
    queue = deque()
    pairs = []
    if black in adj:
        queue.append(black)
        seen.add(black)
    else:
        u, v = next(e[:2] for e in edges if e[-1] == black and len(e) == 3)
        if white not in (u, v):
            pairs.append((u, v))
            queue.extend((u, v))
            seen.update((u, v))

    # Orient each remaining tree away from the black root, the reserved
    # two-endpoint root, or any root if this tree has not yet been touched.
    for start in (None, *adj):
        if start is not None and start not in seen:
            queue.append(start)
            seen.add(start)
        while queue:
            u = queue.popleft()
            for v, z in adj[u].items():
                if v not in seen:
                    seen.add(v)
                    pairs.append((v, z))
                    queue.append(v)
    return white, pairs
