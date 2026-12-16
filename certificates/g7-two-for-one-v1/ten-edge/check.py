"""Three-round R3 five-free reserve obstruction. Standard library only."""
from collections import Counter
from itertools import combinations, product

assert __debug__
O = (0, 0)


def box(l, r, b, t):
    return tuple(product(range(-l, r+1), range(-b, t+1)))


def distance(p, q):
    return max(abs(p[0]-q[0]), abs(p[1]-q[1]))


def bits(m):
    while m:
        t = m & -m
        yield t.bit_length()-1
        m ^= t


class Board:
    def __init__(self, h):
        points = box(*h)
        self.xy = points
        self.id = {p: i for i, p in enumerate(points)}
        self.inc = [0]*len(points)
        self.win = []
        for x, y in points:
            for u, v in ((1, 0), (0, 1), (1, 1), (1, -1)):
                if (x+6*u, y+6*v) not in self.id:
                    continue
                members = [self.id[x+i*u, y+i*v] for i in range(7)]
                j = 1 << len(self.win)
                self.win.append(sum(1 << a for a in members))
                for a in members:
                    self.inc[a] |= j


def alt(board, black, fixed, full=True):
    """Collect legal final replies; also test a virtual White outside the box."""
    black, fixed = set(black), set(fixed)
    idx, win, inc = board.id, board.win, board.inc
    assert not black & fixed and black <= idx.keys()
    occupied = sum(1 << idx[p] for p in black | fixed if p in idx)
    paid = 0
    for p in fixed:
        if p is not None:
            paid |= inc[idx[p]]
    free = sum(1 << i for p, i in idx.items()
               if min(distance(p, b) for b in black) <= 3)
    need = 0
    for p in black:
        need |= inc[idx[p]]
    domain = ((1 << (len(idx)+1))-1) & ~occupied
    assert domain
    free &= ~occupied
    counts = [sum(1 << j for j, e in enumerate(win) if (e & free).bit_count() & digit)
              for digit in (1, 2, 4)]
    nodes = found = 0

    def rec(f, due, one, two, paid, choices, u, v, w):
        nonlocal nodes, found
        # The pending White cannot coincide with a chosen endpoint.
        choices &= ~found & ~(free ^ f)
        if not choices:
            return False
        nodes += 1
        if not due:
            found |= choices
            return not full
        # With fewer than two endpoints left, White is mandatory.
        if due & ~(v | w):
            for j in bits(due & ~(v | w)):
                choices &= win[j]
                if not choices:
                    return False
        group = due
        for digit in (w, v, u):
            if group & ~digit:
                group &= ~digit
        obligation = (group & -group).bit_length()-1
        e = win[obligation]
        if choices & e:
            tag = 1 << obligation
            if rec(f, due ^ tag, one, two, paid | tag, choices & e, u, v, w):
                return True
        rest = choices & ~e
        if rest:
            for a, b in combinations(bits(f & e), 2):
                touch = inc[a] | inc[b]
                guard = paid | (inc[a] & inc[b])
                # Subtract one at each affected window, twice if both hit it.
                i, j = inc[a], inc[b]
                x, y, z = u ^ i, v ^ (i & ~u), w ^ (i & ~u & ~v)
                if rec(f ^ (1 << a) ^ (1 << b), (due | (two & touch)) & ~guard,
                       one | touch, two | (one & touch), guard, rest,
                       x ^ j, y ^ (j & ~x), z ^ (j & ~x & ~y)):
                    return True
        return False

    rec(free, need & ~paid, 0, 0, paid, domain, *counts)
    return [(board.xy[i] if i < len(idx) else None) for i in bits(found)], nodes




RIGHT = {(-1, 0), (0, 1), (1, 1), (1, 2), (2, 3), (3, 3)}


def third(q, w, v):
    if q == (1, 0):
        return -1 if w == (1, 1) and v in {(2, -1), (2, -2)} else 2
    if w == (2, 2):
        if v == (1, -2):
            return 3
        if v == (2, -2):
            return 5
    return 1


def verify():
    b = Board((1, 8, 7, 7))
    openings = [w for w in b.xy if w != O and w[1] >= 0] + [None]
    nodes2 = nodes3 = viable = 0
    stats = Counter()
    for w in openings:
        q = (1 if w in RIGHT else -1, 0)
        assert q != w and q in b.id
        replies, nodes = alt(b, [O, q], [w])
        nodes2 += nodes
        viable += bool(replies)
        for v in replies:
            assert v in b.id and v not in (w, O, q)
            t = (third(q, w, v), 0)
            assert t in b.id and t not in (O, q, w, v)
            result, nodes = alt(b, [O, q, t], [w, v], full=False)
            assert not result, (w, q, v, t, result)
            stats[q[0], t[0]] += 1
            nodes3 += nodes
    print(len(b.win), 'windows;', len(openings), 'openings;', viable, 'with legal replies')
    print('Third moves:', sum(stats.values()), dict(stats))
    print(nodes2, nodes3, 'nodes; PASS')


if __name__ == '__main__':
    verify()
