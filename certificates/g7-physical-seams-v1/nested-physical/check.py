"""Exact physical two-window seam table. Requires the pinned sibling checker."""
from pathlib import Path
from hashlib import sha256
from runpy import run_path
from functools import lru_cache
from itertools import product, combinations_with_replacement
from collections import Counter

if not __debug__:
    raise RuntimeError("run without -O")

src = Path(__file__).resolve().parents[1]/"nested-four-tickets"/"check.py"
assert sha256(src.read_bytes()).hexdigest()=="f5974bcf0e0e174a20266a32ef60e2ec7a06570a4785fe8a6f3512d356e88fa7"
lib = run_path(str(src))
tree,eq,values = (lib[k] for k in ("tree","eq","values"))
cache = lru_cache(None)


def digits(s):
    return tuple(map(int,s))


names = "ABCDEFGHIJ"
scores = tuple(map(digits,("0","01","02","0012","0013","0023",
                          "00001123","00001233","00021133",
                          "0000000000132233","0000000001222333")))
boards = ((3,2,()),(3,2,("02",)),(3,1,("12",)),(2,1,()),
          (4,1,("012","013")),(4,1,("02","13")),(3,1,("012",)),
          (3,1,("02",)),(4,1,("12","023")),(5,2,("03","123","124")))


def position(n,s,words):
    H = [sum(1<<int(q) for q in e) for e in words]
    small,big = (1<<s)-1,(2<<s)-1
    return tuple(3 if any(x&e==e for e in H) else
                 2 if x&big==big else 1 if x&small==small else 0
                 for x in range(1<<n))


def geometry():
    for (n,s,_),(m,t,_) in product(boards,repeat=2):
        x = tuple(s-i for i in range(n))
        y = tuple(7-t+j for j in range(m))
        pads = set(range(s+1,7-t))
        assert max(x)<=3 and min(y)>=4
        assert n<=7 and m<=7
        assert set(x[:s+1])|pads|set(y[:t])==set(range(7))
        assert set(x[:s])|pads|set(y[:t+1])==set(range(1,8))


@cache
def moves(f,black):
    return frozenset(tuple(z for i,z in enumerate(f) if ((i>>j)&1)==black)
                     for j in range(len(f).bit_length()-1))


@cache
def safe(a,b,black=True):
    # Joint direct minimax, not the comparison preorder.
    if a[0]+b[0]>=3:
        return False
    if len(a)==len(b)==1:
        return True
    if black:
        return (all(safe(x,b,False) for x in moves(a,True)) and
                all(safe(a,y,False) for y in moves(b,True)))
    return (any(safe(x,b,True) for x in moves(a,False)) or
            any(safe(a,y,True) for y in moves(b,False)))


def tickets(k):
    v = [(i,) for i in range(3)]
    for _ in range(k):
        v = [a+b for a,b in product(v,repeat=2) if all(x<=y for x,y in zip(a,b))]
    return v


def status(a,b):
    simple = safe(a,b)
    for k in range(3):
        if any(safe(a,f) and safe(b,tuple(2-u for u in reversed(f)))
               for f in tickets(k)):
            assert simple
            return str(k)
    return "*" if simple else "-"


def main():
    lib["closure"]()
    # Same candidate list as in the pinned checker.
    listing = lib["scores"](3)
    for f in (lib["witness"],lib["extra"]):
        listing.extend((f,lib["dual"](f)))
    chosen = tuple(map(tree,scores))
    assert all(values[x][0]<3 and values[x][1]==0 for x in chosen)
    for f in listing:
        t = tree(f)
        if values[t][0]<3 and values[t][1]==0:
            assert sum(eq(t,v) for v in chosen)==1
    assert all(not eq(x,y) for i,x in enumerate(chosen) for y in chosen[:i])
    for t,u in zip(chosen,boards):
        assert eq(t,tree(position(*u)))
    geometry()
    assert safe(scores[10],scores[3]) and not safe(scores[10],scores[6])
    rows = ["".join(status(a,b) for b in scores[:10]) for a in scores[:10]]
    assert rows==["0000000000","00100-0110","0111--1--1","00100-0-20","00-00-0--0",
                  "0---------","00100-0-*0","01--------","01-2--*---","00100-0--0"]
    count = Counter(rows[i][j] for i,j in combinations_with_replacement(range(10),2))
    assert count=={"0":25,"1":7,"2":1,"*":1,"-":21}
    assert len(set(rows))==10
    assert len({tuple(z!="-" for z in r) for r in rows})==9
    # (probe, if White, if Black); G and D share the same physical class.
    decision = ("C",("E",("H",("F","A","B"),("I","D","J")),"C"),
                    ("A",("D",("E","E","I"),("B","H","F")),"X"))
    for i,want in enumerate("ABCDEFDHIJX"):
        where = decision
        depth = 0
        while len(where)>1:
            tag,y,n = where
            assert len(scores[names.index(tag)])<=8
            where = y if i<10 and rows[i][names.index(tag)]!="-" else n
            depth += 1
        assert where==want and depth<=4
    print(" ",names)
    for tag,row in zip(names,rows):
        print(tag,row)
    print(count)
    # Useful cross-reply upper bound in the unique exception.
    hand = dict(a=("v","bt wd"),b=("a","wd vc"),t=("a","wd vc"),
                v=("w","cd ab"),w=("d","av bt"),d=("w","vc ab"),c=("d","av bt"))
    for b,(w,right) in hand.items():
        pairs = right.split()
        assert len(set(b+w+"".join(pairs)))==2+2*len(pairs)
        assert set(b+w+"".join(pairs))<=set(hand)
        assert sum((i in "abt")!=(j in "abt") for i,j in [b+w]+pairs)<=1
        assert all(w in h or any(set(p)<=set(h) for p in pairs)
                   for h in ["abt","wd","vcd","abv","avw"])


if __name__=="__main__":
    main()
