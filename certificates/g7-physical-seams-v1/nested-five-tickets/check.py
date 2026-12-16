"""Four nested real seven-windows can need five complementary tickets."""
from functools import lru_cache
from itertools import permutations

if not __debug__:
    raise RuntimeError("Run without -O")

LEFT = (25, 44, 72, 82, 99)
RIGHT = (20, 46, 57, 105)
WITNESS = tuple(map(int, "00000000000000000000033312444444"))


def elements(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def reduce_goals(sets):
    out = []
    for item in sorted(set(sets), key=int.bit_count):
        if not any(g & item == g for g in out):
            out.append(item)
    return tuple(sorted(out))


@lru_cache(None)
def safe(goals):
    if not goals:
        return True
    if any(g.bit_count() < 2 for g in goals):
        return False
    active = 0
    for g in goals:
        active |= g
    for black in elements(active):
        for white in elements(active ^ black):
            after = reduce_goals(g & ~black for g in goals if not g & white)
            if safe(after):
                break
        else:
            return False
    return True


def dual(f):
    return tuple(4-z for z in reversed(f))


def local(duties, f):
    # Masks 0..6 are physical. Score s>0 forbids the first 5-s points.
    extra = [(b << 7) | ((1 << (5-s))-1) for b, s in enumerate(f) if s]
    return safe(reduce_goals([*duties, *extra]))


def joint(left, right, f):
    assert len(f) in (16, 32)
    assert all(0 <= x <= 4 for x in f)
    assert all(f[b] <= f[a | b] for a in range(len(f)) for b in range(len(f)))
    return local(left, f) and local(right, dual(f))


def four(left, right):
    # Search intervals of increasing 4-ticket scores. Index order only
    # sets the branching order and the representative under ticket renaming.
    masks = range(16)
    order = (1, 2, 4, 8, 7, 11, 13, 14, 3, 5, 6, 9, 10, 12, 0, 15)
    assert sorted(order) == list(masks)
    renamings = [
        tuple(sum(1 << p[i] for i in range(4) if a >> i & 1) for a in masks)
        for p in permutations(range(4))
    ]
    below = [[b for b in masks if a & b == b] for a in masks]
    above = [[b for b in masks if a & b == a] for a in masks]
    stats = [0, 0, 0]

    def possible(lo, hi):
        for p in renamings[1:]:
            for a in order:
                b = p[a]
                if a == b:
                    continue
                if lo[a] > hi[b]:
                    return False
                if lo[a] != hi[a] or lo[b] != hi[b] or lo[a] != lo[b]:
                    break
        return True

    def visit(lo, hi):
        if not possible(lo, hi):
            return None
        stats[0] += 1
        if not local(left, lo):
            stats[1] += 1
            return None
        if not local(right, dual(hi)):
            stats[2] += 1
            return None
        if lo == hi:
            return tuple(lo)
        a = next(k for k in order if lo[k] != hi[k])
        for value in range(lo[a], hi[a]+1):
            u, v = lo.copy(), hi.copy()
            for b in above[a]:
                u[b] = max(u[b], value)
            for b in below[a]:
                v[b] = min(v[b], value)
            result = visit(u, v)
            if result is not None:
                return result
        return None

    return visit([0]*16, [4]*16), stats


def main():
    pads = {4, 5}
    for i in range(1, 5):
        a = {3-j for j in range(i)}
        b = {6+j for j in range(5-i)}
        assert a | pads | b == set(range(4-i, 11-i))
    assert joint(LEFT, RIGHT, WITNESS)
    print("five-ticket witness: both sides safe")
    witness, stats = four(LEFT, RIGHT)
    assert witness is None
    print("four-ticket intervals, left and right failures:", *stats)
    for side, duties in enumerate((LEFT, RIGHT)):
        for mask in duties:
            reduced = tuple(x for x in duties if x != mask)
            a, b = (LEFT, reduced) if side else (reduced, RIGHT)
            f, _ = four(a, b)
            assert f is not None and joint(a, b, f)
    print("removing any of the nine core duties allows four tickets")


if __name__ == "__main__":
    main()
