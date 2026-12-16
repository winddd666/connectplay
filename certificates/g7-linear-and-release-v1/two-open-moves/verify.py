"""Two near replies and a fresh matching after any second Black move."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

O = (0,0)
D = ((1,0),(0,1),(1,1),(1,-1))
ALPHABET = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHI'
OFFSETS = [(a,b) for a,b in combinations([i for i in range(-6,7) if i],2)
           if max(0,a,b)-min(0,a,b)<=6]


def add(p,d,t=1):
    return p[0]+t*d[0],p[1]+t*d[1]


def norm(q):
    return max(map(abs,q))


def white(q):
    return add(q,(0,1) if q[1]==0 and abs(q[0])<=3 else (1,0))


def patches():
    data = {}
    for row in Path(__file__).with_name('patches.txt').read_text().splitlines():
        x,y,code = row.split()
        q = int(x),int(y)
        fields = code.split('/')
        assert len(fields)==8 and q not in data
        pairs = []
        for col,s in enumerate(fields):
            p = O if col<4 else q
            for c in s:
                a,b = OFFSETS[ALPHABET.index(c)]
                pairs.append((add(p,D[col%4],a),add(p,D[col%4],b)))
        data[q]=pairs
    return data


def star(p,swap=0):
    for i,d in enumerate(D):
        a,b = (1,3) if i<2 else ((1,2) if i==2+swap else (2,3))
        for t in (-1,1):
            yield add(p,d,t*a),add(p,d,t*b)


@lru_cache(None)
def through(p):
    return frozenset(frozenset(add(p,d,i-j) for i in range(7))
                     for d in D for j in range(7))


def safe(B,W,pairs,radius):
    ends = {p for a in pairs for p in a}
    if len(ends)!=2*len(pairs) or B&W or ends&(B|W):
        return False
    if any(min(norm(add(p,b,-1)) for b in B)>radius for p in ends):
        return False
    paid = set()
    for u,v in pairs:
        paid.update(through(u) & through(v))
    for b in B:
        if any(not e&W and e not in paid for e in through(b)):
            return False
    load = Counter()
    for v in ends:
        for e in through(v):
            if e not in paid and not e&W:
                load[e]+=1
                if load[e]>2:
                    return False
    return True


def get_matching(q,data):
    # The exceptional horizontal replies are asymmetric. Otherwise
    # translating to exchange the two Black centers preserves both east
    # replies. Reflection in the horizontal axis preserves east as well.
    first = q if q[0]<0 and (q[1]!=0 or q[0]<-3) else O
    rel = q if first==O else (-q[0],-q[1])
    canon = (rel[0],abs(rel[1]))
    sign = -1 if rel[1]<0 else 1
    def undo(p):
        return first[0]+p[0],first[1]+sign*p[1]
    if canon in data:
        return [(undo(a),undo(b)) for a,b in data[canon]],canon

    B,W = {O,q},{(1,0),white(q)}
    for a,b in product((0,1),repeat=2):
        pairs = {tuple(sorted(e)) for e in list(star(O,a))+list(star(q,b))
                 if not set(e)&(B|W)}
        if safe(B,W,pairs,3):
            return list(pairs),None
    raise ValueError(q)


def main():
    assert len(OFFSETS)==len(ALPHABET)==45
    data=patches()
    first=[p for p in star(O) if (1,0) not in p]
    assert safe({O},{(1,0)},first,3)
    counts=Counter()
    used=set()
    for q in product(range(-12,13),repeat=2):
        if q in (O,(1,0)):
            continue
        B,W={O,q},{(1,0),white(q)}
        pairs,key=get_matching(q,data)
        assert len(W)==2 and not B&W and norm(add(white(q),q,-1))==1
        assert safe(B,W,pairs,5)
        if key is not None:
            used.add(key)
        counts["table" if key is not None else "stars"]+=1
        counts["north" if white(q)[1]!=q[1] else "east"]+=1
    assert len(data)==80 and used==set(data)
    assert counts['east']==618 and counts['north']==5
    print("All 623 legal near placements pass:",dict(counts))
    print("All 80 canonical rows checked; separation >=13 by disjoint windows.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("please leave assertions enabled")
    main()
