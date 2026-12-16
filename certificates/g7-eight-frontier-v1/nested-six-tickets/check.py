"""Four nested real seven-windows can need six complementary tickets."""
from functools import lru_cache
from itertools import permutations

if not __debug__:
    raise RuntimeError("Run without -O")

LEFT = (24, 46, 52, 67, 73, 106)
RIGHT = (18, 44, 52)
WITNESS = tuple(map(int, "0000001200020012000300240003004400142344001423440014234400142344"))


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


def after(goals, black, white=0):
    return reduce_goals(g & ~black for g in goals if not g & white)


def local(duties, f, black=0, white=0, white_first=False):
    extra = [(b << 7) | ((1 << (5-s))-1) for b, s in enumerate(f) if s]
    remaining = after([*duties, *extra], black, white)
    if not white_first:
        return safe(remaining)
    active = 0
    for g in remaining:
        active |= g
    return safe(remaining) or any(
        safe(after(remaining, 0, w)) for w in elements(active)
    )


def four(reply):
    # Search intervals of monotone scores h on the four *remaining* tickets.
    # After right B0, Wt, Black must start. After left B0, Wj, Bt, White starts.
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
        if not local(RIGHT, lo, black=1):
            stats[1] += 1
            return None
        if not local(LEFT, dual(hi), 1, 1 << reply, white_first=True):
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
    f = WITNESS
    assert len(f) == 64 and all(0 <= x <= 4 for x in f)
    assert all(f[b] <= f[a | b] for a in range(64) for b in range(64))
    assert local(LEFT, f) and local(RIGHT, dual(f))
    print("six-ticket witness: both sides safe")
    assert safe(LEFT) and not safe(reduce_goals((*LEFT, 15)))
    assert not safe(after(LEFT, 1))
    replies = [i for i in range(1, 7) if safe(after(LEFT, 1, 1 << i))]
    assert replies == [3, 6]
    for j in replies:
        witness, stats = four(j)
        assert witness is None
        print("left reply", j, "intervals / right failures / left failures:", *stats)


if __name__ == "__main__":
    main()
