"""Mate-first continuations, using only the standard library and exact moves."""
from functools import lru_cache
from itertools import combinations, permutations, product

if not __debug__:
    raise SystemExit("Run without -O")


def matchings(left, right):
    # A subset of the left sites is mapped injectively to right sites.
    for size in range(len(left) + 1):
        for xs in combinations(left, size):
            for ys in permutations(right, size):
                yield tuple(zip(xs, ys))


@lru_cache(None)
def win(windows, free, links, white):
    """Whether Black completes a remaining target within its remaining length.

    All windows initially have length n after removing the filled core.
    Every move by Black must belong to the eventual winning window; otherwise
    the move limit cannot be met. A surviving window contains no intact pair.
    """
    if not windows:
        return False
    if not windows[0]:
        return True
    live = frozenset.union(*windows)
    mate = {x: y for a, b in links for x, y in ((a, b), (b, a))}
    if white:
        for p in live:
            # White takes an actual live site; its intact mate becomes free.
            sub = tuple(h for h in windows if p not in h)
            extra = {mate[p]} if p in mate else set()
            rest = tuple(g for g in links if p not in g)
            if not win(sub, (free - {p}) | extra, rest, False):
                return False
        # An outside move is either irrelevant or releases one live mate.
        # Allow the irrelevant move even on a board without spare cells.
        if not win(windows, free, links, False):
            return False
        for p in live - free:
            if mate.get(p) not in live:
                rest = tuple(g for g in links if p not in g)
                if not win(windows, free | {p}, rest, False):
                    return False
        return True
    for p in live:
        sub = tuple(h - {p} for h in windows if p in h)
        # An intact pair forces an external reply on every surviving window.
        assert all(mate.get(p) not in h for h in sub)
        rest = tuple(g for g in links if p not in g)
        if win(sub, free - {p}, rest, p in free):
            return True
    return False


def census(n):
    left, right = set(range(-n, 0)), set(range(1, n + 1))
    all_windows = tuple(frozenset(range(-k, 0)) | frozenset(range(1, n-k+1))
                        for k in range(n+1))
    total = admissible = lost = lost_with_bridge = 0
    for x, y in product(left, right):
        free = frozenset((x, y))
        for links in matchings(left-{x}, right-{y}):
            total += 1
            windows = tuple(h for h in all_windows
                            if not any(a in h and b in h for a, b in links))
            if any(not free & h for h in windows):
                continue
            admissible += 1
            black = win(windows, free, links, True)
            short = any((7-n) + b-a-1 <= 7 for a, b in links)
            assert black != short, (n, x, y, links)
            lost += black
            lost_with_bridge += black and bool(links)
    return total, admissible, lost, lost_with_bridge


if __name__ == "__main__":
    rows = []
    for n in range(1, 6):
        row = census(n)
        print("wing length", n, "total / admissible / lost / lost despite bridge:", *row)
        rows.append(row)
        win.cache_clear()
    assert tuple(map(sum, zip(*rows))) == (5841, 4943, 460, 425)
    print("PASS: exactly the no-short-bridge wings lose under mate-first")
