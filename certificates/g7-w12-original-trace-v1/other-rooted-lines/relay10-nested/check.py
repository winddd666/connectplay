"""Check a staggered straight grid. No external files except those in this folder."""
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json, subprocess, tempfile

HERE = Path(__file__).resolve().parent
DIRS = [(1, 0), (0, 1), (1, 1), (1, -1)]
DIG = "0123456789abcdefghijklmno"
H20 = "26a abc 28e 49e hij dhl agm din 0123 1234 6789 37bf 17dj 5bhn 05afk 48cgk 16bgl 27c klmn 06c".split()
E, F, L, V, D = (1,2,1), (1,2,2), (0,2,1), (1,1,1), (3,1,2)
BASIC = set(product(range(4), range(5), range(5)))

def mask(s):
    assert len(set(s)) == len(s)
    return sum(1 << DIG.index(c) for c in s)

def text(s):
    return ''.join(c for i, c in enumerate(DIG) if 1 << i & s)

def trim(goals):
    return sorted({e for e in goals if not any(f != e and f & e == f for f in goals)},
                  key=lambda e: (e.bit_count(), e))

def local(*more):
    return trim([mask(s) for s in H20 + list(more)])

G0 = local()
G = local("klm", "05af", "9dh")
TRADE = local("klm", "05af", "9dh", "789", "6bgl", "37b")
# Low virtual vertices u,a,c,d = 25..28, high v,b = 29,30.
u, a, c, d, v, b, p, q = [1 << i for i in range(25, 33)]
LOW = [mask("16bg") | u, mask("16b") | u | a, a | c, u | c | d]
HIGH = [mask("7chm") | v, mask("chm") | v | b]

def split(t):
    i, x, y = t
    dx, dy = DIRS[i]
    z = defaultdict(int)
    for k in range(7):
        j, r = divmod(y+k*dy, 5)
        h, t0 = divmod(x+k*dx-j, 5)
        z[h, j] |= 1 << (t0 + 5*r)
    assert sum(s.bit_count() for s in z.values()) == 7
    return dict(z)

def start(t):
    i, x, y = t
    j, r = divmod(y, 5)
    return i, (x-j)%5, r

def ledger():
    assert list(map(len, (G0, G, TRADE))) == [20, 21, 21]
    assert split(E) == {(0,0): mask("7chm"), (0,1): mask("16b")}
    assert split(F) == {(0,0): mask("chm"), (0,1): mask("16bg")}
    assert split(L) == {(0,0): mask("789"), (1,0): mask("5678")}
    assert split(V) == {(0,0): mask("6bgl"), (0,1): mask("05a")}
    assert split(D) == {(0,0): mask("37b"), (1,-1): mask("8cgk")}
    def paid(t, goals):
        return any(part & g == g for part in split(t).values() for g in goals)
    def ph(goals):
        return {t for t in BASIC if paid(t, goals)}
    base, plain, alt = map(ph, (G0, G, TRADE))
    nested = plain | {E, F}
    assert plain == base | {(0,1,4), (1,1,2), (3,2,3)}
    assert alt == plain | {L, V, D}
    assert nested-alt == {E, F} and alt-nested == {L, V, D}
    box = set(product(range(4), range(10), range(25)))
    inner = {t for t in box if t[1]+6*DIRS[t[0]][0] < 10}
    assert len(inner) == 550
    multiplicity = Counter(map(start, inner))
    assert all(multiplicity[t] == (10 if t[0] == 1 else 4) for t in BASIC)
    info = {}
    for name, goals, keep, counts, n in [
            ("base", G0, base, [23,19,21,17], 434),
            ("plain", G, plain, [24,20,21,18], 452),
            ("nested", G, nested, [24,22,21,18], 472),
            ("trade", TRADE, alt, [25,21,21,19], 470)]:
        actual = {t for t in box if paid(t, goals) or
                  (name == "nested" and start(t) in {E,F})}
        assert actual == {t for t in box if start(t) in keep}
        assert [sum(t[0] == i for t in keep) for i in range(4)] == counts
        assert len(actual) == 10*len(keep) and len(actual & inner) == n
        print(name, counts, "%d/100, %d/550 inside" % (len(keep), n), flush=True)
        if name in ("nested", "trade"):
            info[name] = {"missing_orbits":sorted(BASIC-keep),
                          "missing_inside_10x25": sorted(inner-actual)}
    return BASIC-plain-{E,F,L,V,D}, info

def check_specs(other):
    # Each key determines the goals from geometry, not from the attack data.
    cases = {}
    def add(key, goals):
        goals = trim(goals)
        assert key not in cases or goals == cases[key]
        cases[key] = goals
    add("no_hard_long", G0 + [mask("7chm")])
    add("no_soft_short", G0 + [mask("chm") | p])
    add("no_simultaneous", G0 + [mask("16bg"), mask("16b") | p])
    # Omitted orbits outside E,F,L,V,D. A single fragment may only fail H;
    # all remaining fragments must fail S. Cabinet key = direction,x,y.
    last = {(1,4,1):"9ejo", (1,4,2):"ejo",
            (2,1,1):"6cio", (2,2,2):"cio", (2,3,1):"8e", (3,4,2):"6a"}
    assert set(last) <= other and len(other)==12
    for t in sorted(other):
        parts = list(split(t).values())
        if t in last:
            piece = mask(last[t])
            add("hard_"+last[t], G + [piece])
            parts.remove(piece)
        for part in parts:
            add("soft_"+text(part), G + [part | p])
    # Lift an isolated single seam using its far end's exact one-contact state.
    add("soft_05a", G + [mask("05a") | p])
    add("soft_8cgk", G + [mask("8cgk") | p])
    add("V_below_F", G + [mask("6bgl"), mask("16bg")])
    add("D_below_E", G + [mask("37b"), mask("16b") | p])
    add("D_below_F", G + [mask("37b"), mask("16bg")])
    add("D_here_E", G + [mask("37b"), mask("7chm") | p])
    # L with both E,F here and E plus (E or F) below in the eastern column.
    add("L_left", G + HIGH + [mask("789")])
    add("L_right_E", G + [mask("5678") | q, mask("7chm") | v, mask("16b") | p])
    add("L_right_F", G + [mask("5678") | q, mask("7chm") | v, mask("16bg")])
    return cases

def replay(goals, rows):
    # At a fork, for every possible White move some child avoids it for good.
    # Propagate common Black ancestors backwards along *all* incoming paths.
    assert rows
    support = []
    for i, (x, tag, *kids) in enumerate(rows):
        assert 0 <= x < 33 and any(g >> x & 1 for g in goals)
        future = 0
        if kids:
            assert tag == -1 and len(set(kids)) == len(kids)
            overlap = -1
            for j in kids:
                assert 0 <= j < i
                future |= support[j]
                overlap &= support[j]
            assert overlap == 0 and not (future >> x & 1)
        else:
            assert 0 <= tag < len(goals) and goals[tag] >> x & 1
        support.append(future | 1 << x)
    past = [None] * len(rows)
    past[-1] = 0
    for i in reversed(range(len(rows))):
        assert past[i] is not None
        x, tag, *kids = rows[i]
        now = past[i] | 1 << x
        if not kids:
            assert now & goals[tag] == goals[tag]
        for j in kids:
            past[j] = now if past[j] is None else past[j] & now

def check_positive():
    with tempfile.TemporaryDirectory() as td:
        exe = Path(td)/"solve"
        subprocess.run(["c++","-O3","-std=c++17",str(HERE/"verify.cpp"),"-o",str(exe)],check=True)
        for name, goals in [("nested", trim(G+LOW+HIGH)), ("trade", TRADE)]:
            print(name, len(goals), "goals", flush=True)
            subprocess.run([str(exe)], text=True, input=" ".join(map(str,goals))+"\n", check=True)

if __name__ == "__main__":
    assert __debug__
    rest, info = ledger()
    assert json.loads((HERE/"windows.json").read_text()) == json.loads(json.dumps(info))
    cases = check_specs(rest)
    attacks = json.loads((HERE/"attacks.json").read_text())
    assert cases.keys() == attacks.keys()
    for key, goals in cases.items():
        replay(goals, attacks[key])
    print(len(cases), "negative games;", sum(map(len, attacks.values())), "attack nodes", flush=True)
    check_positive()
