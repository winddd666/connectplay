"""Empty integer plane, radius one: rule out every critical opening by move 10."""
from collections import defaultdict, Counter
from itertools import combinations, product

if not __debug__:
    raise SystemExit("Enable assertions")

# Encode integer (x,y) by x+128y. There is no modular geometry. The first
# two points are at most 16 apart; all arms are within 6 of their center,
# and the only generated off-template choices are at distance <=4 from
# a support. Even including the immediate-line test, |x|,|y| < 64.
D = (1, 128, 129, 127)
ADJ = D + tuple(-d for d in D)
TRIPLES = ((-4,-2), (-2,2), (2,4))
steps, retry = Counter(), Counter()


def arms(d):
    """All acute windows through the future pivot 0; remove it from the support."""
    for k in range(7):
        line = frozenset((j-k)*d for j in range(7))
        for n in (3,4):
            for points in combinations(line-{0}, n-1):
                gaps = line - set(points) - {0}
                if not any(x+d in gaps for x in gaps):
                    yield frozenset(points), line


def setup():
    # Normalize one support point to the Black opening 0; White replies east.
    # A record is (required remaining Black points, union of two windows,
    # spectator still possible). 'small' stores the 3+3 type for either
    # of the opening points to be the spectator.
    direct, small = defaultdict(list), []
    for d, e in combinations(D, 2):
        for (L, H), (M, K) in product(arms(d), arms(e)):
            for x in L | M:
                todo = frozenset(y-x for y in L | M if y != x)
                windows = frozenset(z-x for z in H | K)
                if len(todo) == 3:
                    small.append((todo, windows))
                if 1 in windows:
                    continue
                for q in todo:
                    direct[q].append((todo-{q}, windows, len(todo) == 3))
    return direct, small


def choices(black, white, q):
    # Along every still relevant prefix, there are at most three Black
    # stones on any line. If one just made .B.B.B., resolve it.
    for d in D:
        for a, b in TRIPLES:
            if (q+a*d in black and q+b*d in black and
                all(q+j*d not in white for j in range(min(a,0)-1, max(b,0)+2))):
                return d, -d
    return ADJ


def reply(black, white, q, records):
    """Existential White choice, with an ordering heuristic only."""
    assert q not in black | white
    steps[len(black)+1] += 1
    options = [q+d for d in choices(black,white,q) if q+d not in black and q+d not in white]
    # There are <=6 Black moves here; if no neighbor is free allow a pass.
    if not options:
        options = [None]
    options.sort(key=lambda p: sum(p in K for _, K, _ in records), reverse=True)
    for i, p in enumerate(options):
        keep = [r for r in records if p not in r[1]]
        if not keep or against_all(black | {q}, white | {p}, keep):
            if i:
                retry[len(black)+1] += 1
            return True
    return False


def against_all(black, white, records):
    """Reject a completed live fork. Otherwise check every relevant Black continuation."""
    branches, spare = defaultdict(list), []
    for need, windows, unused in records:
        if not need:
            return False
        for q in need:
            branches[q].append((need-{q}, windows, unused))
        if unused:
            spare.append((need, windows, False))
    # A spectator outside these choices can be erased as proved in the text.
    for need, windows, _ in spare:
        for x in black | need:
            for d in ADJ:
                for k in (1,2,4):
                    branches[x+k*d]
    for q, follow in sorted(branches.items(), key=lambda kv: -len(kv[1])):
        if q in black or q in white:
            continue
        follow.extend(r for r in spare if q not in r[1])
        if follow and not reply(black, white, q, follow):
            return False
    return True


def main():
    assert Counter(len(a) for a, _ in arms(1)) == {2:3, 3:40}
    direct, small = setup()
    assert len(small) == 216
    for i, j in product(range(-16,17), repeat=2):
        q = i+128*j
        if q in (0,1):
            continue
        records = direct[q].copy()
        for need, windows in small:
            # Second Black is the spectator.
            if 1 not in windows and q not in windows:
                records.append((need, windows, False))
            # First Black is the spectator. Translate the core by q.
            if -q not in windows and 1-q not in windows:
                records.append((frozenset(z+q for z in need),
                                frozenset(z+q for z in windows), False))
        assert reply(frozenset({0}), frozenset({1}), q, records), (i,j)
    assert steps[2] == 1087
    print("all 1,087 second placements; White nodes by move", dict(sorted(steps.items())))
    print("non-first winning choices", dict(sorted(retry.items())))
    print("no surviving dangerous opening")


if __name__ == '__main__':
    main()
