"""Vertical fan-out in the physical 232 ledger: no opening seed needed."""
from functools import lru_cache

# (label,x,y) rows and line duties keyed by the true local labels.
O = {37: (4, 2), 49: (5, 3), 43: (5, 2), 50: (6, 2), 42: (4, 3), 48: (4, 4), 36: (3, 3), 38: (5, 1), 56: (7, 2), 57: (8, 1), 32: (5, 0), 44: (6, 1)}
FO = frozenset(map(frozenset, [(37, 49), (56, 57), (49, 50, 48), (37, 42, 48), (49, 42, 36), (56, 32, 44), (37, 43, 50, 56), (49, 43, 38, 32), (38, 57, 44)]))
P = {9: (4, -3), 21: (5, -2), 16: (5, -3), 22: (6, -3), 15: (4, -2), 20: (4, -1), 8: (3, -2), 10: (5, -4), 25: (3, 1), 26: (4, 0), 2: (2, -2), 14: (3, -1)}
FP = frozenset(map(frozenset, [(9, 21), (25, 26), (9, 16, 22), (21, 22, 20), (21, 16, 10), (26, 2, 14), (9, 15, 20, 26), (21, 15, 8, 2), (8, 25, 14)]))
R = {17: (6, -4), 12: (7, -5), 23: (7, -4), 24: (8, -4), 11: (6, -5), 0: (6, -6), 5: (5, -5), 29: (7, -3)}
FR = frozenset(map(frozenset, [(17, 12), (17, 23, 24), (12, 24, 0), (17, 11, 0), (12, 11, 5), (12, 23, 29), (17, 5, 29)]))
Q = frozenset((38,44))
U = frozenset((32,38,43))
PAIR = frozenset((56,57))
V = frozenset((10,16,21))
D = frozenset((16,21,5))


def after(f,b=None,w=None):
    return frozenset(e-{b} for e in f if w not in e)


@lru_cache(None)
def safe(f):
    if not f:
        return True
    if min(map(len,f)) < 2:
        return False
    active = set().union(*f)
    for b in active:
        if not any(safe(after(f,b,w)) for w in active-{b}):
            return False
    return True


def pts(block,e):
    return {block[j] for j in e}


def H(x,y):
    return {(x+k,y) for k in range(7)}


def main():
    assert not (set(P.values()) & set(R.values()))
    assert all(safe(f) for f in (FO,FP,FR))
    assert PAIR in FO and V in FP
    assert pts(O,Q) <= H(0,1) & H(1,1)
    assert O[57] in H(6,1)
    assert R[17] in H(1,-4)
    # No seed: exactly which fresh entries can make the upper guard?
    wins = {}
    for b in O:
        ws = {w for w in O if w!=b and safe(after(FO|{U},b,w))}
        if ws:
            wins[b] = ws
    assert set(O)-set(wins) == {37,56}
    assert not safe(FO|{U})
    assert safe(after(FO|{Q,U},57,56))
    # Both activations of the previous seeded relay also allow the fan.
    assert safe(after((FO-{PAIR})|{Q,U},57))
    assert safe(after(after((FO-{PAIR})|{Q,U},57),56,44))
    assert safe(after(FO|{Q,U},None,57))
    # The five windows containing V are paid by U (one) and D (four).
    assert pts(P,V) == {(5,-4),(5,-3),(5,-2)}
    assert pts(P|R,D) == {(5,-5),(5,-3),(5,-2)}
    for start in range(-8,-3):
        t = {(5,start+j) for j in range(7)}
        assert pts(P,V) <= t
        assert (pts(O,U) <= t) == (start == -4)
        assert (pts(P|R,D) <= t) == (start < -4)
    # P first 10, White 17 at R. Neither fragment by itself is a guard.
    s = after(FP-{V},10)
    t = after(FR,None,17)
    assert not safe(s|{D-{5}}) and not safe(t|{frozenset((5,))})
    f = s|t|{D}
    assert safe(f)
    for a,b in [(16,21),(21,16)]:
        g = after(f,a,9)
        assert safe(g)
        assert safe(after(g,b,5))
    print('U activation: 10/12 openings. D+U pay 4+1 vertical sevens.')
    print('Both orders of actual V release PASS')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    main()
