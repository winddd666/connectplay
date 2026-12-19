"""Check the isolated V7 interval lemma against exact Maker-Breaker play."""

from functools import cache


def minimal(edges):
    unique = sorted(set(edges), key=int.bit_count)
    out = []
    for e in unique:
        if not any(e & f == f for f in out):
            out.append(e)
    return tuple(sorted(out))


def bits(mask):
    while mask:
        yield mask & -mask
        mask &= mask - 1


@cache
def black_wins(edges):
    if not edges:
        return False
    if any(e.bit_count() <= 1 for e in edges):
        return True
    cells = 0
    for e in edges:
        cells |= e
    for b in bits(cells):
        if all(
            black_wins(minimal(e ^ (e & b) for e in edges if not e & w)) for w in bits(cells ^ b)
        ):
            return True
    return False


def pairing(edges):
    out = []
    while edges:
        p = min(edges, key=int.bit_count)
        if p.bit_count() < 2:
            return None
        if p.bit_count() > 2:
            union = 0
            for e in edges:
                union |= e
            cells = list(bits(union))
            return out + [x | y for x, y in zip(cells[::2], cells[1::2], strict=False)]
        out.append(p)
        edges = [e & ~p for e in edges if e & p != p]
    return out


def check():
    total = 0
    first = None
    for height in range(7, 16):
        for free in range(1 << height):
            edges = [free & (127 << i) for i in range(height - 6)]
            ps = pairing(edges)
            assert black_wins(minimal(edges)) == (ps is None)
            if ps is not None:
                assert sum(p.bit_count() for p in ps) == sum(ps).bit_count() == 2 * len(ps)
                assert all(any(e & p == p for p in ps) for e in edges)
            elif first is None and all(e.bit_count() >= 2 for e in edges):
                twos = {e for e in edges if e.bit_count() == 2}
                if not any(x != y and x & y for x in twos for y in twos):
                    first = height, [p.bit_length() - 1 for p in bits(free)]
            total += 1
    assert first == (15, [1, 2, 7, 8, 9])
    print(total, "positions checked. First hidden fork:", first)


if __name__ == "__main__":
    check()
