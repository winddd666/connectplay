"""Independent-local replay for the real seven-window rail. No packages."""
from collections import Counter
from functools import lru_cache


def bits(n):
    while n:
        x = n & -n
        yield x
        n -= x


def mask(s):
    return sum(1 << int(i, 16) for i in s)


# 0..5 left, 6..b right; c = incoming from below; d = from above.
C = tuple(mask(s) for s in '023 024 134 234 235 79b 6ab 067 189'.split())
A, B, LO, HI = [mask(s) for s in ('035', '124', 'c', 'd')]
LOCAL = tuple(sorted(C + (A | HI, B | LO)))
REAL = (1 << 12)-1


def support(f):
    v = 0
    for e in f:
        v |= e
    return v


def move(f, b, w):
    return tuple(sorted(set(e & ~b for e in f if not e & w)))


@lru_cache(None)
def win(f, local=False):
    if not f:
        return True
    if any(e.bit_count() < 2 for e in f):
        return False
    return all(answer(f, b, local) is not None for b in bits(support(f)))


def answer(f, b, local):
    # A virtual Black input may never generate a virtual output.
    opts = support(f) ^ b
    if local and b > REAL:
        opts &= REAL
    for w in bits(opts):
        if win(move(f, b, w), local):
            return w
    if local and b > REAL and win(move(f, b, 0), True):
        return 0
    return None


def play():
    assert win(LOCAL, True)
    assert tuple(i for i in range(14) if i != 7 and win(move(LOCAL, 128, 1 << i), True)) == (0,)
    states = {LOCAL}
    todo = [LOCAL]
    kinds = Counter()
    while todo:
        f = todo.pop()
        for b in bits(support(f)):
            w = answer(f, b, True)
            assert w is not None and not (b & w)
            assert not (b > REAL and w > REAL)
            assert all(e & ~b for e in f)
            g = move(f, b, w)
            assert all(e.bit_count() >= 2 for e in g)
            kinds['incoming' if b > REAL else 'outgoing' if w > REAL else 'real'] += 1
            if g not in states:
                states.add(g)
                todo.append(g)
    print('policy', len(states), 'states, moves', dict(kinds))


def lower():
    # Fix b (highest real bit) on the complement side to avoid duplicate cuts.
    assert len(C) == 9 and all(t.bit_count() == 3 for t in C)
    assert win(tuple(sorted(C)))
    hist = Counter()
    for cut in range(1, 1 << 11):
        ok = []
        for side in (cut, REAL ^ cut):
            part = tuple(sorted({e & side for e in C if (e & side).bit_count() >= 2}))
            ok.append(win(part))
        assert not all(ok)
        hist[sum(ok)] += 1
    print('cuts by number of safe sides', dict(hist))
    for seg in (A, B):
        f = tuple(sorted(C + (seg,)))
        assert not win(f)
        starts = [b.bit_length()-1 for b in bits(REAL) if answer(f, b, False) is None]
        print('Black starts for added arm', hex(seg), starts)


def both(f, a, b):
    # -1 denotes an arm hit by White, 0 would be an all-Black arm.
    return tuple(sorted(set(f + tuple(t for t in (a, b) if t >= 0))))


@lru_cache(None)
def reserve(f, a, b):
    h = both(f, a, b)
    if win(h):
        return True  # can retire without help
    # A fresh incoming White gift can permanently settle both arms.
    if not any(win(move(h, 0, w)) for w in bits(support(h))):
        return False
    for x in bits(support(h)):
        g = move(f, x, 0)
        aa = a & ~x if a >= 0 else -1
        bb = b & ~x if b >= 0 else -1
        # Send across one seam, settle the opposite arm here without a reply.
        if (aa >= 0 and win(both(g, -1, bb))) or (bb >= 0 and win(both(g, aa, -1))):
            continue
        if not any(reserve(move(g, 0, w), -1 if aa & w else aa, -1 if bb & w else bb)
                   for w in bits(support(h) ^ x)):
            return False
    return True


@lru_cache(None)
def force(f, depth):
    if 0 in f:
        return True
    if depth == 0 or win(f):
        return False
    live = support(f)
    # An off-core White gift is the explicit pass 0.
    return any(all(force(move(f, b, w), depth-1) for w in [0, *bits(live ^ b)])
               for b in bits(live))


def matching():
    assert reserve(tuple(sorted(C)), A, B)
    for t, d in ((A, 5), (B, 3)):
        assert force(tuple(sorted(C + (t,))), d)
    print('one-use station reserve; force A <=5, B <=3 including passes')


def geometry():
    xy = [(0, i) for i in (5, 0, 2, 3, 1, 4)]
    xy += [(6, 5), (4, 5), (6, 0), (4, 0), (3, 2), (4, 3)]
    pads = [((x, y), (x, yy)) for x in (1, 2, 3, 5) for y, yy in ((0, 1), (5, 4))]
    pads.append(((0, 6), (1, 6)))
    points = xy + [p for e in pads for p in e]
    assert len(points) == len(set(points)) == 30
    assert all(0 <= x < 7 and 0 <= y < 7 for x, y in points)
    assert all(abs(x-X) + abs(y-Y) == 1 for (x, y), (X, Y) in pads)

    def pts(e, i=0):
        return {(x, y + 7*i) for j, (x, y) in enumerate(xy) if (1 << j) & e}

    # Core order: seven original triples followed by two shortened horizontal duties.
    for t in C[:7]:
        p = pts(t)
        assert any(len({x*b-y*a for x, y in p}) == 1 for a, b in ((0, 1), (1, 1)))
    for t, y in zip(C[7:], (5, 0)):
        row = {(x, y) for x in range(7)}
        assert row == pts(t) | {p for p, _ in pads if p in row}
    for j in range(7):
        column = {(0, y) for y in range(j, j+7)}
        if j == 3:
            assert column == pts(A) | pts(B, 1) | {pads[-1][0]}
            assert not any(pts(t, i) <= column for t in C[:7] for i in (0, 1))
        else:
            assert any(pts(t, i) <= column for t in C[:7] for i in (0, 1))
    print('geometry: 2 horizontal sevens, all 7 vertical starts on the rail')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    geometry()
    play()
    lower()
    matching()
    print('PASS')
