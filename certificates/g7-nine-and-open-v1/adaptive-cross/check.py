"""Test an arbitrary two-payment cleanup, with unbounded payment radius."""
from itertools import combinations, product
from functools import lru_cache

if not __debug__:
    raise SystemExit("Enable assertions")


def bits(mask):
    while mask:
        x = mask & -mask
        yield x
        mask -= x


def test(board, black, white, extra=(), exclude=(), low_first=False):
    def order(p):
        return (p.imag, p.real)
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
        v = 1j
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
    outside = sum(point[x] for x in eligible) ^ free
    calls = 0

    @lru_cache(16384)
    def envelope(sets):
        union = 0
        for s in sets:
            if s.bit_count() < 2:
                return 0
            union |= s
        if len(sets) == 1:
            return union
        if len(sets) == 2:
            return union if union.bit_count() >= 4 or (sets[0] & sets[1]).bit_count() >= 2 else 0
        # For each possible center, intersect all debts missing it.
        # A degree-2 center has a unique star. At degree >=3 only
        # the center lies in every star using this center.
        core = -1
        for x in bits(union):
            # -1 acts as an unrestricted domain until the first
            # omission. A universal center has at least three partners.
            partners = -1
            for s in sets:
                if not s & x:
                    partners &= s
                    if partners.bit_count() < 2:
                        break
            else:
                core &= (x | partners) if partners != -1 and partners.bit_count() == 2 else x
                if not core:
                    return union
        return 0

    def dfs(f, one, two, paid, due, dom, prev, lo, mid, hi, debts=(), covered=0):
        nonlocal calls
        # Each pair branch has already excluded both White domains
        # from the selected window, hence collision is impossible.
        calls += 1
        assert due, "surviving reserve"
        # Crucially, a cold deficit with <2 nearby sites can still use
        # remote payments. Only a hot window forces an immediate White.
        forced = due & hot & ~(mid | hi)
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
        pool = pool & ~lo or pool
        pool = pool & hot or pool
        j = (pool & -pool) if low_first else 1 << (pool.bit_length()-1)
        if prev:
            inside = prev & line[j]
            if inside:
                dfs(f, one, two, paid | j, due ^ j, dom, inside, lo, mid, hi, debts, covered)
            prev &= ~line[j]
            if not prev:
                return
        inside = dom & line[j]
        if inside:
            dfs(f, one, two, paid | j, due ^ j, inside, prev, lo, mid, hi, debts, covered)
        dom &= ~line[j]
        if not dom:
            return
        if not j & hot:
            more = debts + (line[j] & (f | outside),)
            mask = envelope(more)
            if mask:
                dfs(f, one, two, paid | j, due ^ j, dom, prev, lo, mid, hi, more, mask)
        for x, y in combinations(bits(f & line[j]), 2):
            touch = incidence[x] | incidence[y]
            both = incidence[x] & incidence[y]
            # Subtract one from the free count in every unsettled window
            # that meets just one endpoint. Settled counts are irrelevant.
            z = touch & ~(paid | both)
            a, b, c = lo ^ z, mid ^ (z & ~lo), hi ^ (z & ~(lo | mid))
            remain = f ^ x ^ y
            if covered & (x | y):
                revised = tuple(s & ~(x | y) for s in debts)
                mask = envelope(revised)
                if not mask:
                    continue
            else:
                revised, mask = debts, covered
            new = paid | both
            # A new real pair hits every common window. A third endpoint
            # without a whole pair makes a new cold deficit.
            dfs(remain, one | touch, two | (one & touch), new,
                (due | (two & touch)) & ~new, dom, prev, a, b, c, revised, mask)

    dfs(free, 0, 0, 0, hot, choices, first, *planes)
    return calls


FOLLOW = {1j: {1-1j: 2j}, 1+1j: {-1j: -2j, 1-1j: -2, 1: -2},
          1: {1j: 2j, -1+1j: 2, 1+1j: -2, -1j: -2j, -1-1j: 2, 1-1j: -2}}


def main():
    board = {x+y*1j for x, y in product(range(-5, 7), range(-8, 9))}
    group = {p for p in board if p and p.imag >= 0 and p.real <= 0 and p != 1j}
    assert len(group) == 52
    print('Central pair', test(board, {0, 1}, set(), group))
    print('Outside', test(board, {0, 1}, set()))

    for w, row in FOLLOW.items():
        q = -1j if w == 1j else -1
        calls = test(board, {0, q}, {w}, exclude=row, low_first=w != 1+1j)
        print('First', w, calls)
        for v, t in row.items():
            assert len({0, q, t, w, v}) == 5 and {0, q, t, w, v} <= board
            if w == 1 and v.imag < 0:
                assert row[v.conjugate()] == t.conjugate()
                continue  # Reflection in y.
            if w == 1+1j and v == 1:
                assert FOLLOW[v][w] == t
                continue  # Same Black and White sets including t.
            print('Last', v, t, test(board, {0, q, t}, {w, v},
                                     low_first=t == -2j or w == 1))


if __name__ == "__main__":
    main()
