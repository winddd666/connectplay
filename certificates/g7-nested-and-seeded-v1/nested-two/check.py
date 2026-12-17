"""Two nested real windows: exact upper by hand, computational cross-check through k=4."""
from collections import Counter
from functools import lru_cache
from itertools import product
cache = lru_cache(None)


def functions(k, m=2):
    f = [(z,) for z in range(m+1)]
    for _ in range(k):
        f = [a+b for a,b in product(f,repeat=2)
             if all(x<=y for x,y in zip(a,b))]
    return f


@cache
def options(f,black):
    return {tuple(z for i,z in enumerate(f) if ((i>>j)&1)==black)
            for j in range(len(f).bit_length()-1)}


def dual(f,m=2):
    return tuple(m-z for z in reversed(f))


@cache
def value(f):
    if len(f)==1:
        return f*2
    return (max(value(a)[1] for a in options(f,1)),
            min(value(a)[0] for a in options(f,0)))


A, B = (2,1), (1,0)


@cache
def P(f):
    assert value(f)==A
    return all(Q(a) for a in options(f,0) if value(a)==B)


def Q(f):
    assert value(f)==B
    return any(P(a) for a in options(f,1) if value(a)==A)


@cache
def form(f):
    # If Black starts at score 2 and White at 1, the hard+soft mode
    # and the two-ticket mode are separated by P. Reverse duality for B.
    if value(f)==A:
        return (1,2) if P(f) else (0,2,1,2)
    if value(f)==B:
        return dual(form(dual(f)))
    b,w = value(f)
    return (b,) if b==w else (w,b)


@cache
def sim(g,f):
    """Check directly that a Black attack on f can be run on g.

    A terminal score of f must be attainable on g even when White moves
    first. Every f-Black and g-White step can be matched, ignored, or
    answered internally. Each call drops at least one available ticket.
    """
    if any(a<b for a,b in zip(value(g),value(f))):
        return False
    for a in options(f,1):
        if not (any(sim(t,a) for t in options(g,1)) or sim(g,a)
                or any(sim(g,t) for t in options(a,0))):
            return False
    for a in options(g,0):
        if not (any(sim(a,t) for t in options(f,0)) or sim(a,f)
                or any(sim(t,f) for t in options(a,1))):
            return False
    return True


def check_scores():
    for k,n in enumerate((3,6,20,168,7581)):
        allf = functions(k)
        assert len(allf)==n
        for g in allf:
            f = form(g)
            assert form(dual(g))==dual(f)
            assert sim(g,f) and sim(f,g)
        print("k",k,"gates",len(allf),"forms",len(set(map(form,allf))))

def white(h,n):
    @cache
    def solve(b,w):
        if any(e&b==e for e in h):
            return False
        for i in range(n):
            x = 1<<i
            if x&(b|w):
                continue
            if any(e&(b|x)==e for e in h):
                return False
            if not any(solve(b|x,w|y)
                       for y in [0]+[1<<j for j in range(n)]
                       if not y&(b|w|x)):
                return False
        return True
    return solve(0,0)


def test(f,h,n,m):
    goals = tuple(h)+tuple(((1<<(m+1-z))-1)|(x<<n)
                         for x,z in enumerate(f) if z)
    return white(goals,n+len(f).bit_length()-1)

def example():
    L,R = (), (10,13)        # right index order v,w,c,d
    for k in range(3):
        viable = [g for g in functions(k)
                  if test(g,L,2,2) and test(dual(g),R,4,2)]
        print("k",k,"compatible",len(viable))
        if k<2:
            assert not viable
        else:
            assert (0,2,1,2) in viable
    assert not white((3,5),3)            # ab, ax
    assert not white(R+(3,),4)           # wd, vcd, vw
    assert not white(R+(17,),5)          # wd, vcd, vx

    # Physical replay. On-window pads x=2..5 have vertically paired mates.
    pts = {q:(j,0) for j,q in enumerate("ba2345vw")}
    pts.update(c=(8,2), d=(7,1))
    pts.update({q:(i,-1) for i,q in enumerate("ijkl",2)})
    L = set("ab23ij")
    R = set(pts)-L
    assert len(set(pts.values()))==len(pts)==14
    pads = ["2i","3j","4k","5l"]
    lines = ["ba2345v","a2345vw"]
    for j,e in enumerate(lines):
        assert [pts[q] for q in e]==[(x,0) for x in range(j,j+7)]
    for p,q in pads+["wd"]:
        assert (pts[p][0]==pts[q][0] and abs(pts[p][1]-pts[q][1])==1)
        assert (p in L)==(q in L)
    assert [pts[q] for q in "vdc"]==[(6+i,i) for i in range(3)]
    pair_table = {"a":("v","wd"), "b":("a","wd vc"),
                  "v":("w","cd ab"), "w":("d","av"),
                  "d":("w","vc ab"), "c":("d","av")}
    for b,(w,s) in pair_table.items():
        pairs = s.split()+pads
        assert len(set(b+w+"".join(pairs)))==2+2*len(pairs)
        for e in lines+pads+["wd","vcd"]:
            assert w in e or any(set(p)<=set(e) for p in pairs)
        assert sum((p in L)!=(q in L) for p,q in [b+w]+pairs)<=1
    print("two nested sevens: ticket optimum 2, useful cross-replies 1")


if __name__=="__main__":
    check_scores()
    example()
