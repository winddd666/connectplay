"""R=4 obstruction to five free cells after two rounds. Standard library only."""
from itertools import combinations, product

assert __debug__
SIDE = 9
BOX = set(product(range(-SIDE, SIDE+1), repeat=2))
DIRS = ((1, 0), (0, 1), (1, 1), (1, -1))
WINDOWS = [e for x, y in sorted(BOX) for u, v in DIRS
           if (e := frozenset((x+i*u, y+i*v) for i in range(7))) <= BOX]


def bits(m):
    while m:
        t = m & -m
        yield t.bit_length()-1
        m ^= t


def build(black, walls, board, domain, complete=None):
    """Return a search starting from any prescribed prefix of disjoint pairs.

    If complete is supplied, instead enumerate extendible half-board prefixes
    and call complete on each. A nonempty domain allows one further White;
    a dummy option at infinity is always included.
    """
    assert black <= board and not black & walls
    available = {p for p in board - walls - black
                 if any(max(abs(x-p[0]), abs(y-p[1])) <= 4 for x, y in black)}
    edges = [e for e in WINDOWS if e <= board and not e & walls
             and (e & black or len(e & available) >= 3)]
    order = lambda p: (p[1], p[0])
    edges.sort(key=lambda e: (len(e & available), sorted(map(order, e))))
    free = sorted(available, key=order)
    idx = {p: i for i, p in enumerate(free)}
    places = [sum(1 << idx[p] for p in e & available) for e in edges]
    touches = [sum(1 << j for j, e in enumerate(edges) if p in e) for p in free]
    initial = sum(1 << j for j, e in enumerate(edges) if e & black)
    # Three bit planes giving 0..7 remaining candidate endpoints per window.
    counts = [sum(1 << j for j, m in enumerate(places) if m.bit_count() & k)
              for k in (1, 2, 4)]
    choices = sorted(domain & board - walls - black, key=order)
    ws = {p: i for i, p in enumerate(choices)}
    inside = [sum(1 << ws[p] for p in e & ws.keys()) for e in edges]
    seen_from = [sum(1 << j for j, e in enumerate(edges) if p in e)
                 for p in choices] + [0]
    anywhere = sum(1 << j for j, m in enumerate(inside) if m)
    path = []

    def visit(unused, need, one, two, paid, u, v, w, whites):
        stats[0] += 1
        while True:
            # Every unpaid required window with <2 options must get White.
            if need & ~(v | w):
                if not choices:
                    return False
                for j in bits(need & ~(v | w)):
                    whites &= inside[j]
                    if not whites:
                        return False
            can, must = anywhere, 0
            if choices and whites.bit_count() <= 7:
                can, must = 0, -1
                for k in bits(whites):
                    can |= seen_from[k]
                    must &= seen_from[k]
            want = need & ~must
            if not want:
                stats[1] += 1
                return complete(path) if complete else True

            # A sole candidate on an already twice-touched window cannot
            # be used unless White or a pair screens that window.
            tight = two & u & ~(paid | can | v | w)
            if not tight:
                break
            banned = 0
            for j in bits(tight):
                banned |= places[j] & unused
            unused &= ~banned
            for i in bits(banned):
                t = touches[i]
                u, v, w = u ^ t, v ^ (t & ~u), w ^ (t & ~u & ~v)

        # Select an unpaid window of smallest remaining capacity.
        group = want
        for plane in (w, v, u, can):
            if group & ~plane:
                group &= ~plane
        j = (group & -group).bit_length()-1
        if whites & inside[j]:
            if visit(unused, need ^ (1 << j), one, two, paid | (1 << j),
                     u, v, w, whites & inside[j]):
                return True
        outside = whites & ~inside[j]
        if outside:
            for i, k in combinations(bits(places[j] & unused), 2):
                a, b = touches[i], touches[k]
                both = paid | (a & b)
                touched = a | b
                due = (need | (two & touched)) & ~both
                # Binary subtract one at every window containing each endpoint.
                x, y, z = u ^ a, v ^ (a & ~u), w ^ (a & ~u & ~v)
                if complete:
                    path.append((free[i], free[k]))
                if visit(unused ^ (1 << i) ^ (1 << k), due, one | touched,
                         two | (one & touched), both, x ^ b, y ^ (b & ~x),
                         z ^ (b & ~x & ~y), outside):
                    return True
                if complete:
                    path.pop()
        return False

    stats = [0, 0]

    def start(seed):
        unused = (1 << len(free))-1
        one = two = paid = 0
        need = initial
        u, v, w = counts
        for p, q in seed:
            assert p not in ws and q not in ws
            i, k = idx[p], idx[q]
            a, b = touches[i], touches[k]
            paid |= a & b
            need = (need | (two & (a | b))) & ~paid
            two |= one & (a | b)
            one |= a | b
            for j in (i, k):
                assert unused >> j & 1
                unused ^= 1 << j
                t = touches[j]
                u, v, w = u ^ t, v ^ (t & ~u), w ^ (t & ~u & ~v)
        return visit(unused, need, one, two, paid, u, v, w, (1 << len(seen_from))-1)

    return start, stats


def zones(board, ties):
    yield 'unit axis', 2, {(1, 0)}
    yield 'long axis', -2, {(x, y) for x, y in board if x >= 2 and y == 0}
    yield 'far wedge', -2, {(x, y) for x, y in board
                            if x >= 2 and 1 <= y and (y < x or (ties and y == x))}
    if ties:
        yield 'unit diagonal', -3, {(1, 1)}


def check(board, name, q, walls):
    black = {(0, 0), (q, 0)}
    up = {p for p in board if p[1] > 0}
    down = {p for p in board if p[1] < 0}
    row = board - up - down
    left = {p for p in row if p[0] < min(0, q)}
    right = {p for p in row if p[0] > max(0, q)}
    middle = row - left - right - black
    for label, extra, domain, seed in [
        ('down', set(), down, up | row),
        ('up', set(), up, down | row),
        ('left', set(), left, (down | row)-left),
        ('middle', middle, set(), down | row),
        ('right', right, set(), down | row),
    ]:
        if label == 'up' and walls <= row:
            continue  # reflect y
        if label == 'middle' and middle == walls:
            continue  # only (1,0) in the unit axis case
        assert not domain & seed
        extend, b = build(black, walls | extra, board, domain)
        find, a = build(black, walls | extra, seed, set(), extend)
        assert not find([]), (name, label)
        print(name, label, a[0], 'nodes,', a[1], 'prefixes,', b[0], 'extension nodes')


if __name__ == '__main__':
    for width, height in [(9, 8), (8, 9)]:
        print('Half-extents:', width, height)
        board = {(x, y) for x, y in BOX if abs(x) <= width and abs(y) <= height}
        for case in zones(board, width == 9):
            check(board, *case)

