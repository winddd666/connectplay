#!/usr/bin/env python3
"""Zero-dependency certificate verifier.  Run with python3 check.py."""
import hashlib
import json
import lzma
from collections import defaultdict, Counter
from itertools import product
from pathlib import Path

if not __debug__:
    raise SystemExit("Do not use -O")
N = 13
CENTER = N*N//2
DIGEST = "42ef51aeb8181996ec923bf40e57ad461a180f8b4e21bf8748b3f966c311f888"

from collections import defaultdict
def exposures(targets):
    patterns = defaultdict(set)
    for s in range(8):
        def turn(i):
            x,y=divmod(i,N)
            if s&1:x,y=y,x
            if s&2:x=N-1-x
            if s&4:y=N-1-y
            return x,y
        for t in targets:
            z=sorted(turn(i) for i in t)
            (a,b),(u,v)=z[0],z[-1]
            length=max(u-a,abs(v-b))
            dx,dy=(u-a)//length,(v-b)//length
            def p(j):return a+j*dx,b+j*dy
            def add(j,k):
                patterns[dx,dy,k].add(p(j))
            if length==5:
                # The two forced sentinels have relative offsets -1 and +6.
                add(-1,0)
            else:
                assert length==6
                j=next(j for j in (1,5) if p(j) not in z)
                if j==1:
                    # B W BBBBB W, or add a Black at +7 to make W BBBBBB W.
                    add(0,1)
                    add(1,0)
                else:
                    # W BBBBB W B, or add a Black at -1 to make W BBBBBB W.
                    add(-1,5)
                    add(-2,0)
    return patterns



def including_terminal(T, Q, roots, future, old):
    """When the first reply has left the whole 17-square, charge later exits,
    including the last reply. Only candidate terminal blockers matter."""
    from functools import lru_cache
    payments = []
    for t in T:
        line = sorted(t)
        d = min(y-x for x,y in zip(line, line[1:]))
        if line[-1] - line[0] == 5*d:
            # Both neighbors are required. To include the outer row/column
            # without confusing indices we give all points a one-cell halo.
            a,b = divmod(line[0], N)
            x,y = divmod(line[1], N)
            dx,dy = x-a,y-b
            locations = [(a-dx,b-dy),(a+6*dx,b+6*dy)]
        else:
            vacancy, = set(range(line[0], line[-1]+1, d))-t
            locations = [divmod(vacancy,N)]
        payments.append(frozenset(locations))
    later = []
    for x,t,*ch in Q:
        later.append(payments[t] if t>=0 else frozenset().union(*(later[j] for j in ch)))
    @lru_cache(None)
    def budget(i, paid):
        x,t,*ch = Q[i]
        if t>=0:
            return int(payments[t] <= paid)
        cheap = {j:budget(j,paid & later[j]) for j in ch}
        goal = old[i]
        if 1+min(cheap.values())>goal:
            return goal+1
        # A new paid point can cost at most one more: under the identical
        # continuation, only the terminal fee changes. A reply avoiding any
        # child below 'goal' is therefore safe. Check every other reply.
        relevant = set.intersection(*(future[j] for j in ch if cheap[j]<goal))
        for w in relevant:
            p = paid | {divmod(w,N)}
            if not any(w not in future[j] and budget(j,p & later[j])<=goal for j in ch):
                return goal+1
        return goal
    assert all(budget(j,frozenset())<=5 for u,v,j in roots)
    print("Fee after W1 outside, through terminal response: at most 5")


def check(path):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == DIGEST
    targets, rows, roots = json.loads(lzma.decompress(raw))

    assert (len(targets),len(rows),len(roots)) == (431,8997,27)
    # Only real length-seven windows inside this square. No projections or wrap.
    completions = defaultdict(list)
    for x, y, (a,b) in product(range(N), range(N), [(1,0),(0,1),(1,1),(1,-1)]):
        if 0 <= x+6*a < N and 0 <= y+6*b < N:
            line = tuple(N*(x+a*j)+y+b*j for j in range(7))
            for k in range(7):
                completions[frozenset(line)-{line[k]}].append((max(k,6-k),line,k))
    T = list(map(frozenset, targets))
    assert len(set(T)) == len(T)
    assert all(len(t) == len(a) == 6 and t in completions for t,a in zip(T,targets))
    run = [max(c[0] for c in completions[t]) for t in T]
    assert min(run) >= 5
    # A node describes a Black move. It must succeed after *all* parent histories.
    # need: common black stones required before entry. future: all stones that
    # this subtree could still play. A White reply must avoid at least one child.
    need, future, depth, runs, cost = [], [], [], [], []
    used = set()
    for i,row in enumerate(rows):
        assert all(type(k) is int for k in row)
        x, g, *kids = row
        assert 0 <= x < N*N
        if g >= 0:
            assert g < len(T) and not kids and x in T[g]
            req, support = T[g]-{x}, {x}
            d, s, c = 1, run[g], 0
            used.add(g)
        else:
            assert g == -1 and len(set(kids)) == len(kids) >= 2
            assert all(0 <= j < i for j in kids)
            req = set().union(*(need[j] for j in kids)) - {x}
            support = set().union(*(future[j] for j in kids))
            assert x not in support
            d, s = 1+max(depth[j] for j in kids), min(runs[j] for j in kids)
            # Charge one for a White reply outside this square. Inside, any
            # reply (even one not in the support) can be avoided for free.
            c = 1+min(cost[j] for j in kids)
            for w in support:
                options = [cost[j] for j in kids if w not in future[j]]
                assert options
                c = max(c,min(options))
            support.add(x)
        assert not (req & support)
        need.append(req); future.append(support)
        depth.append(d); runs.append(s); cost.append(c)
    assert used == set(range(len(T)))
    # Check all possible local W1 after symmetry normalization.  A W1 outside
    # the square need not be used; in that case any of the strongest roots works.
    orbits = Counter(tuple(sorted((abs(x),abs(y)),reverse=True))
                     for x,y in product(range(-(N//2),N//2+1),repeat=2) if x or y)
    assert sum(orbits.values()) == N*N-1
    assert Counter((a,b) for a,b,_ in roots) == Counter(set(orbits))
    prior = [None]*len(rows)
    reports = defaultdict(list)
    for u,v,i in roots:
        assert 0 <= i < len(rows) and need[i] <= {CENTER}
        assert not ({CENTER,CENTER+u*N+v} & future[i])
        assert cost[i] <= 5
        prior[i] = {CENTER}
        reports[u,v].append((depth[i]+1,runs[i]))
        print((u,v),"B2",rows[i][0],"n",depth[i]+1,"run",runs[i],"fee",cost[i])
    for (u,v),values in reports.items():
        assert any(n <= 12 and s >= 5 for n,s in values)
        if u == 2 and v:
            assert any(n <= 11 and s >= 5 for n,s in values)
        if u >= 3:
            assert any(n <= 10 and s >= 5 for n,s in values)
    # Independent forward intersection on all reachable parent paths.
    for i in reversed(range(len(rows))):
        x,g,*kids = rows[i]
        assert prior[i] is not None and need[i] <= prior[i]
        assert x not in prior[i]
        h = prior[i] | {x}
        if g >= 0:
            assert T[g] <= h
        for j in kids:
            prior[j] = h if prior[j] is None else prior[j] & h
    assert Counter(run) == {5:245,6:186}
    including_terminal(T,rows,roots,future,cost)
    P = exposures(T)
    for a,b in [(1,0),(0,1),(1,1),(1,-1)]:
        starts = set.union(*(P[a,b,j] for j in [0,1,5]))
        assert len(starts) == (70 if not a*b else 54)
        for x,y in starts:
            assert all(-2 <= t <= 14 for t in (x,y,x+7*a,y+7*b))
        print("8-window starts", (a,b), len(starts))
    print("OK:",len(rows),"nodes,",len(T),"six-sets,",len(roots),"roots,",len(orbits),"W1 orbits")
    print("Black run lengths by terminal label:",dict(sorted(Counter(run).items())))

if __name__ == '__main__':
    check(Path(__file__).with_name("attacks.xz"))

