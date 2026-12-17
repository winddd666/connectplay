"""Local endgames and arithmetic for the nonlinear three-load bound (stdlib)."""
from fractions import Fraction
from functools import cache
from itertools import combinations

F = frozenset
discount = Fraction(1, 16*30008)


@cache
def white(goals):
    """No conversion to linear hypergraphs, not even at an interior node."""
    if not goals:
        return True
    if min(map(len, goals)) < 2:
        return False
    active = F.union(*goals)
    return all(any(white(F(e-{b} for e in goals if w not in e))
                   for w in active-{b}) for b in active)


def decode(rows):
    return F(F(i for i in range(r.bit_length()) if (r >> i) & 1) for r in rows)


def endpoints(n, rows):
    # Delete the root pair 01 and put back x01; the other center y
    # has a third duty yij.  Distinct i,j may even coincide with 0 or 1.
    T = decode(rows)
    x, y = n, n+1
    count = 0
    for i, j in combinations(range(n), 2):
        H = T | {F((x,0,1)), F((y,i,j))}
        if any(sum(p in e for e in H) > 3 for p in range(n)):
            continue
        if n == 8:
            assert not white(H)
            count += 1
        else:
            for a,b in combinations(set(range(n))-{0,1,i,j}, 2):
                K = H | {F((x,y,a)), F((x,y,b))}
                if any(sum(p in e for e in K) > 3 for p in range(n)):
                    continue
                assert not white(K)
                count += 1
    return count


def chains():
    # Consecutive free spacings s_i >=1. Any triple span is <=6.
    maxima = []
    seq = [(0, s) for s in range(1,6)]
    for m in range(1,6):
        seq = [p+(z,) for p in seq for z in range(p[-1]+1,p[-2]+7)]
        maxima.append(max(len(set().union(*(set(range(p[j+2]-6,p[j]+1))
                                             for j in range(m)))) for p in seq))
    assert maxima == [5,6,7,12,13]
    return maxima


def check_arithmetic():
    # A room of undiscounted F >= k has discounted F >= R(k).
    def R(k):
        return k - Fraction(k-6,16)
    unit = 4 - discount
    assert 1-17*discount > Fraction(1,2) and 18*(Fraction(1,34)-discount) > Fraction(1,2)
    # Disjoint roots created by a free first Black move.
    assert min(R(7)-5,R(8)-6) > 0
    # A stick crossed at its endpoint changes one internal triple to a root.
    assert R(7)-5 > Fraction(19,10)
    assert R(7) + Fraction(19,10) + 2*unit - 16 > Fraction(1,2)
    assert R(9) + 2*unit - 16 > Fraction(1,2)
    # Windows lost at the three short pattern reductions.
    assert 2*unit + R(7) - max(7+5,13,12) > Fraction(1,2)
    for cost, bound in ((5,R(7)),(6,R(8))):
        assert 4*unit + bound - (12+5+cost) > Fraction(1,2)
        assert 2*unit + R(7) + bound - (6+10+cost) > Fraction(1,2)
        assert 2*unit + bound - (6+cost) > Fraction(1,2)
    assert unit*2 - 6 > Fraction(1,2)
    assert R(7) + Fraction(1,2) - 6 > Fraction(1,2)
    assert 1 - discount/4 == Fraction(1920511,1920512)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    check_arithmetic()
    print('Maximum window payments on one to five consecutive triples:', chains())
    counts = endpoints(8,(13,22,49,74,224)), endpoints(7,(21,42,82,97))
    assert counts == (15,30)
    print('Explicit BLACK endgames (eight-site / seven-site):', counts)
    print('Full-plane upper bound for fixed 2/3-site duties, load <=3:', 1-discount/4)
