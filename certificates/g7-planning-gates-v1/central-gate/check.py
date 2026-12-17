"""Reject a two-dormant-pair, radius-three reserve in three rounds."""
from itertools import combinations, product

if not __debug__:
    raise SystemExit("Enable assertions")


def bits(mask):
    while mask:
        x = mask & -mask
        yield x
        mask -= x


def test(board, black, white, extra=(), exclude=(), flip=False, budget=2):
    def order(p):
        return (-p.imag if flip else p.imag, p.real)
    point = {x: 1 << i for i, x in enumerate(sorted(board, key=order))}
    eligible = board - black - white
    free = sum(point[x] for x in eligible if
               any(max(abs((x-y).real), abs((x-y).imag)) <= 3 for y in black))
    # One pending unrestricted White (including the outside sentinel).
    choices = sum(point[x] for x in eligible if x not in exclude) | (1 << len(board))
    # Optionally also an earlier White in the restricted extra domain.
    # Extra and final may even coincide: this relaxation helps White.
    first = sum(point[x] for x in eligible if x in extra)
    assert not extra or first
    windows, incidence = [], {v: 0 for v in point.values()}
    hot = 0
    for p in sorted(board - white, key=order):
        v = -1j if flip else 1j
        for d in (1, v, 1+v, -1+v):
            e = {p+d*k for k in range(7)}
            if e <= board and not e & white:
                term = 1 << len(windows)
                if e & black:
                    hot |= term
                for x in e:
                    incidence[point[x]] |= term
                windows.append(sum(point[x] for x in e))
    line = {1 << j: e for j, e in enumerate(windows)}
    planes = [sum(1 << j for j, e in enumerate(windows)
                  if (e & free).bit_count() & weight) for weight in (1, 2, 4)]
    calls = 0

    def dfs(f, one, two, paid, due, dom, prev, lo, mid, hi, dormant=0):
        nonlocal calls
        # Each pair branch has already excluded both White domains
        # from the selected window, hence collision is impossible.
        calls += 1
        assert due, "surviving reserve"
        forced = due & ~(mid | hi)
        if forced and not prev:
            for bit in bits(forced):
                dom &= line[bit]
                if not dom:
                    return
            paid |= forced
            due ^= forced
            assert due, "surviving reserve"

        # Select a deficient window, preferring few options and hot windows.
        pool = forced if prev and forced else (due & ~hi or due)
        pool = pool & ~mid or pool
        pool = pool & hot or pool
        pool = pool & ~lo or pool
        j = pool & -pool
        if prev:
            inside = prev & line[j]
            if inside:
                dfs(f, one, two, paid | j, due ^ j, dom, inside, lo, mid, hi, dormant)
            prev &= ~line[j]
            if not prev:
                return
        inside = dom & line[j]
        if inside:
            dfs(f, one, two, paid | j, due ^ j, inside, prev, lo, mid, hi, dormant)
        dom &= ~line[j]
        if not dom:
            return
        for x, y in combinations(bits(f & line[j]), 2):
            touch = incidence[x] | incidence[y]
            both = incidence[x] & incidence[y]
            # Subtract one from the free count in every unsettled window
            # that meets just one endpoint. Settled counts are irrelevant.
            z = touch & ~(paid | both)
            a, b, c = lo ^ z, mid ^ (z & ~lo), hi ^ (z & ~(lo | mid))
            remain = f ^ x ^ y
            new = paid | both
            # A new real pair hits every common window. A third endpoint
            # without a whole pair makes a new cold deficit.
            dfs(remain, one | touch, two | (one & touch), new,
                (due | (two & touch)) & ~new, dom, prev, a, b, c, dormant)
            if dormant < budget and not j & hot:
                # Deferred marks do not add load. A common hot window
                # loses two available endpoints but is not settled.
                new = paid | (both & ~hot)
                z = both & ~new
                dfs(remain, one, two, new, due & ~new, dom, prev,
                    a, b ^ z, c ^ (z & ~b), dormant+1)

    dfs(free, 0, 0, 0, hot, choices, first, *planes)
    return calls





# First White at (0,1); second White, then active and dormant pairs.
CORNERS = {
    1-1j: (
        [(-2-2j, -1-1j), (1+2j, 1+3j), (1+1j, 3+3j), (2, 4),
         (-3, -1), (2+1j, 3+2j), (-3j, -2j), (-2-3j, -1j)],
        []),
    -1j: (
        [(2, 4), (-2, -1), (-1+1j, -3+3j), (-3-3j, -2-2j),
         (2+2j, 3+3j), (1+1j, 1+2j), (3-3j, 1-1j), (1-3j, 1-2j)],
        [(-2-3j, -1-3j)]),
    1+1j: (
        [(3, 4), (-3, -2), (-1+1j, -3+3j), (2+1j, 4+3j),
         (3-3j, 2-2j), (1-2j, 1-1j), (-2j, -1j), (-2-3j, -1-2j)],
        [(3-2j, 4-2j), (-3-2j, -2-2j)]),
    2: (
        [(-2-2j, 1+1j), (2+2j, 3+3j), (-3, -1), (1+2j, 1+3j),
         (2+1j, 4+3j), (-1+1j, -3+3j), (3-3j, 2-2j), (1-3j, 1-1j),
         (-3j, -2j), (-2-3j, -1j)],
        [(-1-2j, 1-2j), (3j, 2+3j), (2-3j, 4-3j), (-3-3j, -1-3j)]),
}


def witness(board, v, m, d):
    black, white = {0, 1}, {1j, v}
    assert len(black | white) == 4 and black | white <= board
    ends = {x for pair in m+d for x in pair}
    assert len(ends) == 2*len(m+d) and ends <= board - black - white
    assert all(any(max(abs((x-y).real), abs((x-y).imag)) <= 3
                   for y in black) for x in ends)
    active = {x for pair in m for x in pair}
    short = 0
    for x, step in product(board, (1, 1j, 1+1j, 1-1j)):
        e = {x+k*step for k in range(7)}
        if e <= board and not e & white and not any(set(p) <= e for p in m):
            assert not e & black
            if len(e - active) < 5:
                assert any(set(p) <= e for p in d)
                short += 1
    return short


FOLLOW = {1j: {1-1j: 2j}, 1+1j: {-1j: -2j, 1-1j: -2}}


def main():
    board = {x+y*1j for x, y in product(range(-5, 7), range(-8, 9))}
    group = {p for p in board if p and p.imag >= 0 and p.real <= 0 and p != 1j}
    assert len(group) == 52
    assert list(CORNERS) == [1-1j, -1j, 1+1j, 2]
    assert [len(d) for _, d in CORNERS.values()] == [0, 1, 2, 4]
    for v, (m, d) in CORNERS.items():
        short = witness(board, v, m, d)
        if len(d) in (1, 2):
            test(board, {0, 1}, {1j, v}, exclude=board, budget=len(d)-1)
        print('White pair', 1j, v, 'minimum', len(d), 'short windows', short)
    print('Central pair', test(board, {0, 1}, set(), group, budget=3))
    print('Outside', test(board, {0, 1}, set(), budget=3))
    print('Preempted', test(board, {0, -1}, {1}))
    for w, row in FOLLOW.items():
        q = -1j if w == 1j else -1
        calls = test(board, {0, q}, {w}, exclude=row, flip=True)
        print('First', w, calls)
        for v, t in row.items():
            assert len({0, q, t, w, v}) == 5 and {0, q, t, w, v} <= board
            print('Last', v, t, test(board, {0, q, t}, {w, v}, flip=t != -2j))


if __name__ == "__main__":
    main()
