"""One W12_TRUE seam, all empty. Run with Python 3.10+, without -O."""
import gzip
import json
from collections import Counter, defaultdict
from functools import cache
from itertools import combinations
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without -O; assertions are part of the proof.")

HERE = Path(__file__).resolve().parent
REAL = (1 << 24) - 1

def bits(x):
    while x:
        q = x & -x
        yield q
        x ^= q

def encode(points):
    points = tuple(points)
    assert len(set(points)) == len(points) and all(0 <= p < 26 for p in points)
    return sum(1 << p for p in points)

def geometry():
    """Genuine translated targets, not cyclic aliases. Local index 12t + r."""
    goals = set()
    for dx, dy, starts in (
        (1, 0, (0, 1, 2, 3, 4, 8)),
        (-1, -1, (0, 1, 2, 3, 4, 8)),
        (0, -1, (0, 1, 4, 5)),
        (1, -1, (0, 1, 2)),
    ):
        for r0 in starts:
            n = 7 if dx - 2*dy == 1 and 1 <= r0 <= 4 else 4
            for y0 in range(-5, 4):  # y0=t0-floor(r0/2), 0<=t0<=3
                x0 = r0 + 2*y0
                p = set()
                for j in range(n):
                    x, y = x0 + dx*j, y0 + dy*j
                    r = x - 2*y
                    t = y + r//2
                    assert 0 <= r < 12
                    if 0 <= t < 4:
                        p.add(12*t + r)
                if len(p) == n:
                    goals.add(frozenset(p))
    assert Counter(map(len, goals)) == {4: 34, 7: 8}
    internal = [set(), set()]
    cross = []
    for e in sorted(goals, key=lambda p: tuple(sorted(p))):
        left = encode(i for i in e if i < 24)
        right = encode(47-i for i in e if i >= 24)
        if left and right:
            cross.append((left, right))
        elif left:
            internal[0].add(left)
        else:
            internal[1].add(right)
    assert internal[0] == internal[1] and len(internal[0]) == 12
    assert len(cross) == 18
    assert len({p for p, q in cross}) == len({q for p, q in cross}) == 18
    assert {p for p, q in cross} == {q for p, q in cross}
    assert sum(min(p.bit_count(), q.bit_count()) == 1 for p, q in cross) == 6
    return internal[0], cross

def reduce_family(f, reserved=None):
    """Only sufficient White reductions. No search or fallback winner."""
    while True:
        live = []
        active = shared = 0
        for e in sorted(set(f), key=lambda q: (q.bit_count(), q)):
            assert e.bit_count() >= 2
            if any(g & e == g for g in live):
                continue
            shared |= active & e
            active |= e
            live.append(e)
        gone = set()
        used = 0
        for e in live:
            private = e & ~shared
            if private.bit_count() >= 2:
                gone.add(e)
                if reserved is not None:
                    pair = list(bits(private))[:2]
                    reserved.add(pair[0] | pair[1])
            elif e.bit_count() == 2 and private and not used & e:
                gone.add(e)
                used |= e
                if reserved is not None:
                    reserved.add(e)
        if not gone:
            return tuple(live)
        f = [e & ~used for e in live if e not in gone]

def white():
    header, actions = gzip.decompress((HERE/'white.bin.gz').read_bytes()).split(b'\n', 1)
    goals = tuple(map(encode, json.loads(header)))
    assert len(set(goals)) == len(goals) == 22
    dummies = {encode((12, 13, 24)), encode((20, 21, 25))}
    assert {e for e in goals if e & ~REAL} == dummies
    seen = {}
    cursor = 0
    def replay(h):
        nonlocal cursor
        if not h or h in seen:
            return
        active = 0
        for e in h:
            active |= e
        moves = tuple(bits(active))
        replies = actions[cursor:cursor+len(moves)]
        assert len(replies) == len(moves)
        cursor += len(moves)
        seen[h] = dict(zip(moves, replies))
        for x, index in zip(moves, replies, strict=True):
            y = 1 << index
            assert x != y and y & active
            # Every target before Black has >=2 vacancies. The next check
            # enforces this again after exactly one ordinary White response.
            replay(reduce_family(e & ~x for e in h if not e & y))
    root = reduce_family(goals)
    replay(root)
    assert cursor == len(actions)
    assert (len(seen), cursor) == (19671, 245274)
    # A real execution, using both transfers on different turns. The first
    # two local choices reserve the two pairs of a real cell and a dummy.
    h = root
    pending = set()
    for b, w, target in ((12, 14, (13, 24)), (20, 19, (21, 25))):
        assert seen[h][1 << b] == w
        h = reduce_family((e & ~(1 << b) for e in h if not e & (1 << w)), pending)
        assert encode(target) in pending
    assert all(not e & encode((13,21)) for e in h)
    print('White local proof: 19,671 states; 245,274 Black choices.')
    return set(goals) - dummies, {q & REAL for q in dummies}

def check_attack(goals, dag):
    """Proof node needs a Black set and a vacant set; all White replies covered."""
    plans = []
    for i, (v, *kids) in enumerate(dag):
        assert 0 <= v < 26 and kids
        x = 1 << v
        if v >= 24:
            # A dummy is never a Black move on the physical board. It can
            # only witness a soft segment left full after White had replied.
            assert kids[0] < 0
        if kids[0] < 0:
            idx = ~kids[0]
            assert len(kids) == 1 and 0 <= idx < len(goals) and goals[idx] & x
            plans.append((goals[idx] ^ x, x))
            continue
        req, vacant, common = 0, x, -1
        for j in kids:
            assert 0 <= j < i
            b, f = plans[j]
            assert not x & f
            req |= b
            vacant |= f
            common &= f
        req &= ~x
        assert not common and not req & vacant
        plans.append((req, vacant))
    assert plans and not plans[-1][0]

def classify():
    inside, cross = geometry()
    hard, soft = white()
    assert inside <= hard
    # One bit per possible local projection, not per whole global line.
    index = {p: 1 << j for j, (p, q) in enumerate(cross)}
    def family(h):
        return sum(index[p] for p in set(h))
    expected = family(hard - inside), family(soft)
    assert expected[0].bit_count() == 8 and expected[1].bit_count() == 2
    relay = {frozenset(i for i in range(48)
                      if (i < 24 and p >> i & 1) or (i >= 24 and q >> (47-i) & 1))
             for p, q in cross if p in soft and q in soft}
    assert relay == {frozenset((12,13,26,27)), frozenset((20,21,34,35))}
    assert all((p in hard) + (q in hard) + (p in soft and q in soft) == 1
               for p,q in cross)
    data = json.loads(gzip.decompress((HERE/'black.json.gz').read_bytes()))
    bad = defaultdict(list)
    nodes = 0
    for goals, proof in data:
        assert all(type(p) is int and 0 < p < (1 << 26) for p in goals)
        private = [p & ~REAL for p in goals if p & ~REAL]
        assert len(private) == len(set(private)) and all(d.bit_count()==1 for d in private)
        check_attack(goals, proof)
        nodes += len(proof)
        h = family(p for p in goals if not p & ~REAL and p not in inside)
        s = family(p & REAL for p in goals if p & ~REAL)
        assert s.bit_count() == len(private)
        bad[s].append(h)
    print(f'Black certificates: {len(data):,} roots, {nodes:,} nodes.')
    @cache
    def reject(h,s):
        return any(k & h == k for f in (0, *bits(s), s) for k in bad.get(f, ()))
    counts = [0,0,0]
    survivors = [0,0,0]
    for k in range(3):
        for subset in combinations(cross,k):
            ls = rs = lh = rh = 0
            choices = []
            for p, q in cross:
                if (p, q) in subset:
                    ls |= index[p]
                    rs |= index[q]
                elif p.bit_count() == 1:
                    rh |= index[q]  # singletons cannot be hard on empty cells
                elif q.bit_count() == 1:
                    lh |= index[p]
                else:
                    choices.append((index[p], index[q]))
            modes = [(lh,rh)]
            for u,v in choices:
                modes = [(a|u,b) for a,b in modes] + [(a,b|v) for a,b in modes]
            counts[k] += len(modes)
            for a,b in modes:
                if reject(a,ls) or reject(b,rs):
                    continue
                assert (a,ls) == (b,rs) == expected
                survivors[k] += 1
    assert counts == [4096,49152,276480] and survivors == [0,0,1]
    print('Assignments for 0/1/2 soft duties:', counts, 'feasible:', survivors)
    print('Only relay targets: {12,13,26,27} and {20,21,34,35}.')
    print('One legal execution (B,W): (12,14), (20,19), (13,26), (21,34).')

if __name__ == '__main__':
    classify()
