"""A geometry-only checker for the sharp one-decoy example."""
# Cell number = (x+10) + 20*(y+9). Each relay gives a trigger,
# forced mate and the two endpoints of the corresponding real seven.
RELAYS = (
    (193, 231, 231, 117),
    (194, 234, 154, 274),
    (195, 215, 155, 275),
    (250, 334, 250, 376),
    (270, 272, 269, 275),
    (290, 252, 347, 233),
    (172, 173, 172, 178),
    (134, 71, 50, 176),
    (115, 112, 112, 118),
    (247, 142, 121, 247),
    (266, 267, 261, 267),
    (285, 327, 243, 369),
    (127, 222, 241, 127),
    (106, 201, 201, 87),
    (85, 105, 65, 185),
    (168, 167, 162, 168),
    (188, 283, 302, 188),
    (208, 284, 322, 208),
)
EXTRA = (
    72, 103, 107, 124, 129, 137, 138, 143, 156, 158, 183, 186,
    204, 217, 221, 236, 244, 256, 282, 288, 291, 295, 307, 311,
    324,
)
WHITE = (
    8, 12, 23, 30, 45, 47, 53, 61, 68, 73, 76, 86,
    89, 94, 97, 98, 99, 100, 104, 110, 119, 120, 122, 123,
    126, 132, 133, 135, 139, 140, 147, 149, 150, 151, 157, 159,
    161, 179, 180, 187, 198, 199, 200, 206, 213, 216, 218, 220,
    223, 224, 225, 232, 238, 240, 242, 249, 251, 253, 257, 260,
    268, 276, 280, 281, 287, 294, 296, 298, 301, 305, 312, 315,
    321, 326, 332, 341, 342, 343, 344, 349, 351, 357, 366, 367,
    374, 379, 388, 389, 390, 393, 395, 396, 397,
)
# The first three sides are OX, OY, YX; so are the last three.
D = ((1,0),(0,1),(1,1),(1,-1))
SIDES = (
    ((-1,0),(1,0)), ((0,-1),(0,1)), ((-1,2),(1,-1)),
    ((1,-1),(-1,1)), ((1,1),(-1,-1)), ((-2,-4),(0,1)),
)


def point(i):
    assert 0 <= i < 400
    return i % 20 - 10, i // 20 - 9


def line(p, d, n):
    return tuple((p[0]+i*d[0],p[1]+i*d[1]) for i in range(n))


def starts(points):
    for x,y in points:
        for a,b in D:
            for i in range(7):
                yield (x-i*a,y-i*b),(a,b)


def inside(z):
    return -10 <= z[0] <= 9 and -9 <= z[1] <= 10


def check(board, black, white, pairs):
    ends = set().union(*pairs)
    assert len(ends) == 2*len(pairs)
    assert not black & white and not (black|white) & ends
    relevant = {frozenset(line(p,d,7)) for p,d in set(starts(black|white|ends))}
    if board == "square":
        assert all(map(inside,black|white|ends))
        relevant = {e for e in relevant if all(map(inside,e))}
    touch = active = tight = 0
    for e in relevant:
        assert not (e <= black or e <= white)
        paired = any(p <= e for p in pairs)
        if not paired:
            assert len(e-ends) >= 4
            if len(e-ends)==4 and not e & (black|white):
                tight += 1
        if e & black:
            touch += 1
            if not e & white:
                assert paired
                active += 1
    return touch,active,tight


def main():
    black, white = set(map(point,EXTRA)), set(map(point,WHITE))
    rays, mate = {}, {}
    for row in RELAYS:
        p,q,a,b = map(point,row)
        d = ((b[0]-a[0])//6,(b[1]-a[1])//6)
        l = line(a,d,7)
        assert d in D and l[-1]==b and p!=q and p in l and q in l
        rays[p] = set(l)
        mate[p] = q
        black |= set(l)-{p,q}
    pairs = [{x,y} for x,y in mate.items()]
    assert len(black)==len(white)==93 and len(pairs)==18
    for board,expected in (("plane",(1159,48,24)),("square",(739,48,24))):
        result = check(board,black,white,pairs)
        assert result == expected
        print(board,"Black-touched / activated / tight cold",*result)

    # Check every branch finishing from its two vertices. Previously played
    # White stones outside the vacant support cannot affect these moves.
    sides = [line(p,d,8) for p,d in SIDES]
    supports = []
    o = (0,0)
    for t,(x,y) in enumerate((((1,0),(0,1)),((-2,2),(-2,-2)))):
        for j,vertices in enumerate(({o,x},{o,y},{x,y})):
            axis = sides[3*t+j]
            inner = set(axis[1:-1])
            assert all(map(inside,axis)) and not set(axis) & (black|white)
            assert vertices <= inner
            payments = inner & mate.keys()
            assert len(payments)==3 and not payments & vertices
            pivot, = inner - vertices - payments
            need = set(axis) | {mate[p] for p in payments}
            assert len(need)==11 and not need & (black|white)
            supports.append(need)
            occupied = black | vertices
            paid = set()
            for p in sorted(payments):
                assert not rays[p] & (white|paid)
                assert rays[p]-occupied == {p,mate[p]}
                occupied.add(p)
                paid.add(mate[p])
            occupied.add(pivot)
            assert not (set(axis) & paid)
            assert set(axis[:7])-occupied == {axis[0]}
            assert set(axis[1:])-occupied == {axis[-1]}
        a,b,c = supports[-3:]
        assert a&b == {o} and a&c == {x} and b&c == {y}
    assert set.union(*supports[:3]) & set.union(*supports[3:]) == {o}
    print("Both triangles, six sides, eighteen real seven-relays: PASS")

    # Optional remote seed used only for the stronger plane prefix.
    star = [{(s*a,s*b),(2*s*a,2*s*b)} for a,b in D for s in (-1,1)]
    check("plane",{o},set(),star)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("please leave assertions enabled")
    main()
