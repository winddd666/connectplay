"""Context-preserving linearization of Maker-Breaker duties into exact fours.

Standard library only. End users can call reduce_four(n, source) on nonempty
targets with integer labels 0..n-1, obtaining (new_n, new_edges). The same
old labels remain available for any outside observer. Run this file with
assertions enabled for the independent finite and constructive checks.
"""
from collections import Counter
from functools import lru_cache
from itertools import combinations

# A private pressure board; labels are bit positions, not bit masks.
P = (15, 240, 3840, 4369, 4680, 5250, 6180, 8580, 8738,
     9240, 10305, 16680, 17025, 17476, 18450, 33090, 33300, 33825)
PORT = 15


def bits(x):
    while x:
        yield x & -x
        x &= x-1


def labels(e):
    return tuple(x.bit_length()-1 for x in bits(e))


def residual(f, b, w=0):
    # Black b, White w; 0 means no stone. Do not drop empty targets.
    result = []
    for e in sorted(t & ~b for t in f if not (t & w)):
        if not any(q & e == q for q in result):
            result.append(e)
    return tuple(result)


@lru_cache(None)
def safe(f):
    if not f:
        return True
    if any(e.bit_count() < 2 for e in f):
        return False
    board = 0
    for e in f:
        board |= e
    for b in bits(board):
        # A pass cannot do better than some available White move.
        if not any(safe(residual(f, b, w)) for w in bits(board ^ b)):
            return False
    return True


def shape(k):
    """First the k leaves, then binary nodes after their children."""
    assert k >= 1
    child = [()] * k
    row = list(range(k))
    while len(row) > 1:
        above = []
        for i in range(0, len(row)-1, 2):
            above.append(len(child))
            child.append((row[i], row[i+1]))
        if len(row) % 2:
            above.append(row[-1])
        row = above
    assert len(child) == 2*k - 1
    return child


def bank(edge, start):
    """Two trees with their spare point. Original labels are below start."""
    k = len(edge)
    child = shape(k)
    trees, duties = [], []
    for _ in range(2):
        tree = []
        for j, ch in enumerate(child):
            v, w = start, start+1
            start += 2
            tree.append((v, w))
            inputs = tuple(tree[c][0] for c in ch) if ch else (edge[j],)
            duties.append((*inputs, v, w))
        trees.append(tree)
    spare = start
    duties.append((trees[0][-1][0], trees[1][-1][0], spare))
    return start+1, duties, trees, spare


def raw(n, source):
    result = []
    old_n = n
    for edge in source:
        edge = tuple(edge)
        if (not edge or len(set(edge)) != len(edge)
                or any(not 0 <= j < old_n for j in edge)):
            raise ValueError("nonempty targets on distinct source labels required")
        for _ in range(2):
            n, q, _, _ = bank(edge, n)
            result.extend(q)
    return n, result


def uniform(n, mixed):
    result = []
    for edge in mixed:
        if len(edge) == 4:
            result.append(edge)
            continue
        assert len(edge) == 3
        result.append((*edge, n+PORT))
        result.extend(tuple(n+j for j in labels(f)) for f in P)
        n += 16
    return n, result


def reduce_four(n, source):
    """Only these edges are replaced. Other observers may be added as-is."""
    return uniform(*raw(n, source))


def linear(edges, sizes):
    # A pair of vertices can occur together in at most one edge.
    seen = set()
    degree = Counter()
    for e in edges:
        assert len(e) in sizes and len(e) == len(set(e))
        degree.update(e)
        for pair in combinations(sorted(e), 2):
            assert pair not in seen
            seen.add(pair)
    return degree


def pressure():
    q = list(map(labels, P))
    d = linear(q, (4,))
    assert len(d) == 16 and max(d.values()) == 5 and d[PORT] == 3
    assert safe(P)
    assert not safe(residual(P, 1 << PORT))
    assert not safe(residual(P, 1))  # an alternative, higher-degree port
    print("pressure: 16 points, 18 linear fours; safe, unsafe after gift", PORT)


def verify_bank(k):
    # One bank. Prior moves at full subtrees could have been in either
    # order in the pair: we check the entire pair is left unchanged.
    edge = tuple(range(k))
    end, duties, trees, spare = bank(edge, k)
    child = shape(k)
    root = len(child)-1
    parent = {c: j for j, ch in enumerate(child) for c in ch}
    assert set(parent) == set(range(root))
    assert end == k+8*k-3 and len(duties) == 4*k-1
    linear(duties, (3, 4))

    # Full source target: force v, then w as the only saving reply.
    black = set(edge)
    white = set()
    i = 0
    for tree in trees:
        for v, w in tree:
            assert not {v, w} & (black | white)
            black.add(v)
            assert set(duties[i])-black == {w}
            white.add(w)
            i += 1
    assert set(duties[-1])-black == {spare} and spare not in white
    assert i == len(duties)-1

    # Triggering stone can be either member of any pair over an unfilled
    # leaf or the terminal spare. Check every choice of the protected leaf.
    checked = 0
    for leaf in range(k):
        path = [leaf]
        while path[-1] != root:
            path.append(parent[path[-1]])
        off_path = {frozenset(tree[j]) for tree in trees
                    for j in range(root+1) if j not in path}
        triggers = [(None, None, spare)]
        triggers.extend((t, j, b) for t in (0, 1)
                        for j in path for b in trees[t][j])
        for acted, at, b in triggers:
            pairs, free = [], []
            for t, tree in enumerate(trees):
                if t != acted:
                    stop = len(path)
                    free.append(tree[root][0])
                else:
                    stop = path.index(at)
                for j, pair in enumerate(tree):
                    if j not in path[:stop+1]:
                        pairs.append(pair)
                # Along the spine the lower selector pays the next duty.
                for h in range(1, min(stop+1, len(path))):
                    lo, hi = path[h-1], path[h]
                    a, c = tree[hi]
                    pairs.append((tree[lo][0], a if c == b else c))
            if acted is not None:
                free.append(spare)
            assert len(free) == 2
            pairs.append(tuple(free))
            used = [v for pair in pairs for v in pair]
            assert len(set(used)) == len(used) and b not in used
            assert all(k <= v < end for v in used)
            assert off_path.issubset(map(frozenset, pairs))
            for e in duties:
                assert leaf in e or any(set(p).issubset(e) for p in pairs)
            checked += 1
    return checked


def stress():
    # Distinct old targets can share three points, and even be repeated.
    # All of them are replaced; fresh incidence labels isolate such overlaps.
    source = list(combinations(range(6), 4)) + [(0, 1, 2, 3)]
    source_degree = Counter(i for e in source for i in e)
    n, out = reduce_four(6, source)
    d = linear(out, (4,))
    assert len(d) == n == 6 + 346*len(source)
    assert len(out) == 354*len(source)
    assert all(d[j] == 4*source_degree[j] for j in range(6))
    assert max(d[j] for j in range(6, n)) == 5

    # Keep two genuine non-nested seven-windows. Even dense internal
    # families live on only one side and every output meets a window
    # or another output at most once.
    lines = [tuple(range(7)), tuple(range(7, 14))]
    left = (0, 7, 14, 15, 16, 17)
    right = tuple(i for i in range(14) if i not in left)
    duties = [a for board in (left, right) for k in range(1, 7)
              for a in combinations(board, k)][:150]
    n, raw_edges = raw(18, duties)
    assert all(len(set(e) & set(range(18))) <= 1 for e in raw_edges)
    linear([*lines, *raw_edges], (3, 4, 7))
    _, out = uniform(n, raw_edges)
    linear([*lines, *out], (4, 7))
    print("incidence: 346 fresh points and 354 fours per old four; stress checks ok")


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("enable assertions")
    pressure()
    print("bank: all leaf/trigger cases for lengths 1..16:",
          sum(verify_bank(k) for k in range(1, 17)))
    stress()
