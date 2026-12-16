"""Replay a Black strategy under radius-one White replies; allow passes."""
from pathlib import Path
from functools import lru_cache
from collections import Counter

if not __debug__:
    raise SystemExit("Enable assertions")
AXES = (1, 1j, 1+1j, 1-1j)
WHITE = (0, 1, 1j, 1+1j, -1+1j, -1, -1j, -1-1j, 1-1j)
RECIPES = [None]
for line in Path(__file__).with_name("moves.txt").read_text().splitlines():
    x, y, *branches = map(int, line.split())
    assert x % 2 == y % 2 == 0 and max(abs(x), abs(y)) <= 7
    assert len(branches) == len(WHITE) and all(0 <= b < len(RECIPES) for b in branches)
    RECIPES.append((complex(x, y), branches))
seen, points = set(), set()
visits, costs = Counter(), Counter()


def inside(p):
    return max(abs(p.real), abs(p.imag)) <= 7


@lru_cache(None)
def lines(p, d):
    return tuple(frozenset(p+(k-j)*d for k in range(7)) for j in range(7))


def hazards(white):
    """Every possible White winning window within at most three more moves."""
    for d in AXES:
        groups = Counter((p/d).imag for p in white)
        for p in white:
            if groups[(p/d).imag] >= 4:
                for line in lines(p, d):
                    if len(line & white) >= 4:
                        yield line


def race(gaps, needs):
    """Each member of needs is the missing set of a possible White seven."""
    if any(not s for s in needs):
        return False
    if not needs or len(gaps) == 1:
        return True
    for p in gaps:
        near = {p+d for d in WHITE[1:]}
        relevant = {q for s in needs for q in s if q in near}
        # White passes or claims one relevant point. Others cannot affect a live line.
        if all(race(gaps-{p}, {s-{q} for s in needs if len(s-{q}) < len(gaps)-1})
               for q in [None, *relevant]):
            return True
    return False


def finish(p, black, white):
    danger = None
    for d in AXES:
        for window in lines(p, d):
            if window & white:
                continue
            gaps = window-black
            if not 1 <= len(gaps) <= 4 or any(z+d in gaps for z in gaps):
                continue
            if not all(map(inside, gaps)):
                continue
            if danger is None:
                danger = {s for s in hazards(white) if not s & black}
            needs = {s-white for s in danger if not s & gaps and len(s-white) < len(gaps)}
            if race(gaps, needs):
                points.update(gaps)
                costs[len(black)+len(gaps)] += 1
                return
    raise AssertionError((p, black, white))


def replay(r, black, white):
    p, successors = RECIPES[r]
    assert p not in black | white and len(black) < 7
    seen.add(r)
    points.add(p)
    # Thus before this move White has made at most six moves.
    if not black:
        assert p == 0 and not any(successors[i] for i in [2, 4, 5, 6, 7, 8])
        assert {z*1j**k for z in (0, 1, 1+1j) for k in range(4)} == set(WHITE)
        choices = (0, 1, 3)
    else:
        choices = range(len(WHITE))
    if len(black) == 1:
        assert p == -2+2j
    black = black | {p}
    visits[len(black)] += 1
    for i in choices:
        v = WHITE[i]
        t = successors[i]
        if v and p+v in (black | white):
            assert not t
            continue
        w = white | {p+v} if v else white
        if t:
            replay(t, black, w)
        else:
            finish(p, black, w)


replay(len(RECIPES)-1, frozenset(), frozenset())
assert len(seen) == len(RECIPES)-1 and max(costs) == 11
assert sum(visits.values()) == 14910 and sum(costs.values()) == 113338
print("recipes", len(seen), "decision histories", sum(visits.values()))
print("normal-form finishes by Black horizon", dict(sorted(costs.items())))
print("all Black points in [-7,7]^2; time", "1/10", "or R2,R3", "1/9",
      "spatial", "1/256")
