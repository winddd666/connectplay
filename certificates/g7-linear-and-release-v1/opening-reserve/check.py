"""Exact first-round reserve tests. Standard library, no external solver."""
from itertools import combinations, product

D = ((1,0),(0,1),(1,1),(1,-1))
O = (0,0)
STAR = (((-3,-1),(1,3)), ((-3,-1),(1,3)),
        ((-2,-1),(1,2)), ((-3,-2),(2,3)))
EDGE = ({(0,-4),(0,-3)}, {(0,1),(0,2)},
        {(1,-1),(2,-2)}, {(3,3),(4,4)})


def square(r):
    return set(product(range(-r,r+1), repeat=2))


def windows(box):
    for x,y in box:
        for a,b in D:
            e = frozenset((x+i*a,y+i*b) for i in range(7))
            if e<=box:
                yield e


def pattern(t):
    return [{(a*i,b*i) for i in pair}
            for (a,b),axis in zip(D,t) for pair in axis]


def positive(box, pairs, white, f):
    ends = set().union(*pairs)
    assert len(ends)==2*len(pairs) and not ends & {O,white}
    assert ends<=box
    missing,exact = [],0
    for e in windows(box):
        if any(p<=e for p in pairs):
            continue
        if O in e or len(e-ends)<f:
            assert white in e
            missing.append(e)
        elif white not in e and len(e-ends)==f:
            exact+=1
    return missing,exact


def bits(x):
    while x:
        a = x & -x
        yield a.bit_length()-1
        x ^= a


def obstruction(box,r,white_options):
    """Fail iff there is a feasible matching for at least one White reply.

    Board-exterior replies are represented by a sentinel touching no window.
    Noncollinear or too-long pairs need not be used: removing them costs
    no actual paired window and only helps the free-site test.
    """
    sites = sorted((square(r)&box)-{O})
    choices = sorted(white_options)
    idx = {x:i for i,x in enumerate(sites)}
    wi = {x:i for i,x in enumerate(choices)}
    edges = [e for e in windows(box) if O in e or len(e & idx.keys())>=2]
    edges.sort(key=lambda e:(len(e & idx.keys()),sorted(e)))
    # Each edge has masks of potential pairing sites, and potential Whites.
    locations = [sum(1<<idx[x] for x in e if x in idx) for e in edges]
    replies = [sum(1<<wi[x] for x in e if x in wi) for e in edges]
    hits = [sum(1<<i for i,e in enumerate(edges) if x in e) for x in sites]
    white_hits = [sum(1<<i for i,e in enumerate(edges) if x in e)
                  for x in choices]+[0]
    initial = sum(1<<i for i,e in enumerate(edges) if O in e)
    capacity = [sum(1<<i for i,m in enumerate(locations) if m.bit_count()==k)
                for k in range(8)]
    nodes = 0

    def remove(g,j):
        # g[k] = windows with k remaining endpoint candidates.
        a = hits[j]
        return [(v & ~a)|(u & a) for v,u in zip(g,g[1:]+[0])]

    def search(free,need,seen,safe,w,g):
        nonlocal nodes
        nodes+=1
        if not w:
            return False
        while True:
            # A required window with <2 candidates must contain White.
            for j in bits((g[0]|g[1]) & need):
                w &= replies[j]
                if not w:
                    return False
            if w.bit_count()<=7:
                possible,guaranteed = 0,-1
                for t in bits(w):
                    possible |= white_hits[t]
                    guaranteed &= white_hits[t]
            else:
                # Safe overestimate for banning; no seven contains >7 replies.
                possible,guaranteed = -1,0
            want = need & ~guaranteed
            if not want:
                return True
            # An unshieldable, unpaired window with one old endpoint and
            # one candidate cannot use that candidate as a new endpoint.
            ones = seen & ~safe & g[1] & ~possible
            if not ones:
                break
            ban = 0
            for j in bits(ones):
                ban |= locations[j] & free
            free &= ~ban
            for j in bits(ban):
                g = remove(g,j)

        for mask in g[2:]:
            if mask & want:
                break
        sel = mask & want
        if sel & ~possible:
            sel &= ~possible
        j = (sel & -sel).bit_length()-1
        # Split the White domain. In the pair branch White is outside
        # this entire window, hence neither selected endpoint can be White.
        if w & replies[j]:
            if search(free,need^(1<<j),seen,safe|(1<<j),w&replies[j],g):
                return True
        rest = w & ~replies[j]
        if not rest:
            return False
        for s,t in combinations(bits(locations[j]&free),2):
            a,b = hits[s],hits[t]
            paid = safe | (a&b)
            # A previously touched window gains a second endpoint; one
            # taking both new endpoints immediately has an internal pair.
            new = (need | ((a|b)&seen)) & ~paid
            if search(free^(1<<s)^(1<<t),new,seen|a|b,paid,rest,
                      remove(remove(g,s),t)):
                return True
        return False

    assert not search((1<<len(sites))-1,initial,0,0,
                      (1<<len(white_hits))-1,capacity)
    return nodes


def main():
    # Entirely local lower bounds. For radius R every window that can
    # witness failure is within R+6 of O.
    for f,r,t in [(4,2,(((-2,-1),(1,2)),)*4),(5,3,STAR)]:
        missing,exact = positive(square(r+6),pattern(t),None,f)
        assert not missing
        print("plane, radius",r,"reserve",f,"tight cold",exact)
    half = {(x,y) for x,y in square(10) if x>=-2}
    missing,exact = positive(half,EDGE,(4,0),6)
    assert len(missing)==6 and sum(O in e for e in missing)==3
    assert all({(0,-4),(2,-2)}<=e for e in missing if O not in e)
    print("edge crossing: three horizontal + three displaced diagonal payments")
    for a,r in [(0,3),(1,3),(2,3),(3,4),(4,4)]:
        box = set(product(range(-a,10-a),range(-9,10)))
        count = obstruction(box,r,{z for z in box if z!=O and z[1]>=0})
        print("width 10, left distance",a,"radius",r,"UNSAT, nodes",count)
    box = square(9)
    count = obstruction(box,5,{(x,y) for x,y in box if x>=y>=0 and x>0})
    print("center, 19x19, radius 5: UNSAT, nodes",count)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("please leave assertions enabled")
    main()
