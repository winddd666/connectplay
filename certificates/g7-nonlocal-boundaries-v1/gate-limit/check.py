"""Finite kernels for the incompleteness of monotone complementary ports."""
from functools import lru_cache


def bit(i):
    return 1 << i


def parse(text):
    return tuple(sum(bit(int(i)) for i in t) for t in text.split())


def bits(m):
    while m:
        yield m & -m
        m &= m - 1


def move(f, b, w):
    return tuple(sorted(set(e & ~b for e in f if not e & w)))


def support(f):
    n = 0
    for e in f:
        n |= e
    return n


@lru_cache(None)
def safe(f):
    if not f:
        return True
    if any(e.bit_count() < 2 for e in f):
        return False
    live = support(f)
    return all(any(safe(move(f, b, w)) for w in bits(live ^ b)) for b in bits(live))


def swap(f):
    return tuple((e & ~3) | ((e & 1) << 1) | ((e & 2) >> 1) for e in f)


def joined(f, r):
    n = support(f).bit_length()
    return tuple(sorted(f + tuple(e << n for e in r) + (1 | (3 << n), 2 | (12 << n))))


F = parse('023 024 134 234 235')
R = parse('135 045')
A21 = parse('124 0234 025 1256 045 245 456')
R1 = (parse('024') + tuple(e | bit(10) for e in parse('1256 1357 457 3567 18 028 389')))


def forced(f, i):
    return tuple(j for j in range(support(f).bit_length()) if j != i and safe(move(f, bit(i), bit(j))))


def physical():
    l = [(0, i) for i in range(6)]
    r = [(6, 0), (4, 0), (6, 1), (4, 1), (3, 3), (4, 2)]
    pads = [((x, y), (x, -1 if y == 0 else 2)) for x in (1, 2, 3, 5) for y in (0, 1)]
    pts = l + r + [p for e in pads for p in e]
    assert len(pts) == len(set(pts)) == 28
    for j in range(2):
        w = {(x, j) for x in range(7)}
        assert w <= set(pts) and w & set(l) == {l[j]}
        assert w & set(r) == set(r[2*j:2*j+2])
        assert sum(p in w for p in l + pts[12:20]) == 3
    for ps, fs in ((l, F), (l, swap(F)), (r, R)):
        for e in fs:
            t = {p for i, p in enumerate(ps) if e & bit(i)}
            assert len(t) == 3
            assert any(t <= {(x + a*i, y + b*i) for i in range(7)}
                       for x, y in t for a, b in [(0, 1), (1, -1)])


def compact():
    assert all(safe(q) for q in (F, swap(F), R))
    assert forced(F, 2) == (3,) and forced(F, 3) == (2,)
    assert move(F, bit(2), bit(3)) == parse('04')
    assert move(F, bit(3), bit(2)) == parse('14')
    # Direct B0..5 front ends: response w, residual, physical emergency pair.
    for i, (w, text, pair) in enumerate([(2, '134', '34'), (2, '34', '34'),
                                         (3, '04', '04'), (2, '14', '14'),
                                         (2, '13', '13'), (2, '134', '34')]):
        assert move(F, bit(i), bit(w)) == parse(text)
        assert parse(pair)[0] & parse(text)[0] == parse(pair)[0]
    assert set(move(F, 2, 1)) == set(parse('34 234 235'))
    for i, f in enumerate((F, swap(F))):
        g = joined(f, R)
        wins = tuple(b.bit_length()-1 for b in bits(support(g))
                     if not any(safe(move(g, b, w)) for w in bits(support(g) ^ b)))
        print('12-cell swap', i, 'winning Black openings', wins)
        assert wins == ((), (7,))[i] and safe(g) == (i == 0)


def handshake():
    # On the right number the borrowed real left terminal 1 as 6.
    assert safe(R + (3, 12 | 64))
    assert safe(R + (12, 3 | 64))
    assert forced(joined(F, R), 7) == (0,)
    for i, text in enumerate(('45 13 26', '35 04 26', '36 15 04',
                              '15 04 26', '05 13 26', '13 04 26')):
        pairs = parse(text)
        assert support(pairs) == 127 ^ bit(i)
        assert sum(t.bit_count() for t in pairs) == 6
        for e in move(R + (12 | 64,), bit(i), 0):
            assert any(p & e == p for p in pairs)


def original():
    assert support(A21) == 127 and support(R1) == 2047
    for h in (A21, swap(A21)):
        assert forced(h, 4) == (5,) and forced(h, 5) == (4,)
        print('18-cell original', '21' if h == A21 else '12', safe(joined(h, R1)))
        assert safe(joined(h, R1)) == (h != A21)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    physical()
    compact()
    handshake()
    original()
    print('PASS')
