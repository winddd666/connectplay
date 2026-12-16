"""Opening reserve, third-move attack and exact short-board menu. Pure Python."""
from itertools import combinations, product
from pathlib import Path

assert __debug__
O, N, E, S = (0, 0), (0, 1), (1, 0), (0, -1)
Q, SW, SE = (-1, 0), (-1, -1), (1, -1)
ATTACK = {
    N: {SW: -4, (0, -2): 1, S: -2},
    (0, 2): {S: 1},
    E: {(-1, 1): 3, SW: 3},
    (1, 1): {SE: 1},
}
CORE = {SW, S, SE}
EXTRA = {4: {(-1, -2), (1, -2), (-1, 3), (1, 3), (4, 3)},
         5: {(-1, 3), (1, 3)}, 6: {(-1, 1)}, 8: set()}


def distance(a, b):
    return max(abs(a[0]-b[0]), abs(a[1]-b[1]))


def bits(m):
    while m:
        t = m & -m
        yield t.bit_length()-1
        m ^= t


class Board:
    def __init__(self, lower, omit=None, extra=(), base_only=False):
        self.xy = list(product(range(-5, 6), range(-lower, 8)))
        self.id = {p: i for i, p in enumerate(self.xy)}
        self.edges = list(extra)
        self.inc = [0]*len(self.xy)
        for x, y in self.xy:
            for u, v in ((1, 0), (0, 1), (1, 1), (1, -1)):
                e = {(x+i*u, y+i*v) for i in range(7)}
                if e <= self.id.keys() and e != omit and not (base_only and min(y for _, y in e) == -7):
                    self.edges.append(e)
        for j, e in enumerate(self.edges):
            for p in e:
                self.inc[self.id[p]] |= 1 << j
        self.win = [sum(1 << self.id[p] for p in e) for e in self.edges]

    def check(self, black, white, code, missing=None):
        assert len(black) == len(white) and not black & white
        assert black | white <= self.id.keys()
        a = bytes.fromhex(code)
        assert len(a) % 2 == 0 and len(set(a)) == len(a)
        pts = [self.xy[i] for i in a]
        ends = set(pts)
        assert not ends & (black | white)
        assert missing not in ends | black | white
        assert all(min(distance(p, b) for b in black) <= 3 for p in ends)
        pairs = list(zip(pts[::2], pts[1::2]))
        for e in self.edges:
            if missing in e or e & white or any(p in e and q in e for p, q in pairs):
                continue
            assert not e & black and len(e & ends) <= 2


def reject(board, black, fixed, allowed=None, exclude=()):
    """Reject every additional White in the domain; None includes outside."""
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
    domain = ((1 << (len(idx)+1))-1 if allowed is None
              else sum(1 << idx[p] for p in allowed))
    if allowed == ():
        domain = 1 << len(idx)  # fixed position, no additional White
    domain &= ~occupied
    for p in exclude:
        domain &= ~(1 << idx[p])
    assert domain
    free &= ~occupied
    counts = [sum(1 << j for j, e in enumerate(win) if (e & free).bit_count() & digit)
              for digit in (1, 2, 4)]
    nodes = 0

    def rec(f, due, one, two, paid, choices, u, v, w):
        nonlocal nodes
        nodes += 1
        if not due:
            return True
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

    assert not rec(free, need & ~paid, 0, 0, paid, domain, *counts)
    return nodes



def pressure(small, column):
    # Only x can be reflected; the lower edge is asymmetric.
    escape = {(N, E), (E, N)}
    cases = {(p, w): x for p, options in ATTACK.items() for w, x in options.items()}
    for (p, w), x in list(cases.items()):
        cases[(p[0], -p[1]), (w[0], -w[1])] = x
    assert len(cases) == 12 and not set(cases) & escape
    whites = [p for p in small.xy if p[0] >= 0 and p != O] + [None]
    openings = leaves = 0
    for p in whites:
        keep = [w for v, w in set(cases) | escape if v == p]
        openings += reject(small, {O, Q}, {p}, exclude=keep)
    for (p, w), x in cases.items():
        assert (x, 0) not in (p, w, O, Q)
        leaves += reject(small, {O, Q, (x, 0)}, {p, w})
    # The sole extra obligation is the vertical seven in column +1.
    one = reject(column, {O, Q}, {N, E}, allowed=())
    print('First replies:', len(whites), 'second-round nodes:', openings,
          'third-round nodes:', leaves, 'one added window:', one)


def short(board):
    def ban(t, **kwargs):
        assert t not in (O, Q, E, N)
        return reject(board, {O, Q, t}, {E, N}, **kwargs)

    essential = sum(ban((x, 0), exclude=[p]) for x, p in
                    [(-2, SW), (-3, S), (2, SE), (-4, S)])
    # Reach 5: one extra reply for the three top rows.
    five = sum(ban(t, allowed=[(0, y)]) for y, t in
               [(2, (-1, 5)), (3, (-3, 5)), (4, (0, 5))])
    # Reach 4: with only two upper replies, the right one must handle both.
    candidates = set(product(range(1, 6), range(3, 8)))
    four = ban((4, 4), allowed=candidates-{(4, 3)})
    four += ban((5, 4), allowed=[(4, 3)])
    print('11x14: forced', essential, 'reach 5', five, 'reach 4', four, 'nodes')


def replay(small, large, col):
    openings, second, responses, extended = set(), set(), set(), set()
    all_but_col = Board(7, omit=col)
    gap = (1, -7)
    for row in Path(__file__).with_name('matches.txt').read_text().splitlines():
        tag, x, y, u, v, code = row.split()
        a, b = (int(x), int(y)), (int(u), int(v))
        if tag in ('T', 'M'):
            assert a not in (O, Q, E, N) and b not in (a, O, Q, E, N)
            if tag == 'T':
                small.check({O, Q, a}, {E, N, b}, code)
            else:
                large.check({O, Q, a}, {E, N, b}, code, missing=gap)
                assert b in CORE
                extended.add(a)
            # Dropping pairs outside the small box is always safe.
            if a in small.id and b in small.id:
                responses.add((a, b))
        elif tag in ('A', 'a'):
            large.check({O}, {a}, code, missing=gap if tag == 'a' else None)
            openings.add((tag, a))
        else:
            assert tag in ('B', 'b') and a != b
            large.check({O, Q}, {a, b}, code, missing=gap if tag == 'b' else None)
            if tag == 'b':
                all_but_col.check({O, Q}, {a, b}, code)
            second.add((tag, a, b))
    assert openings == {('a', E)} | {('A', p) for p in ATTACK}
    assert second == {('b', E, N)} | {('B', p, w) for p in ATTACK for w in ATTACK[p]}
    assert extended == set(large.xy)-{O, Q, E, N, gap}
    print('Tall board minus', gap, ':', len(extended), 'third moves')
    assert ((4, 4), (4, 3)) in responses
    moves = set(small.xy)-{O, Q, E, N}
    assert len(moves) == 150
    for reach, extra in EXTRA.items():
        menu = CORE | extra
        assert all(any((t, p) in responses and distance(t, p) <= reach
                       for p in menu) for t in moves)
        print('Reach', reach, ':', len(menu), 'choices for', len(moves), 'moves')


if __name__ == '__main__':
    small, large = Board(6), Board(7)
    col = {(1, y) for y in range(-7, 0)}
    replay(small, large, col)
    # Restrict the extra row to just the designated obligation, not all
    # physical windows it would create. A failure here also holds with all.
    proof_board = Board(7, extra=[col], base_only=True)
    assert len(proof_board.edges) == len(small.edges)+1
    pressure(small, proof_board)
    short(small)
