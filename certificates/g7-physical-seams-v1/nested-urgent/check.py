"""One physical crossing, either direction, for four overlapping real sevens."""
from functools import lru_cache

if not __debug__:
    raise RuntimeError("run without -O")

L = (25,44,72,82,99)
R = (20,46,57,105)


def prefix(k):
    return (1<<k)-1


def bits(m):
    while m:
        yield m&-m
        m &= m-1


def safe(H,n):
    @lru_cache(None)
    def defend(b,w):
        if any(e&b==e for e in H):
            return False
        free = prefix(n)^b^w
        for v in bits(free):
            a = b|v
            if any(a&e==e for e in H):
                return False
            if not any(defend(a,w|y) for y in bits(free^v)) and not defend(a,w):
                return False
        return True
    return defend


def main():
    x = tuple(3-i for i in range(7))
    y = tuple(6+i for i in range(7))
    assert len(set(x+y+(4,5)))==16
    for k in range(1,5):
        assert set(x[:k]+y[:5-k]+(4,5))==set(range(4-k,11-k))
    # Each of the two common pads can be charged against its own vertical mate.
    goals = L+tuple(t<<7 for t in R)+tuple(
        prefix(k)|(prefix(5-k)<<7) for k in range(1,5))
    assert safe(goals,14)(0,0)
    solo = safe(L,7)
    assert solo(0,0) and safe(R,7)(0,0)
    arms = [(safe(L+(prefix(i),),7)(0,0),
             safe(R+(prefix(5-i),),7)(0,0)) for i in range(1,5)]
    assert arms==[(False,True)]*3+[(False,False)]
    b=w=0
    for i,j in ((3,6),(0,4),(2,5)):
        assert not (b|w)&((1<<i)|(1<<j))
        b |= 1<<i
        assert not solo(b,w)
        choices = [z for z in bits(127^b^w) if solo(b,w|z)]
        assert choices==[1<<j]
        w |= 1<<j
    assert b|2==prefix(4) and w==112
    # Reverse direction: after right 0, left 0123 is a hard target.
    assert not safe(L+(prefix(4),),7)(0,0)
    print("physical WHITE; sole double-nonhard cut 4; either direction forceable")
    # Sharp distance six: pairs on the five inner positions with private mates.
    pairs = [((j,0),(j,1)) for j in range(1,6)]
    assert len({x for p in pairs for x in p})==10
    assert set(range(7))-{u[0] for u,v in pairs}=={0,6}


if __name__=="__main__":
    main()
