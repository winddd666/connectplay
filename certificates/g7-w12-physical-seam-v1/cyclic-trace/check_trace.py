"""Replay a cyclic-to-physical mismatch in W12_TRUE. No external data or solver."""
from functools import cache
from pathlib import Path
import gzip
import json

if not __debug__:
    raise RuntimeError("run without -O")

# A physical cell is (r,y), i.e. (x,y)=(r+2*y,y).  The period is 3 in y.
def label(cell):
    r, y = cell
    return r + 12 * (y % 3)


def shift(cell, j):
    r, y = cell
    return r, y + 3 * j


def lines():
    for y in range(3):
        for dr, dy in ((1, 0), (1, -1), (2, -1), (3, -1)):
            if dr == 1:
                starts = (0, 8, 1, 2, 3, 4)
            elif dr == 2:
                starts = (0, 1, 4, 5)
            else:
                starts = (0, 1, 2)
            for r in starts:
                n = 7 if dr == 1 and r not in (0, 8) else 4
                yield {(r + j * dr, y + j * dy) for j in range(n)}


E = list(lines())
Q = [frozenset(map(label, e)) for e in E]
assert len(set(Q)) == 57
assert all(len(e) == len(q) for e, q in zip(E, Q))

# Last center move 29, White 9, then 2 -> 15, then Black 3.
B = [(5, 0), (6, 0), (6, 1), (5, -1), (2, 0), (3, 0)]
W = [(7, -1), (4, 1), (4, 2), (9, 0), (3, 1)]
QB, QW = set(map(label, B)), set(map(label, W))
assert list(map(label, B)) == [5, 6, 18, 29, 2, 3]
assert list(map(label, W)) == [31, 16, 28, 9, 15]
assert len(QB | QW) == 11 and not any(q <= QB for q in Q)


def bits(m):
    while m:
        x = m & -m
        m -= x
        yield x


def mask(vertices):
    return sum(1 << v for v in vertices)


def normalize(edges):
    return simplify(tuple(sorted(set(edges), key=lambda m: (m.bit_count(), m))))


@cache
def simplify(edges):
    # An edge with two private cells can be protected by that pair.
    # A pair with one private cell: Black may force the shared cell, White must
    # take the private one; conversely reserve this pair and ignore its endpoints.
    if not edges or edges[0].bit_count() < 2:
        return edges
    shared = used = 0
    keep = []
    for e in edges:
        if any(q & e == q for q in keep):
            continue
        keep.append(e)
        shared |= used & e
        used |= e
    for e in keep:
        if (e & ~shared).bit_count() >= 2:
            return normalize(q for q in keep if q != e)
        if e.bit_count() == 2 and e & ~shared:
            return normalize(q & ~e for q in keep if q != e)
    return tuple(keep)


def black_dag(edges, rows):
    # Each node records a Black move followed by children. Recursively
    # deduce a sufficient set of required Black cells and required open cells.
    support = 0
    for e in edges:
        support |= e
    proofs = []
    for k, (x, *children) in enumerate(rows):
        assert 0 <= x < support.bit_length() and children
        move = 1 << x
        assert move & support
        if children[0] < 0:
            goal = ~children[0]
            assert len(children) == 1 and 0 <= goal < len(edges)
            assert edges[goal] & move
            proofs.append((edges[goal] ^ move, move))
            continue
        need, fresh, common = 0, move, support
        for j in children:
            assert 0 <= j < k
            b, f = proofs[j]
            assert not move & f
            need |= b
            fresh |= f
            common &= f
        need &= ~move
        # Whichever single move White makes, at least one child still applies.
        assert not common and not need & fresh
        proofs.append((need, fresh))
    assert proofs and proofs[-1][0] == 0
    return proofs[-1][1]


def white_dag(edges, rows):
    seen = {}

    def replay(q, k):
        if not q:
            assert k == -1
            return
        assert 0 <= k < len(rows) and q[0].bit_count() >= 2
        if k in seen:
            assert seen[k] == q
            return
        active = 0
        for e in q:
            active |= e
        row = rows[k]
        assert len(row) == 2 * active.bit_count()
        for h, x in enumerate(bits(active)):
            y, child = row[2*h:2*h+2]
            assert 0 <= y < 36 and (1 << y) & (active ^ x)
            assert -1 <= child < k
            replay(normalize(e & ~x for e in q if not e & (1 << y)), child)
        seen[k] = q

    replay(normalize(edges), len(rows) - 1)
    assert len(seen) == len(rows)


def cyclic(cert, n):
    safe = [1, 4] if n == 6 else [1, 3, 4, 7, 14, 15, 20, 24, 33]
    black = set(map(label, B[:n]))
    white = set(map(label, W[:n-1]))
    choices = sorted(set(range(36)) - black - white)
    assert set(map(str, choices)) == set(cert)
    for y in choices:
        edges = [mask(q - black) for q in Q if not q & (white | {y})]
        (white_dag if y in safe else black_dag)(edges, cert[str(y)])
    print(f"Cyclic W{n} safe:", safe, "of", len(choices), "certified nodes:",
          sum(map(len, cert.values())))
    return safe


def replay_real(cert, black, white):
    plans = []
    for indices, rows in cert:
        assert all(0 <= i < len(E) for i, j in indices)
        full = [{shift(c, j) for c in E[i]} for i, j in indices]
        assert all(not e & white for e in full)
        labels = sorted(set.union(*full) - black)
        residuals = [mask(labels.index(c) for c in e - black) for e in full]
        free = black_dag(residuals, rows)
        plans.append({v for i, v in enumerate(labels) if free & (1 << i)})
    return plans


def single(data, safe5):
    # One real board with precisely the five White replies W listed above.
    plans = replay_real(data["single"], set(B), set(W))
    assert len(plans) == 5 and not set.intersection(*plans)
    print("Physical single copy: W6 safe nowhere; five kernels",
          [(len(k), len(s)) for (k, rows), s in zip(data["single"], plans)],
          "DAG nodes:", sum(len(rows) for k, rows in data["single"]))
    alternatives = replay_real(data["fifth"], set(B[:5]), set(W[:4]))
    remaining = set.intersection(*alternatives)
    print("W5 not ruled out by", len(alternatives), "direct attacks:", sorted(remaining))
    assert W[-1] not in remaining
    both = sorted((label(c), c) for c in remaining if label(c) in safe5)
    assert len(remaining) == 20 and [a for a, c in both] == [1, 3, 4, 7, 14, 20, 24]
    print("W5 cyclic safe AND not excluded on single physical board:", both)
    # The fourth kernel is a six-goal forced line when W6=(4,0).
    refs, rows = data["single"][3]
    assert refs == [[0, 0], [1, -1], [17, 0], [18, 0], [32, 0], [53, -1]]
    full = [{shift(c, j) for c in E[i]} for i, j in refs]
    assert not set.union(*full) & (set(W) | {(4, 0)})
    edges = [e - set(B) for e in full]
    for x, y in [((1, 0), (0, 0)), ((11, -3), (8, -2)),
                 ((7, -2), (1, 1)), ((10, -3), (4, -1)),
                 ((9, -3), (8, -3))]:
        assert {x, y} in edges
        edges = [e - {x} for e in edges if y not in e]
    assert {(11, -4)} in edges
    assert (4, -1) in full[2] and (9, -3) in full[1]
    assert label((4, -1)) == label(W[2]) and label((9, -3)) == label(W[3])
    # All attacks are confined to a finite set of literal W12_TRUE edges.
    for records, rows in data["single"]:
        assert all(not {shift(c, j) for c in E[i]} & {(6, 1)}
                   for i, j in records)



# Each pair (i,j) means the true edge E[i] shifted up by 3*j, not modulo 3.
# Kernels are named after a W6 label that they avoid.  We allow all 25 W6.
K = {
    0: [(2, 0), (3, 0), (14, 0), (18, 0), (32, 0), (44, 0), (50, 0)],
    1: [(6, 1), (18, 0), (20, -1), (32, 0), (32, 1), (35, 0),
        (37, 0), (38, 0), (44, 0), (44, 1), (50, 0)],
    4: [(0, 1), (6, 1), (32, 0), (32, 1), (38, 0), (44, 0), (44, 1)],
    14: [(0, 1), (2, 0), (3, 0), (13, 1), (32, 1), (44, 1)],
    24: [(0, 0), (0, 1), (2, 0), (6, 1), (14, 0), (18, 0),
         (20, -1), (35, 0), (37, 0)],
}

# A pair (x,y): after Black x the only non-losing reply is y.
# A final bare cell: Black fills an edge.
ATTACK = {
    0: [((1, 1), (7, -2)), ((0, 2), (3, -1)), ((8, -2), (11, -3))],
    1: [((8, -2), (11, -3)), ((1, 1), (7, -2)), ((1, 4), (7, 1)),
        ((0, 2), (3, -1)), ((3, 2), (0, 5)), ((1, 2), (2, 2)),
        ((2, 1), (0, 3)), ((11, -2), (8, -1)), ((9, -2), (10, -2)),
        ((6, -1), (0, 1)), (4, 0)],
    4: [((1, 1), (7, -2)), ((1, 4), (7, 1)), ((0, 3), (1, 3)),
        ((0, 2), (3, -1)), ((1, 2), (2, 1)), ((3, 2), (0, 5)), (2, 2)],
    14: [((1, 3), (0, 3)), ((1, 4), (7, 1)), ((3, 2), (0, 5)),
         ((7, 0), (5, 1)), ((4, 0), (1, 0)), (8, 0)],
    24: [((1, 0), (0, 0)), ((0, 3), (1, 3)), ((4, 0), (7, 0)),
         ((2, 1), (1, 2)), ((8, -2), (11, -3)), ((6, -1), (10, -3)),
         ((9, -2), (0, 1)), ((11, -2), (10, -2)), (8, -1)],
}


def check_kernel(key):
    black = {shift(c, j) for j in (0, 1) for c in B}
    raw = [{shift(c, j) for c in E[i]} for i, j in K[key]]
    assert all(not set(map(label, e)) & QW for e in raw)
    # All required Black stones are in two actual copies, none are virtual.
    assert all({c for c in e if label(c) in QB} == e & black for e in raw)
    edges = [e - black for e in raw]
    cells = set.union(*edges)
    assert len(cells) == 2 * len(edges) - 1 and min(map(len, edges)) >= 2
    for step in ATTACK[key]:
        if isinstance(step[0], int):
            assert step == ATTACK[key][-1] and {step} in edges
            return cells
        x, y = step
        assert x != y and {x, y} in edges
        edges = [e - {x} for e in edges if y not in e]
    # Kernel 0 ends with two vertex-disjoint pairs of intersecting pairs.
    assert key == 0
    pivot = (4, 0)
    pairs = [e - {pivot} for e in edges]
    assert all(len(p) == 2 for p in pairs) and len(pairs) == 4
    assert any(
        len(pairs[i] & pairs[j]) == len(pairs[k] & pairs[l]) == 1
        and not (pairs[i] | pairs[j]) & (pairs[k] | pairs[l])
        for i, j, k, l in ((0, 1, 2, 3), (0, 2, 1, 3), (0, 3, 1, 2))
    )
    return cells


def physical():
    support = {a: check_kernel(a) for a in K}
    labels = {a: set(map(label, S)) for a, S in support.items()}
    assert all(a not in labels[a] for a in K)
    assert not set.intersection(*labels.values())
    print("Physical period-3 W6 safe: 0 of 25; attack kernel sizes:",
          [(len(K[a]), len(support[a])) for a in K])
    # Any period-3 copy of a label 1 or 4 can hit at most one of these four
    # attacks, even when White relocates replies to different copies.
    near = [{c for c in support[a] if label(c) in {1, 4}} for a in (1, 4)]
    assert near == [{(4, 0)}, {(1, 3)}]
    required = {shift(c, j) for j in (0, 1) for group in near for c in group}
    assert len(required) == 4
    print("Three finite copies: four distinct hits required for replies 1/4:",
          sorted(required))


if __name__ == "__main__":
    with gzip.open(Path(__file__).with_name("trace.json.gz"), "rt") as stream:
        cert = json.load(stream)
    cyclic(cert["cyclic"], 6)
    safe5 = cyclic(cert["cyclic5"], 5)
    single(cert, safe5)
    physical()
