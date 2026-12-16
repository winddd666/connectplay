"""Exhaust regular and dormant pairs against the small-box attacks."""
from itertools import combinations, product

if not __debug__:
    raise SystemExit("Enable assertions")


def bits(mask):
    while mask:
        x = mask & -mask
        yield x
        mask -= x


def test(board, black, white, radius=3, final=None):
    order = lambda p: (p.imag, p.real)
    point = {x: 1 << i for i, x in enumerate(sorted(board, key=order))}
    eligible = board - black - white
    free = sum(point[x] for x in eligible if
               any(max(abs((x-y).real), abs((x-y).imag)) <= radius for y in black))
    # None: arbitrary White 2. Empty final set: no further White stone.
    # The extra bit always allows an outside response.
    choices = sum(point[x] for x in eligible if final is None or x in final) | (1 << len(board))
    windows, incidence = [], {v: 0 for v in point.values()}
    hot = 0
    for p in sorted(board - white, key=order):
        for d in (1, 1j, 1-1j, 1+1j):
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

    def dfs(f, one, two, paid, due, dom, lo, mid, hi, dormant=0):
        nonlocal calls
        # f is the set of unassigned eligible endpoints. Assigned endpoints
        # are not possible sites for White 2 (represented by the domain dom).
        dom &= ~(free ^ f)
        if not dom:
            return
        calls += 1
        forced = due & ~(mid | hi)
        for bit in bits(forced):  # fewer than two free sites: only White pays
            dom &= line[bit]
            if not dom:
                return
        paid |= forced
        due ^= forced
        assert due, "surviving reserve"

        # Select a deficient window, preferring few options and hot windows.
        pool = due & ~hi or due
        pool = pool & ~mid or pool
        pool = pool & hot or pool
        pool = pool & ~lo or pool
        j = pool & -pool
        inside = dom & line[j]
        if inside:
            dfs(f, one, two, paid | j, due ^ j, inside, lo, mid, hi, dormant)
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
                (due | (two & touch)) & ~new, dom, a, b, c, dormant)
            if dormant < 2 and not j & hot:
                # Deferred marks do not add load. A common hot window
                # loses two available endpoints but is not settled.
                new = paid | (both & ~hot)
                z = both & ~new
                dfs(remain, one, two, new, due & ~new, dom,
                    a, b ^ z, c ^ (z & ~b), dormant+1)

    dfs(free, 0, 0, 0, hot, choices, *planes)
    return calls



def centered(half, radius):
    grid = {x+y*1j for x, y in product(range(-half, half+1), repeat=2)}
    total = count = 0
    for x in range(half+1):
        for y in range(x+1):
            first = x+y*1j
            total += test(grid, {0, -1}, {first} if first else set(), radius)
            count += 1
    print('Centered', 2*half+1, 'square:', count, 'White-1 classes,', total, 'nodes')


def narrow():
    grid = {x+y*1j for x, y in product(range(-1, 6), range(-6, 7))}
    total = count = 0
    for x, y in product(range(-1, 6), range(7)):
        w = x+y*1j
        q = 1 if w == -1 else -1
        total += test(grid, {0, q}, {w} if w else set(), 2)
        count += 1
    print('7x13:', count, 'White-1 classes,', total, 'nodes')


def bounded(reach):
    width = 8+reach
    board = {x+y*1j for x, y in product(range(-2, width-2), range(-5, 7))}

    def norm(z):
        return max(abs(z.real), abs(z.imag))

    total = 0
    for x, y in product(range(-reach, reach+1), repeat=2):
        w = x+y*1j
        if not w:
            continue
        if w not in {d*k for d in (1, 1j, 1+1j) for k in range(1, reach+1)}:
            # Already fails at round one: only the sentinel can be added.
            total += test(board, {0}, {w}, 2, set())
            continue
        q = (-1+1j if reach == 1 else 1-3j) if w == 1j else -1
        allowed = {p for p in board if norm(p-q) <= reach}
        total += test(board, {0, q}, {w}, 2, allowed)
    print(f'{width}x12 with reply reach {reach}:', total, 'nodes')


def main():
    narrow()
    centered(5, 2)
    bounded(1)
    bounded(2)
    centered(6, 3)


if __name__ == "__main__":
    main()
