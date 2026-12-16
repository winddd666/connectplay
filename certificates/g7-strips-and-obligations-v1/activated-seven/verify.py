"""Legal prefixes and an exact-seven obstruction to activated pairing."""

BLACK = (
    (-1, -9), (-1, 10), (6, 3), (2, 3),
    (6, 2), (2, 2), (2, 1), (3, 2),
    (3, 1), (5, 3), (4, 1), (3, 6),
    (4, 3), (4, 6), (5, 2), (5, 6),
    (6, 1), (2, 5), (2, 6), (3, 3),
    (3, 5), (4, 2), (4, 5), (5, 1),
    (5, 5), (6, 5),
)
WHITE = (
    (7, 3), (2, 7), (1, 3), (1, 2),
    (7, 1), (1, 1), (7, 6), (3, 7),
    (7, 5), (5, 7), (4, 7), (1, 6),
    (1, 5), (5, -3), (8, -3), (0, -3),
    (-1, -3), (4, -4), (5, -4), (3, -4),
    (2, -4), (-1, -2), (4, -5), (5, -5),
    (3, -5), (2, -5),
)
CENTRAL_PAIRS = (
    ((6, 0), (6, 4)), ((2, 0), (2, 4)), ((3, 0), (3, 4)),
    ((4, 0), (4, 4)), ((5, 0), (5, 4)), ((6, 6), (6, 7)),
    ((7, 7), (8, 8)), ((6, -3), (6, -2)), ((0, -2), (1, -1)),
    ((7, -3), (8, -4)), ((7, 2), (8, 2)), ((7, 4), (8, 5)),
    ((2, -3), (2, -2)), ((6, -1), (7, -2)), ((7, -1), (8, -2)),
    ((1, -2), (2, -1)), ((0, 5), (1, 4)), ((0, 8), (1, 7)),
    ((0, -1), (1, 0)), ((0, -4), (1, -3)), ((9, 4), (10, 5)),
    ((3, -3), (3, -1)), ((8, 3), (9, 2)), ((7, 8), (8, 9)),
    ((8, 1), (9, 0)), ((7, 0), (8, -1)), ((4, -3), (4, -2)),
    ((3, -2), (4, -1)), ((5, -2), (5, -1)), ((-1, 2), (0, 3)),
    ((7, -4), (8, -5)),
)

DIRECTIONS = ((1,0),(0,1),(1,1),(1,-1))
BOARDS = [
    ('plane', None, None, (334,135,47)),
    ('W10', 10, None, (173,64,38)),
    ('W12', 12, None, (215,81,41)),
    ('20x20', 20, 20, (209,78,37)),
    ('10x20', 10, 20, (144,49,34)),
]


def check(ok):
    if not ok:
        raise ValueError('certificate failed')


def window(x,y,dx,dy):
    return frozenset((x+j*dx,y+j*dy) for j in range(7))


def through(v):
    x,y = v
    return {window(x-j*a,y-j*b,a,b) for a,b in DIRECTIONS for j in range(7)}


def matching():
    m = [frozenset(p) for p in CENTRAL_PAIRS]
    for x,y in BLACK[:2]:
        for a,b in DIRECTIONS:
            for sign in (-1,1):
                m.append(frozenset((x+i*sign*a,y+i*sign*b) for i in (1,2)))
    check(len(m) == 47 and len(set().union(*m)) == 2*len(m))
    return m


def replay_prefixes(inside):
    check(len(BLACK) == len(WHITE) == 26)
    check(len(set(BLACK + WHITE)) == 52 and all(map(inside, BLACK + WHITE)))
    pairs = [p for p in matching() if all(map(inside,p))]
    check(not set().union(*pairs).intersection(BLACK + WHITE))
    black, white, touched = set(), set(), set()
    for b,w in zip(BLACK, WHITE):
        black.add(b)
        touched.update(e for e in through(b) if all(map(inside,e)))
        check(not any(e <= black for e in touched))
        white.add(w)
        check(not any(e <= white for e in through(w)))
        # Unfold EVERY window touching a Black stone, not just the tactic.
        active = [e for e in touched if not e & white]
        check(all(any(p <= e for p in pairs) for e in active))
    return len(touched), len(active), len(pairs)


def force(inside):
    # Each omitted White choice is quantified by a live one- or two-end
    # condition: it cannot help against that prescribed continuation.
    black, white = set(BLACK), set(WHITE)
    gate = [window(6,y,0,1) for y in (-1,0)]
    columns = [window(x,0,0,1) for x in range(2,6)]
    cold = [window(x,0,1,0) for x in (0,1)]
    for line in gate+columns+cold:
        check(all(map(inside,line)) and not line & white)
    check(all(not line & black for line in cold))
    first = (6,0)
    check(first not in black | white)
    black.add(first)
    pivot, left, right = (6,4), (6,-1), (6,6)
    check([line-black for line in gate] == [{pivot,left},{pivot,right}])
    # Outside these three replies, pivot produces two singleton wins.
    for first_white in (pivot, left, right):
        b, w = set(black), white | {first_white}
        for x,line in zip(range(2,6), columns):
            next_black, only_white = (x,0), (x,4)
            check(not line & w and line-b == {next_black,only_white})
            b.add(next_black)
            check(line-b == {only_white})
            # Any other White reply allows immediate completion here.
            w.add(only_white)
        last = (1,0)
        check(last not in b | w)
        b.add(last)
        check(len(b - set(BLACK)) == 6)
        check(not any(line & w for line in cold))
        check([line-b for line in cold] == [{(0,0)}, {(7,0)}])
    # White cannot block both singleton completions with one stone.


def main():
    for name,width,height,expected in BOARDS:
        def inside(v):
            x,y = v
            return ((width is None or 0 <= x+1 < width) and
                    (height is None or 0 <= y+9 < height))
        totals = replay_prefixes(inside)
        check(totals == expected)
        force(inside)
        print(name, 'touched/live/pairs', totals, '26 prefixes; exact 7')


if __name__ == '__main__':
    main()
