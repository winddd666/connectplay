"""Replay a one-reply, arbitrary seam reassignment obstruction for W12_TRUE.
Standalone Python 3.10+, no search engine, no external files. Run without -O.
The excluded restart must assign each undischarged physical goal to one of
its blocks, thereafter using independent Black-first local guards there.
This is NOT a Black strategy against a live, coupled global defense.
"""
if not __debug__:
    raise SystemExit("run without -O")
from itertools import product, combinations
from collections import Counter, defaultdict

# Five consecutive blocks t=0..14, r=x-2y, t=y+floor(r/2).
# I[i] is entirely inside a block. C[i] crosses from that block to the next.
# Label v is r+12(y mod 3). The physical point is (block, v), NOT v.
def build():
    inside, crossing = [], []
    for y in range(3):
        for dr, dy, starts in (
            (1, 0, (0, 8, 1, 2, 3, 4)),
            (1, -1, (0, 8, 1, 2, 3, 4)),
            (2, -1, (0, 1, 4, 5)),
            (3, -1, (0, 1, 2)),
        ):
            for r0 in starts:
                n = 7 if dr == 1 and 1 <= r0 <= 4 else 4
                cells = [(r0+i*dr, y+i*dy) for i in range(n)]
                k0 = min((h+r//2)//3 for r, h in cells)
                edge = frozenset(((h+r//2)//3-k0, r+12*(h % 3)) for r, h in cells)
                assert len(edge) == n and all(0 <= v < 36 for k, v in edge)
                kinds = {k for k, _ in edge}
                assert kinds in ({0}, {0, 1})
                (inside if kinds == {0} else crossing).append(edge)
    assert len(set(inside)) == len(inside) == 23
    assert len(set(crossing)) == len(crossing) == 34
    return {"I": inside, "C": crossing}

templates = build()
def physical(k, kind, i):
    return frozenset((k+d, v) for d, v in templates[kind][i])

# Only this subset is needed; there are no frozen outer assignments.
declared = (
    (0, "C", (15,)),
    (1, "I", (3, 5, 19, 22)),
    (1, "C", (10, 15, 21, 22, 24, 27)),
    (2, "I", (1, 5, 8, 9, 10, 22)),
    (2, "C", (10, 21, 25, 27, 32)),
    (3, "C", (21,)),
)
goals = {physical(k, c, i) for k, c, ids in declared for i in ids}
assert len(goals) == 23
warm = (0, 1, 2, 4)
black = {(k, v) for k in warm for v in (6, 17, 29, 30, 32)}
white = {(k, v) for k in warm for v in (3, 4, 16, 19, 33)}
assert len(black) == len(white) == 20 and not black & white
black.add((3, 5))
assert all(not edge & white and not edge <= black for edge in goals)
assert physical(3, "C", 21) - black == {(3, 14), (4, 23)}
assert all(not physical(k, kind, i) <= black
           for kind, edges in templates.items() for i in range(len(edges))
           for k in range(5 if kind == "I" else 4))

# Each local Black attack is against a set of assigned fragments. A leaf
# (move, -1-j) fills the j-th (sorted) fragment. Internal rows give move and
# alternative attack children. Check symbolic preconditions:
# B = cells that must already be Black, F = cells which must still be empty.
# After move x, for any one legal White placement (even a pass), at least
# one child stays valid since the intersection of the children's F is empty.
def attack(local, rows):
    plans = []
    for i, (x, *kids) in enumerate(rows):
        assert kids and 0 <= x < 36
        if kids[0] < 0:
            j = -1 - kids[0]
            assert len(kids) == 1 and 0 <= j < len(local) and x in local[j]
            plans.append((local[j] - {x}, {x}, 1))
        else:
            assert all(0 <= j < i for j in kids)
            sub = [plans[j] for j in kids]
            assert all(x not in f for _, f, _ in sub)
            assert not set.intersection(*(f for _, f, _ in sub))
            b = set.union(set(), *(b for b, _, _ in sub)) - {x}
            f = set.union({x}, *(f for _, f, _ in sub))
            assert not b & f
            plans.append((b, f, 1 + max(d for _, _, d in sub)))
    assert plans and not plans[-1][0]
    return plans[-1][2]

# Tuples: block, internal IDs, incoming C IDs, outgoing C IDs, attack DAG.
# Fragment order for the negative leaf indices: (cardinality, bitmask).
proofs = [
    (1, (3,5,22), (15,), (10,21,24,27),
     [(14,-1),(7,-4),(11,-7),(28,-8),(31,2,3),(27,1,4),(12,-3),
      (1,5,6),(8,-6),(26,7,8),(10,-5),(35,9,10),(20,-2),(21,11,12),(5,0,13)]),
    (1, (3,5,19,22), (15,), (21,22,24,27),
     [(10,-5),(12,-3),(7,-4),(28,-9),(27,2,3),(1,1,4),(8,-6),(26,5,6),
      (35,0,7),(11,-7),(21,8,9),(15,-8),(31,10,11),(24,-2),(25,12,13),
      (14,-1),(5,14,15)]),
    (2, (22,), (22,), (10,27),
     [(27,-2),(8,-4),(10,-3),(35,1,2),(26,0,3),(20,-1),(21,4,5)]),
    (2, (1,5,8,10,22), (10,22), (21,25,27),
     [(10,-8),(35,-7),(8,0,1),(34,-10),(9,2,3),(2,-4),(20,4,5),(27,-3),
      (26,6,7),(8,-8),(35,-6),(10,9,10),(9,11,3),(31,-9),(21,12,13),
      (20,14,5),(28,-5),(26,-3),(27,16,17),(21,-9),(31,18,19),(11,8,15,20),
      (22,-2),(23,21,22),(14,-1),(5,23,24)]),
    (2, (9,), (15,22), (21,32),
     [(1,-4),(13,-5),(12,0,1),(27,-3),(26,2,3),(24,-2),(15,4,5),(5,-1),(14,6,7)]),
]
cores = []
def key(e):
    return len(e), sum(1 << v for v in e)
for k, ins, incoming, outgoing, rows in proofs:
    named = ({physical(k, "I", i) for i in ins} |
             {physical(k-1, "C", i) for i in incoming} |
             {physical(k, "C", i) for i in outgoing})
    assert named <= goals
    local = {frozenset(v for d, v in edge-black if d == k) for edge in named}
    assert len(local) == len(named) and all(len(e) >= 2 for e in local)
    depth = attack(sorted(local, key=key), rows)
    cores.append((k, local, depth))
print("Local Black proofs:", len(cores), "nodes:", sum(len(p[-1]) for p in proofs),
      "depths:", [d for _, _, d in cores])

# An unhit goal can only be assigned to a block with >=2 empty cells in it.
# Two assigned local pairs meeting at one cell lose by a fork. Reject also
# every assignment containing the full target set of any replayed attack.
def options(edge):
    blocks = {d for d, _ in edge}
    for k in blocks:
        f = frozenset(v for d, v in edge-black if d == k)
        if len(f) >= 2:
            yield k, f

def verdict(assignment):
    by_block = defaultdict(set)
    for k, f in assignment:
        by_block[k].add(f)
    for ff in by_block.values():
        if any(a & b for a,b in combinations([p for p in ff if len(p)==2], 2)):
            return "fork"
    for i, (k, fam, _) in enumerate(cores):
        if fam <= by_block[k]:
            return "DAG" + str(i+1)
    raise AssertionError("An assignment escaped the certificate!")

board = set(product(range(5), range(36)))
replies = (board - black - white) | {None}  # None = every placement outside.
assert len(replies) == 140
rejections = Counter()
surviving_replies = set()
for y in replies:
    duties = [list(options(edge)) for edge in goals if y not in edge]
    for assignment in product(*duties):
        surviving_replies.add(y)
        rejections[verdict(assignment)] += 1
assert surviving_replies == {(3, 14), (4, 23)}
assert sum(rejections.values()) == 128 and len(rejections) == 6
print("Physical goals by size:", dict(Counter(map(len, goals))))
print("139 in-board replies + outside/pass; 2 avoid singleton obstructions.")
print("Rejected all 128 remaining allocations:", dict(sorted(rejections.items())))
print("PASS: no independent three-row restart after B5 and one White reply.")

# Sharp separation on the SAME 23 goals: one first-turn switch followed by
# at most one live cross-seam pair, versus two in a fully static solution.
from functools import lru_cache
from collections import deque
start_black = black - {(3, 5)}
live = {edge - start_black for edge in goals}
holes = set().union(*live)
assert len(holes) == 49 and len(live) == 23

# A physically disjoint pair is a guard on every target containing both ends.
# To prove a lower bound, branch over all pairs in one outstanding target;
# discharge all targets hit by that pair, then forbid both endpoints elsewhere.
# This also handles pairs shared by multiple targets. A wasted pair is never
# necessary. No forced reductions, timeouts or claims from a search engine.
@lru_cache(None)
def static_possible(remaining, budget):
    if not remaining:
        return True
    f = min(remaining, key=lambda e: (len(e), sorted(e)))
    for a, b in combinations(sorted(f), 2):
        cost = int(a[0] != b[0])
        if cost <= budget:
            p = {a, b}
            sub = frozenset(e-p for e in remaining if not p <= e)
            if static_possible(sub, budget-cost):
                return True
    return False

def check_pairs(pairs, b, w, cap):
    used = set()
    cross = []
    for a, d in pairs:
        assert a != d and {a,d} <= holes - b - w - used
        used.update([a,d])
        if a[0] != d[0]:
            cross.append((a,d))
    assert len(cross) <= cap
    assert all(e & w or any({a,d} <= e for a,d in pairs) for e in live)
    return cross

# Pairs inside each block, then extra cross pairs.
def packing(rows, bridges=()):
    return [((k,a),(k,d)) for k, pairs in rows.items() for a,d in pairs] + list(bridges)

two_bridges = packing({
    1: [(1,7),(10,35),(8,26),(27,28),(5,14),(11,21),(15,31),(24,25)],
    2: [(2,11),(8,9),(26,35),(1,12),(13,15),(22,23),(20,34),(5,31),(10,21),(27,28)],
    3: [(22,23),(6,33),(5,14)]
}, [((0,15),(1,12)), ((2,14),(3,32))])
check_pairs(two_bridges, set(), set(), 2)
assert not static_possible(frozenset(live), 1)
print("Before seeing Black: minimum static cross pairs = 2.")

# Default W=(3,32). The seed matching has zero cross pairs. A first black
# stone which stole an endpoint is repaired by a single alternating path:
# shift each occupied slot along its own physical edge to the next hole.
# These are changes of PLANS, not extra moves or actual stone relocations.
primary = (3,32)
secondary = (2,23)
exceptions = {(1,5), (1,14), primary}
seed = packing({
    1: [(1,7),(12,26),(8,35),(10,21),(11,31),(27,28),(15,25),(5,14)],
    2: [(2,11),(9,10),(22,23),(20,34),(1,12),(13,14),(26,27),(8,35),(5,21),(15,24)],
    3: [(22,23),(5,14)]
})
check_pairs(seed, set(), {primary}, 0)
arcs = {}
for p in seed:
    e, = [e for e in live if primary not in e and set(p) <= e]
    for a in p:
        arcs[a] = e - set(p)

def repair(x):
    queue = deque([([x],0)])
    seen = set()
    while queue:
        path, toll = queue.popleft()
        v = path[-1]
        if v not in arcs:
            return path
        if (v, toll) in seen:
            continue
        seen.add((v,toll))
        for z in sorted(arcs[v]):
            cost = toll + (v[0] != z[0])
            if cost <= 1 and z not in path:
                queue.append((path+[z],cost))
    return None

# All three exceptions share this exact fallback. It does not touch any
# exceptional square and spends exactly one inter-block pair.
fallback = packing({
    1: [(1,7),(11,21),(10,35),(8,26),(15,31),(27,28),(24,25)],
    2: [(2,20),(1,12),(13,15),(10,21),(5,14),(11,31),(8,9),(26,35),(27,28)],
    3: [(22,23),(6,33),(5,14)]
}, [((0,15),(1,12))])
check_pairs(fallback, exceptions, {secondary}, 1)

def respond(x):
    if x in exceptions:
        return secondary, fallback, None
    path = repair(x)
    assert path is not None
    change = dict(zip(path,path[1:]))
    adjusted = [(change.get(a,a),change.get(d,d)) for a,d in seed]
    return primary, adjusted, path

lengths, bridges = Counter(), Counter()
for x in [*sorted(holes),None]:  # None represents all irrelevant openings
    y, pairs, path = respond(x)
    assert x != y and y in holes
    cross = check_pairs(pairs, {x}, {y}, 1)
    bridges[len(cross)] += 1
    if path is not None:
        lengths[len(path)-1] += 1
    if x == (3,5):
        assert y == (3,32) and len(cross) == 1
        assert set(cross[0]) == {(3,14),(4,23)}
    if x == (3,33):
        assert y == (3,32) and not cross
assert sum(lengths.values()) == 47 and max(lengths) == 5
assert sum(bridges.values()) == 50
print("49 active openings + outside; pair remaps on primary branches:", dict(sorted(lengths.items())))
print("Number of retained cross pairs, by branch:", dict(sorted(bridges.items())))
print("PASS: one real White move, two possible White sites, <=1 retained cross pair.")

