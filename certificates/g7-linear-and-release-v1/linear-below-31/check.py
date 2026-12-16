"""Linear rank 2/3, load three: eliminate every pure 31/8 component.

Self-contained. The low-order incidence routines (bits through exact)
are adapted in place from the linear-three-load verifier at connectplay
54d596712833bbe4b7b32b3f941a44bc0e085f68. Only these routines, not its
result, are needed by the enumeration here. Python 3.10+, no dependencies.
"""
from collections import Counter
from functools import lru_cache, reduce
from itertools import combinations, combinations_with_replacement, permutations, product
from operator import or_


def bits(x):
    while x:
        p = x & -x
        yield p
        x ^= p


def canonical(n, H):
    """Keep root pair first; refine incidence colors, individualize ties."""
    V = tuple(1 << i for i in range(n))
    L = {v: [e for e in H if v & e] for v in V}

    def visit(colors):
        while True:
            sig = {x: (s, tuple(sorted(tuple(sorted(colors[y] for y in bits(x ^ e)))
                                       for e in L[x]))) for x, s in colors.items()}
            ids = {s: i for i, s in enumerate(sorted(set(sig.values())))}
            refined = {x: ids[t] for x, t in sig.items()}
            if len(ids) == len(set(colors.values())):
                break
            colors = refined
        groups = {}
        for v, c in refined.items():
            groups.setdefault(c, []).append(v)
        if len(groups) == n:
            return tuple(sorted(sum(1 << refined[v] for v in bits(h)) for h in H))
        i = min((len(g), i) for i, g in groups.items() if len(g) > 1)[1]
        return min(visit({v: 2*r + int(v == z) for v, r in refined.items()})
                   for z in groups[i])

    return visit({v: int(v > 2) for v in V})


@lru_cache(None)
def topologies(i, j):
    """Partition 2(i+j) endpoint slots; quotient only by explicit symmetries."""
    def grow(s, q):
        if len(s) == 2*(i+j):
            yield s
            return
        for z in range(q+2):
            yield from grow(s+(z,), max(q, z))
    out = []
    for R in grow((), -1):
        G = tuple(zip(R[::2], R[1::2]))
        if any(set(G[a]) & set(G[b]) for a, b in combinations(range(i+j), 2)
               if (a < i) == (b < i)):
            continue
        poses = set()
        for r, s in product(permutations(G[:i]), permutations(G[i:])):
            for Q in [r+s] + ([s+r] if i == j else []):
                for f in product((1, -1), repeat=i+j):
                    seq = [p for t, z in enumerate(Q) for p in z[::f[t]]]
                    order = {}
                    poses.add(tuple(order.setdefault(p, len(order)) for p in seq))
        if R == min(poses):
            out.append(G)
    return tuple(out)


def linear(H):
    return all((u & v).bit_count() < 2 for u, v in combinations(H, 2))


def bounded(H):
    return all(sum(bool(e & v) for e in H) <= 3 for v in bits(reduce(or_, H)))


def allowed(H):
    if not linear(H) or not bounded(H):
        return False
    for axis in H:
        for a, b in combinations(bits(axis), 2):
            L = [e for e in H if e != axis and e & a and e.bit_count() == 3]
            R = [e for e in H if e != axis and e & b and e.bit_count() == 3]
            if len(L) == len(R) == 2 and all(x & y for x in L for y in R):
                return False
    return True


def active(H, b, y):
    """Rooted components after Black b, White y. None means impossible."""
    Q = [e & ~b for e in H if not e & y]
    if any(e.bit_count() < 2 for e in Q):
        return None
    pairs = [e for e in Q if e.bit_count() == 2]
    out = []
    for p in pairs:
        S = p
        while True:
            part = [e for e in Q if e & S]
            new = reduce(or_, part)
            if new == S:
                break
            S = new
        if any(g != p and g & S for g in pairs):
            return None
        d = 3*S.bit_count() - 4*(len(part)-1)
        if d < 4 or (d < 6 and any(sum(bool(e & x) for e in part) < 3 for x in bits(p))):
            return None
        out.append(S)
    return tuple(out)


# A chamber's touching groups: 1 denotes external, 2 internal.
MIN = {(1,): 3, (1, 1): 3, (1, 2): 6, (2, 1): 6, (2, 2): 9, (2,): 4}


@lru_cache(None)
def options(T, n, t):
    d = 3*n - 4*t
    if d < MIN[T] or n < 1 or t < 0 or t >= n:
        return ()
    out = []
    if 2 in T:
        if T == (1, 2):
            return tuple((H, X[::-1]) for H, X in options((2, 1), n, t))
        # Activate the first internal port. All choices for the other port.
        for H in roots(n, t):
            if len(T) == 1:
                out.append((H, (3,)))
                continue
            for z in combinations(bits((1 << n)-1), T[1]):
                m = sum(z)
                if linear(H+(m,)) and bounded(H+(3, m)):
                    out.append((H, (3, m)))
        return tuple(out)
    if n == 1:
        return (((), (1,)*len(T)),)
    # Activate the first external port at x. After Black x, the branches
    # are rooted at disjoint pairs. Inverse step: restore x to each pair.
    for q in (1, 2):
        for H, groups in internal(q, n-1, t-q):
            J = tuple(v << 1 for v in H) + tuple((v << 1) | 1 for v in groups)
            if len(T) == 1:
                out.append((J, (1,)))
                continue
            for z in bits((1 << n)-1):
                if z != 1 and d < 5:
                    continue
                if z == 1 and q == 2:
                    continue
                if sum(bool(e & z) for e in J) <= 2:
                    out.append((J, (1, z)))
    return tuple(out)


@lru_cache(None)
def internal(q, n, t):
    if q == 0:
        return (((), ()),) if n == t == 0 else ()
    if n < 2*q or t < 0 or 3*n-4*t < 4*q:
        return ()
    out = []
    for a in ([n] if q == 1 else range(2, n-2*(q-1)+1)):
        for b in ([t] if q == 1 else range(t+1)):
            if 3*a-4*b < 4 or 3*(n-a)-4*(t-b) < 4*(q-1):
                continue
            for H in roots(a, b):
                for J, P in internal(q-1, n-a, t-b):
                    out.append((H + tuple(z << a for z in J),
                                (3,) + tuple(z << a for z in P)))
    return tuple(out)


def blocks(T, n, t):
    if not T:
        if n == t == 0:
            yield (), ()
        return
    if 3*n-4*t < sum(MIN[s] for s in T):
        return
    for a in ([n] if len(T) == 1 else range(1, n-len(T)+2)):
        for b in ([t] if len(T) == 1 else range(t+1)):
            if 3*(n-a)-4*(t-b) < sum(MIN[s] for s in T[1:]):
                continue
            for H, ports in options(T[0], a, b):
                for J, P in blocks(T[1:], n-a, t-b):
                    yield (H + tuple(z << a for z in J),
                           (ports,) + tuple(tuple(z << a for z in L) for L in P))


@lru_cache(None)
def roots(n, t):
    """Necessary rooted templates, not a claim all generated games are White."""
    d = 3*n - 4*t
    if n == 2 and t == 0:
        return ((),)
    if d < 4 or n < 3 or t < 1 or t >= n:
        return ()
    out, seen = set(), set()
    for i in (1, 2):
        for j in range(i+1):
            if i+j > t or (d < 6 and j < 2):
                continue
            for G in topologies(i, j):
                T = tuple(tuple(e.count(v) for e in G if v in e)
                          for v in range(1+max(map(max, G))))
                if 6-4*(i+j)+sum(MIN[q] for q in T) > d:
                    continue
                for H, ports in blocks(T, n-2, t-i-j):
                    A = [1 if k < i else 2 for k in range(i+j)]
                    for r, p in enumerate(ports):
                        for w, e in zip(p, (k for k, g in enumerate(G) if r in g)):
                            A[e] |= w << 2
                    J = tuple(A) + tuple(z << 2 for z in H)
                    if not allowed(J+(3,)):
                        continue
                    C = canonical(n, J)
                    if C in seen:
                        continue
                    seen.add(C)
                    V = (1 << n)-1
                    if all(any(active(C+(3,), x, y) is not None for y in bits(V ^ x))
                           for x in bits(V)):
                        out.add(C)
    return tuple(sorted(out))


def clique_sets(U, H, P):
    """Each Black b gives a union of allowed cliques of port pairs."""
    all_pairs = (1 << len(P))-1
    rows = []
    for b in bits(U):
        if b == 1 or active(H, b, 0) is not None:
            continue  # 1 is the original Black v; 0 denotes answering at w
        C = set()
        for y in bits(U ^ b):
            A = active(H, b, y)
            if A is None:
                continue
            for chosen in (0,) + A:
                forbidden = (reduce(or_, A, 0) ^ chosen) | (b if chosen else 0)
                g = sum(1 << i for i, e in enumerate(P) if e & y or not e & forbidden)
                C.add(g)
        if all_pairs in C:
            continue
        if not C:
            return [()]
        rows.append(tuple(g for g in C if not any(g != h and h & g == g for h in C)))
    return sorted(rows, key=lambda row: sum(e.bit_count() for e in row))


def glue(R):
    # Join the activated pairs to v (bit 1); postpone w (bit U+1).
    H, shift = [], 1
    for _, n, C in R:
        H.append((3 << shift) | 1)
        H.extend(e << shift for e in C)
        shift += n
    w = 1 << shift
    U = w-1
    avail = [x for x in bits(U) if sum(bool(x & e) for e in H) < 3]
    P = [a | b for a, b in combinations(avail, 2) if not any(e & a and e & b for e in H)]
    rows = clique_sets(U, H, P)
    ok = [sum(1 << j for j, h in enumerate(P) if i < j and not e & h)
          for i, e in enumerate(P)]
    # If the common triple exists, its pair containing v is first in P
    # among the selected pairs, by combinations() order.
    for i, a in enumerate(P):
        if bool(a & 1) != (len(R) <= 2):
            continue
        c2, filters = ok[i], []
        for row in rows:
            g = [r & c2 for r in row if r >> i & 1]
            c2 &= reduce(or_, g, 0)
            filters.append(g)
        for jj in bits(c2):
            j = jj.bit_length()-1
            if len(R) == 1:
                yield tuple(H) + (a | w, P[j] | w)
                continue
            c3 = c2 & ok[j]
            for g in filters:
                c3 &= reduce(or_, (r for r in g if r & jj), 0)
            for kk in bits(c3):
                yield tuple(H) + (a | w, P[j] | w, P[kk.bit_length()-1] | w)


def exact(H):
    """Plain minimax on unblocked residual triples. No structural pruning."""
    @lru_cache(None)
    def white(S):
        if not S:
            return True
        if any(e.bit_count() < 2 for e in S):
            return False
        V = reduce(or_, S)
        for x in sorted(bits(V), key=lambda z: -sum(4-e.bit_count() for e in S if e & z)):
            if not any(white(tuple(e & ~x for e in S if not e & y)) for y in bits(V ^ x)):
                return False
        return True
    result = white(H)
    white.cache_clear()
    return result



def bitset(*labels):
    return sum(1 << i for i in labels)


A8 = (13, 22, 49, 74, 224)
SHELL = canonical(8, A8)


def leaf_games():
    # The naked five triples require White to stay inside on every first move.
    assert all(not exact(tuple(g & ~x for g in A8)) for x in bits(255))
    # Outside parent at 8; lost White vertex at 9. 10,11 are fresh.
    stem = A8 + (bitset(0, 1, 8),)
    same = split = 0
    for x, y in combinations(range(2, 8), 2):
        H = stem + (bitset(9, x, y),)
        if linear(H):
            assert not exact(H)
            same += 1
        for a, b in ((10,11), (8,11), (10,8)):
            H = stem + (bitset(9, x, a), bitset(9, y, b))
            assert not exact(H)
            split += 1
    assert (same, split) == (8, 45)
    print('Naked A8: all eight single sites hot; added two contacts:', same, split)


def terminal(n, H):
    """Find a literal pendant shell away from the external vertex n."""
    outside = 1 << n
    G = H + (outside | 3,)
    for e in G:
        for x in bits(e):
            R = e ^ x
            while not R & (x | outside) and R.bit_count() <= 8:
                J = tuple(g for g in G if g != e and g & R)
                U = reduce(or_, J, R)
                if U != R:
                    R = U
                    continue
                if R.bit_count() == 8 and len(J) == 5:
                    V = list(bits(e ^ x)) + list(bits(R & ~e))
                    C = tuple(sum(1 << i for i, z in enumerate(V) if z & g) for g in J)
                    if canonical(8, C) == SHELL:
                        return True
                break
    return False


# A previous checker already generates every necessary small rooted template.
# Larger ones use the clean, no-pendant-shell grammar below.
COST = {'single': 3, 'same': 3, 'path': 5, 'internal': 5, 'IE': 6, 'EI': 6, 'II': 9}
KIND = {(1,): 'single', (2,): 'internal', (1,2): 'EI', (2,1): 'IE', (2,2): 'II'}


def formats(G):
    types = tuple(tuple(e.count(v) for e in G if v in e)
                  for v in range(1 + max(map(max, G))))
    for T in product(*[('same', 'path') if q == (1,1) else (KIND[q],) for q in types]):
        # A duplicated non-loop edge must have two different contact sites
        # at some end. A four-cycle of four common contacts collides on its axis.
        if all(t == 'same' for t in T) and len(G) == 4:
            continue
        if any(set(e) == set(f) and len(set(e)) == 2 and
               all(T[v] == 'same' for v in e) for e, f in combinations(G, 2)):
            continue
        yield T


@lru_cache(None)
def branches(q, n, t):
    if q == 0:
        return (((), ()),) if (n, t) == (0, 0) else ()
    if n < q * 2 or t < 0 or 3*n-4*t < 5*q:
        return ()
    out = []
    for a in ([n] if q == 1 else range(2, n-2*q+3)):
        for b in ([t] if q == 1 else range(t+1)):
            if 3*a-4*b < 5 or 3*(n-a)-4*(t-b) < 5*(q-1):
                continue
            for H in clean(a,b):
                for J,P in branches(q-1,n-a,t-b):
                    out.append((H + tuple(e << a for e in J),
                                (3,) + tuple(z << a for z in P)))
    return tuple(out)


@lru_cache(None)
def chamber(kind,n,t):
    d = 3*n-4*t
    if n < 1 or t < 0 or t >= n or d < COST[kind]:
        return ()
    assert kind != 'II'
    if kind == 'internal':
        return tuple((H, (3,)) for H in clean(n,t))
    out = []
    if kind in ('EI','IE'):
        # One root end is off cycles. The other port is free to use any point.
        for H in clean(n,t,True):
            for z in bits((1 << n)-1):
                if bounded(H+(3,z)):
                    out.append((H, (z,3) if kind == 'EI' else (3,z)))
        return tuple(out)
    # A single contact, two coincident contacts, or two distinct ones.
    # In the last case the unique shortest spine has ell triples and 2*ell+1
    # vertices. Each extra branch contributes d_i-4 >= 1.
    lengths = range(1,(d-3)//2+1) if kind == 'path' else [0]
    for ell in lengths:
        a = 2*ell+1
        spine = tuple(7 << (2*i) for i in range(ell))
        ports = (1,) if kind == 'single' else (1,1 << (a-1))
        for q in range(d-3-2*ell+1):
            for J,P in branches(q,n-a,t-ell-q):
                for taps in combinations_with_replacement(range(a),q):
                    H = spine + tuple(e << a for e in J) + tuple(
                        (e << a) | (1 << z) for e,z in zip(P,taps))
                    if bounded(H+ports):
                        out.append((H,ports))
    return tuple(out)


def chambers(T,n,t):
    if not T:
        if n == t == 0:
            yield (), ()
        return
    rest = sum(COST[q] for q in T[1:])
    if n < len(T) or t < 0 or 3*n-4*t < COST[T[0]] + rest:
        return
    for a in ([n] if len(T) == 1 else range(1,n-len(T)+2)):
        for b in ([t] if len(T) == 1 else range(t+1)):
            if 3*(n-a)-4*(t-b) < rest:
                continue
            for H,P in chamber(T[0],a,b):
                for J,L in chambers(T[1:],n-a,t-b):
                    yield (H + tuple(e << a for e in J),
                           (P,) + tuple(tuple(z << a for z in ports) for ports in L))


def first(H):
    V = reduce(or_, H)
    # On the joined graph the last bit is w, often the cheapest obstruction.
    last = 1 << (V.bit_length()-1)
    return all(any(active(H,x,y) is not None for y in bits(V^x))
               for x in (last, *bits(V^last)))


@lru_cache(None)
def clean(n,t,low=False):
    d = 3*n-4*t
    if n < 2 or t < 0 or t >= n or d < (6 if low else 5):
        return ()
    if n <= 13:
        return tuple(H for H in roots(n,t) if not terminal(n,H))
    assert d in (5,6)
    seen, out = set(), set()
    for i,j in ((1,0),(1,1),(2,0),(2,1),(2,2)):
        if i+j > t or (d < 6 and j < 2) or (low and j == 2):
            continue
        for G in topologies(i,j):
            for T in formats(G):
                if 6-4*(i+j)+sum(COST[q] for q in T) > d:
                    continue
                for H,ports in chambers(T,n-2,t-i-j):
                    A = [1 if k < i else 2 for k in range(i+j)]
                    for r,p in enumerate(ports):
                        for z,e in zip(p,(k for k,g in enumerate(G) if r in g)):
                            A[e] |= z << 2
                    J = tuple(A) + tuple(z << 2 for z in H)
                    if not allowed(J+(3,)):
                        continue
                    C = canonical(n,J)
                    if C in seen:
                        continue
                    seen.add(C)
                    if first(C+(3,)) and not terminal(n,C):
                        out.add(C)
    return tuple(sorted(out))


def ordered(pool, k, budget, start=0):
    if not k:
        yield ()
        return
    for i in range(start,len(pool)):
        fee,n,H = pool[i]
        if k*fee > budget:
            break
        for tail in ordered(pool,k-1,budget-fee,i):
            yield ((fee,n,H),) + tail


def main():
    if not __debug__:
        raise RuntimeError('Run without -O')
    leaf_games()
    high = [(n,t) for n in range(2,32) for t in range(n)
            if 3*n-4*t >= 5 and 31*n-40*t <= 81 and n*(n-1)//2 >= 1+3*t]
    pool = sorted((31*n-40*t,n,H) for n,t in high for H in clean(n,t))
    counts = [len(clean(n,t)) for n,t in high]
    assert counts == [1,1,2,1,12,13,2,22,7,75,8,28,32,112]
    print('Templates:', [(n,t,len(clean(n,t))) for n,t in high])
    for k,limit in enumerate((58,138,178),1):
        count = raw = checked = 0
        for R in ordered(pool,k,limit):
            count += 1
            for H in glue(R):
                raw += 1
                if not allowed(H):
                    continue
                assert not first(H)
                checked += 1
        assert (count,raw,checked) == ((1,0,0),(1095,11941,11921),(4,810,810))[k-1]
        print('Chambers',k, 'products',count,'glued',raw,'no collision',checked)
    print('PASS: no pure component reaches 31/8 under the stated assumptions')


if __name__ == '__main__':
    main()
