"""W12_TRUE eight-pivot enlargement. Python 3.10+, no external package.
Keep verify_live_relay.py beside this file. Its 23-goal proof also runs.
"""
if not __debug__:
    raise SystemExit("run without -O")
from itertools import combinations
from collections import Counter
from verify_live_relay import physical, templates, start_black, white, goals

# Any goal touching block 3 lies in it or crosses seam 2 or seam 3.
pivots = {(3,i) for i in (4,5,6,14,22,23,32,33)}
neighborhood = {e for k,c in ((3,"I"),(2,"C"),(3,"C"))
                for i in range(len(templates[c]))
                if (e := physical(k,c,i)) & pivots}
unhit = {e for e in neighborhood if not e & white}
full = goals | unhit
assert (len(neighborhood), len(unhit), len(unhit & goals)) == (45,33,6)
assert Counter(map(len,full)) == {4:34, 7:16}
assert all(not e & white and not e <= start_black for e in full)
residual = {e-start_black for e in full}
holes = set().union(*residual)
assert len(residual) == len(full) == 50 and len(holes) == 84

# 14-on-27 certificate, allowing arbitrary global static pairs and reuse.
# From any solution choose one witnessing pair per edge, then discard every
# unchosen pair. A chosen pair used twice saves two endpoints but strands
# two private holes in its two targets. No chosen pair can serve three.
witness = {physical(k,c,i) for k,c,ids in (
    (2,"C",(5,10,21,26,27,31)), (2,"I",(1,5,8,10,22)), (3,"I",(13,14,16))
) for i in ids}
assert witness <= full
w = {e-start_black for e in witness}
incidence = Counter(x for e in w for x in e)
assert len(w) == 14 and len(incidence) == 27
shared = [(e,f) for e,f in combinations(w,2) if len(e&f) >= 2]
assert len(shared) == 2 and len({e for pair in shared for e in pair}) == 4
for e,f in shared:
    assert sum(incidence[x] == 1 for x in e|f) >= 2
for k in range(len(shared)+1):
    assert 2*(len(w)-k) > len(incidence)-2*k
print("Enlargement: 50 active targets, 84 holes. Static impossibility: 14 on 27.")

# Numeric code 36*k+v for a physical cell (block k, local label v).
# For each Black opening, replace all touched seed pairs simultaneously
# with the patch listed below. Missing keys use the seed unchanged.
seed = [(37,48),(41,50),(43,63),(44,71),(46,57),(47,67),(51,61),(62,64),(73,84),(74,92),(77,93),(80,107),(81,106),(82,83),(85,86),(87,96),(94,95),(98,99),(108,124),(109,110),(111,133),(112,121),(113,139),(114,136),(115,125),(116,141),(117,142),(118,128),(120,123),(122,167),(130,131),(132,138),(145,170),(151,152)]
patch = {
    37: [(15,48)],
    41: [(50,95),(56,94)],
    43: [(15,48),(37,63)],
    44: [(15,48),(37,43),(62,71),(63,64)],
    46: [(15,48),(37,43),(44,62),(57,71),(63,64)],
    47: [(15,48),(37,43),(44,62),(46,71),(57,67),(63,64)],
    48: [(15,37)],
    50: [(41,95),(56,94)],
    51: [(15,48),(37,43),(44,62),(46,71),(47,57),(61,67),(63,64)],
    57: [(15,48),(37,43),(44,62),(46,71),(63,64)],
    61: [(15,48),(37,43),(44,62),(46,71),(47,57),(51,67),(63,64)],
    62: [(15,48),(37,43),(63,64)],
    63: [(15,48),(37,43)],
    64: [(15,48),(37,43),(62,63)],
    67: [(15,48),(37,43),(44,62),(46,71),(47,57),(63,64)],
    71: [(15,48),(37,43),(44,62),(63,64)],
    73: [(60,99),(84,98)],
    74: [(56,94),(81,82),(83,92),(95,106)],
    77: [(93,103)],
    80: [(60,99),(98,107)],
    81: [(56,94),(95,106)],
    82: [(56,94),(81,83),(95,106)],
    83: [(56,94),(81,82),(95,106)],
    84: [(60,99),(73,98)],
    85: [(60,99),(73,98),(84,86)],
    86: [(60,99),(73,98),(84,85)],
    87: [(60,99),(74,83),(77,103),(80,82),(92,93),(98,107),(114,141),(115,131),(116,130),(125,136)],
    92: [(56,94),(74,83),(81,82),(95,106)],
    93: [(77,103)],
    94: [(56,95)],
    95: [(56,94)],
    96: [(60,99),(74,83),(77,103),(80,82),(92,93),(98,107),(114,141),(115,131),(116,130),(125,136)],
    98: [(60,99)],
    99: [(60,98)],
    106: [(56,94),(81,95)],
    107: [(60,99),(80,98)],
    108: [(124,134)],
    109: [(110,111),(133,144)],
    110: [(109,111),(133,144)],
    111: [(133,144)],
    112: [(121,166)],
    113: [(111,144),(119,129),(133,139)],
    114: [(103,136)],
    115: [(77,103),(93,130),(125,131)],
    116: [(77,103),(93,131),(130,141)],
    117: [(112,138),(121,166),(128,142)],
    118: [(112,138),(121,166)],
    120: [(112,166),(121,123)],
    121: [(112,166)],
    122: [(111,144),(113,167),(119,129),(133,139)],
    123: [(112,166),(120,121)],
    124: [(108,134)],
    125: [(77,103),(93,130),(115,131)],
    128: [(112,138),(121,166)],
    130: [(77,103),(93,131)],
    131: [(77,103),(93,130)],
    132: [(112,138),(121,166)],
    133: [(111,144)],
    136: [(103,114)],
    138: [(112,132),(121,166)],
    139: [(111,144),(113,133),(119,129)],
    140: [(60,99),(73,98),(77,86),(81,92),(82,93),(84,85),(100,103),(111,122),(113,167),(114,124),(119,129),(126,137),(133,139),(141,143)],
    141: [(77,103),(93,131),(116,130)],
    142: [(112,138),(117,128),(121,166)],
    145: [(126,137)],
    151: [(110,111),(133,144),(152,153)],
    152: [(110,112),(121,166),(151,153)],
    167: [(111,144),(113,122),(119,129),(133,139)],
    170: [(126,137)],
}

def encode(p):
    return p[0]*36+p[1]

def strategy(x):
    """x = physical Black opening (k,v), or None for an irrelevant move."""
    z = encode(x) if x is not None else None
    y = (2,11) if x == (3,32) else (3,32)
    delta = patch.get(z, ())
    touched = {q for p in delta for q in p} | {z, encode(y)}
    pairs = [p for p in seed if not touched.intersection(p)] + list(delta)
    return y, [(divmod(a,36),divmod(b,36)) for a,b in pairs]

assert set(patch) <= {encode(v) for v in holes}
counts = Counter()
for x in [*sorted(holes),None]:
    y, pairs = strategy(x)
    assert y in holes and y != x
    used = set()
    for a,b in pairs:
        assert a != b and {a,b} <= holes - {x,y} - used
        used.update([a,b])
    assert all(y in e or any({a,b} <= e for a,b in pairs) for e in residual)
    bridges = [(a,b) for a,b in pairs if a[0] != b[0]]
    assert len(bridges) <= 3
    counts[len(bridges)] += 1
    if x in {(3,5),(3,33),(3,32)}:
        print("B",x,"W",y,"bridges",bridges)
assert sum(counts.values()) == 85
print("PASS: all 84 active openings + outside. Retained bridge counts:",dict(sorted(counts.items())))

# Sharp worst-case lower bound for ONE response followed by static pairing.
# Fix B=(1,5). Price 31 of the 50 targets; price some remaining cells.
# Each post-response pair can pay at most the prices of its endpoints
# plus two for crossing a seam. White's initial move gets a bonus of 7.
# Sum over all chosen pairs and the one White placement, allowing duplicate
# hits and charging each cell at most once. 71 <= 59+7+2*c forces c >= 3.
edge_prices = {
    (0,"C"): {15:2},
    (1,"C"): {10:2,15:2,21:4,22:2,24:2,27:2},
    (1,"I"): {3:2,5:2,19:2,22:2},
    (2,"C"): {5:1,8:1,10:3,21:3,26:1,27:3,32:2},
    (2,"I"): {1:4,5:2,8:2,9:2,10:2,22:4},
    (3,"C"): {4:3,20:2,21:4},
    (3,"I"): {9:2,13:1,14:1,19:4},
}
cell_prices = {
    (1,2): (1,21,25,26,27,31,35),
    (2,1): (5,21,31),
    (2,2): (8,9,10,11,12,14,15,20,23,26,35),
    (3,1): (3,6,17,22,32,33),
    (3,2): (5,13,14,15,23,25,31),
}
price = Counter({(k,v):p for (k,p), labels in cell_prices.items() for v in labels})
mass = {physical(k,c,i):q for (k,c), items in edge_prices.items() for i,q in items.items()}
opening = (1,5)
vacant = holes - {opening}
assert set(mass) <= full and len(mass) == 31 and set(price) <= vacant
assert sum(mass.values()) == 71 and sum(price.values()) == 59
assert min(mass.values()) > 0 and min(price.values()) > 0
for a in vacant:
    assert sum(q for e,q in mass.items() if a in e) <= price[a]+7
for a,b in combinations(vacant,2):
    gain = sum(q for e,q in mass.items() if a in e and b in e)
    assert gain <= price[a]+price[b]+2*(a[0] != b[0])
assert sum(mass.values()) > sum(price.values()) + 7 + 2*2
print("Lower bound: B(1,5) forces >=3 retained bridges for every first White reply.")
print("Sharp worst case on 50 targets: 3 bridges after one White response.")

