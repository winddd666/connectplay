"""Rebuild real plane and W12 windows; verify literal witnesses."""
from collections import Counter
from functools import lru_cache
from itertools import product
import lzma
from pathlib import Path

assert __debug__
O = 0
E, NE = 1, 1+1j
D = (1, 1j, 1+1j, 1-1j)

# The only planar exception to the strict east policy.
EXCEPTION = [
    (4, 5), (-4, -3), (-2+2j, -4+4j), (6-4j, 5-3j),
    (2-4j, 2-3j), (3-3j, 2-2j), (-3j, -1j), (-2j, 1-1j),
    (-4-4j, -3-3j), (3+1j, 6+4j), (1j, 2j), (2+1j, 2+3j),
    (4-3j, 6-3j)
]
MARK = (-1-3j, 1-3j)


def norm(p):
    return max(abs(p.real), abs(p.imag))


def inside(p, left):
    return left is None or 0 <= p.real+left < 12


@lru_cache(None)
def through(p, left):
    return {frozenset(p+d*(k-j) for k in range(7))
            for d in D for j in range(7)
            if inside(p-d*j, left) and inside(p+d*(6-j), left)}


def inspect(black, white, pairs, radius, left=None):
    assert len(black) == len(white)
    assert len(set(black+white)) == 2*len(black)
    assert all(norm(a-b) == 1 for a, b in zip(black, white))
    ends = {a for pair in pairs for a in pair}
    assert len(ends) == 2*len(pairs) and not ends.intersection(black+white)
    assert all(inside(p, left) for p in ends | set(black+white))
    assert all(min(norm(p-b) for b in black) <= radius for p in ends)
    settled = set().union(*(through(w, left) for w in white),
                          *(through(i, left) & through(j, left) for i, j in pairs))
    assert all(through(p, left) <= settled for p in black)
    load = Counter(e for p in ends for e in through(p, left) if e not in settled)
    return {e for e in load if load[e] > 2}, ends


def opener(w, left=None):
    pairs = []
    for d, (a, b) in zip(D, ((1, 3), (1, 3), (1, 2), (2, 3))):
        for sign in (-1, 1):
            pair = sign*d*a, sign*d*b
            if w not in pair and all(inside(p, left) for p in pair):
                pairs.append(pair)
    assert not inspect([O], [w], pairs, 3, left)[0]


def take(data, q):
    n = next(data)
    assert 0 <= n <= 8 and n != 4
    w = q + n%3-1 + (n//3-1)*1j
    pairs = []
    for _ in range(next(data)):
        pairs.append(tuple(next(data)-15 + (next(data)-15)*1j for _ in range(2)))
    return w, pairs



def small():
    data = iter(lzma.decompress(Path(__file__).with_name('small.xz').read_bytes()))
    for width, height, reach in ((8, 12, 1), (9, 12, 2), (10, 12, 3), (10, 11, 1)):
        cells = set(range(width*height))
        windows = []
        for a in cells:
            for x, y in ((1, 0), (0, 1), (1, 1), (-1, 1)):
                if 0 <= a%width+6*x < width and a//width+6*y < height:
                    windows.append({a+k*(x+width*y) for k in range(7)})

        def d(a, b):
            return max(abs(a%width-b%width), abs(a//width-b//width))

        def verify(black, prior):
            w, n = next(data), next(data)
            assert 0 < d(black[-1], w) <= reach
            white = prior+[w]
            occupied = set(black+white)
            assert occupied <= cells and len(occupied) == 2*len(black)
            pairs = [(next(data), next(data)) for _ in range(n)]
            ends = {u for pair in pairs for u in pair}
            assert len(ends) == 2*n and ends <= cells-occupied
            assert all(min(d(p, b) for b in black) <= 2 for p in ends)
            common = None
            for e in windows:
                if e.intersection(white) or any(i in e and j in e for i, j in pairs):
                    continue
                assert not e.intersection(black)
                if len(e & ends) > 2:
                    possible = {p for p in e-ends if min(d(p, b) for b in black) <= 2}
                    common = possible if common is None else common & possible
            assert common is None or len(common) >= 2
            return w

        dist = Counter()
        for left in range((width+1)//2):
            for bottom in range((height+1)//2):
                origin = left+width*bottom
                first = verify([origin], [])
                for q in sorted(cells-{origin, first}):
                    v = verify([origin, q], [first])
                    dist[d(q, v)] += 1
        print(f'{width}x{height}:', sum(dist.values()), 'replies;', dict(sorted(dist.items())))
    assert next(data, None) is None


def main():
    small()
    data = iter(lzma.decompress(Path(__file__).with_name('witness.xz').read_bytes()))
    opener(E)
    for left in range(12):
        opener(NE if left < 6 else -1+1j, left)

    plain = 0
    for x, y in product(range(-11, 12), range(12)):
        q = x+y*1j
        if q in (O, E, 2):
            continue
        v, pairs = take(data, q)
        assert not inspect([O, q], [E, v], pairs, 4)[0]
        plain += 1
    assert plain == 273
    bad, ends = inspect([O, 2], [E, NE], EXCEPTION, 4)
    assert bad == {frozenset(x-3j for x in range(a, a+7)) for a in range(-4, 0)}
    assert set.intersection(*(set(e) for e in bad))-ends == set(MARK)
    assert max(map(norm, MARK)) <= 3
    other, _ = inspect([O, 2], [E, NE], EXCEPTION+[MARK], 4)
    assert len(other) == 10 and not bad & other
    print('Plane:', plain, 'ordinary representatives; one exceptional; 4 -> 10 deficits')

    stats = Counter()
    for left in range(6):
        for x, y in product(range(-left, 12-left), range(-11, 12)):
            q = x+y*1j
            if q in (O, NE):
                continue
            v, pairs = take(data, q)
            bad, ends = inspect([O, q], [NE, v], pairs, 3, left)
            if bad:
                common = set.intersection(*(set(e) for e in bad))-ends
                assert sum(min(norm(p), norm(p-q)) <= 3 for p in common) >= 2
            stats[len(bad)] += 1
    assert sum(stats.values()) == 1644
    assert next(data, None) is None
    print('W12:', sum(stats.values()), 'cases; deficit histogram:', dict(sorted(stats.items())))


if __name__ == '__main__':
    import obstruction
    main()
    obstruction.main()
