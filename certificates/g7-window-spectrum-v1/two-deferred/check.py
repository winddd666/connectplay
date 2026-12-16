"""Check 21,608 independent 10x15 leaves and their common prefixes."""
import lzma
from collections import Counter
from itertools import combinations
from pathlib import Path

assert __debug__
cells = set(range(150))
O = 71  # index x+1 + 10*(y+7)
windows = []
for p in cells:
    for dx, dy in ((1, 0), (0, 1), (1, 1), (-1, 1)):
        if 0 <= p % 10 + 6*dx < 10 and p//10 + 6*dy < 15:
            windows.append({p+i*(dx+10*dy) for i in range(7)})
assert len(windows) == 222


def dist(i, j):
    return max(abs(i%10-j%10), abs(i//10-j//10))


def available(bad):
    """Return a sufficient number of disjoint dormant pairs, or reject."""
    if not bad:
        return 0
    if len(set.intersection(*bad)) >= 2:
        return 1
    for pair in combinations(bad[0], 2):
        rest = [e for e in bad if not set(pair) <= e]
        if len(set.intersection(*rest)-set(pair)) >= 2:
            return 2
    raise AssertionError('uncovered short window')


def read(data, black, old):
    w, size = next(data), next(data)
    assert w in cells-set(black) and w not in old
    assert dist(w, black[-1]) <= 3
    ends = [next(data) for _ in range(2*size)]
    used = set(ends)
    assert len(used) == len(ends) and used <= cells-set(black)-old-{w}
    assert all(min(dist(i, u) for u in black) <= 3 for i in used)
    pairs = list(zip(ends[::2], ends[1::2]))
    bad = []
    for e in windows:
        if w in e or e & old or any(i in e and j in e for i, j in pairs):
            continue
        assert not e.intersection(black)
        if len(e & used) >= 3:
            bad.append({z for z in e-used if min(dist(z,u) for u in black) <= 3})
    return w, available(bad), len(bad)


def verify():
    data = iter(lzma.decompress(Path(__file__).with_name('moves.xz').read_bytes()))
    w, marked, _ = read(data, [O], set())
    assert w == 82 and not marked
    count, marks, distances = Counter(), Counter(), Counter()
    for q in sorted(cells-{O, w}):
        assert next(data) == q
        v, marked, _ = read(data, [O, q], {w})
        assert not marked
        for t in sorted(cells-{O, w, q, v}):
            x, marked, bad = read(data, [O, q, t], {w, v})
            count[bad] += 1
            marks[marked] += 1
            distances[dist(x, t)] += 1
    assert next(data, None) is None
    assert sum(count.values()) == 148*146
    print('Short cold windows:', dict(sorted(count.items())))
    print('Dormant pairs:', dict(sorted(marks.items())))
    print('Third reply distances:', dict(sorted(distances.items())))


if __name__ == '__main__':
    verify()
