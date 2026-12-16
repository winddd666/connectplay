"""Upper witnesses for small boards. Run python3 -B upper.py (no packages)."""
from collections import Counter
from itertools import combinations, product
from pathlib import Path

assert __debug__
N, NE, O = (0, 1), (1, 1), (0, 0)


def box(l, r, b, t):
    return tuple(product(range(-l, r+1), range(-b, t+1)))


def boards():
    # 0 means an infinite height; the finite band is enough up to distance 12.
    for width, height in [(8, 12), (10, 11), (12, 12), (11, 0)]:
        radius = 2 if width in (8, 10) else 3
        for l in range((width+1)//2):
            for b in range((height+1)//2 or 1):
                if width == height and b > l:
                    continue
                w = N if width == 8 and l >= 2 and b == 5 else NE
                h = (l, width-1-l, b, height-1-b) if height else (l, width-1-l, 21, 21)
                yield h, w, radius


def distance(p, q):
    return max(abs(p[0]-q[0]), abs(p[1]-q[1]))


def bits(m):
    while m:
        t = m & -m
        yield t.bit_length()-1
        m ^= t


class Board:
    def __init__(self, h):
        points = box(*h)
        self.xy = points
        self.id = {p: i for i, p in enumerate(points)}
        self.inc = [0]*len(points)
        self.win = []
        for x, y in points:
            for u, v in ((1, 0), (0, 1), (1, 1), (1, -1)):
                if (x+6*u, y+6*v) not in self.id:
                    continue
                members = [self.id[x+i*u, y+i*v] for i in range(7)]
                j = 1 << len(self.win)
                self.win.append(sum(1 << a for a in members))
                for a in members:
                    self.inc[a] |= j
        self.around = {}

    def near(self, p, r):
        if (p, r) not in self.around:
            x, y = p
            self.around[p, r] = tuple(self.id[x+i, y+j] for i, j in box(r, r, r, r)
                                      if (x+i, y+j) in self.id)
        return self.around[p, r]

    def solve(self, black, white, r, limit=100, hint=None):
        """Find a candidate or return None. Never infer a lower bound here."""
        idx, inc, win = self.id, self.inc, self.win
        assert len(set(black+white)) == 2*len(black) == 2*len(white)
        assert all(distance(a, b) <= 2 for a, b in zip(black, white))
        free = hot = paid = 0
        for p in black:
            hot |= inc[idx[p]]
            free |= sum(1 << i for i in self.near(p, r))
        for p in white:
            paid |= inc[idx[p]]
        free &= ~sum(1 << idx[p] for p in black+white)
        hot &= ~paid
        nodes, path = 0, []

        def visit(f, due, one, two, screened, depth):
            nonlocal nodes
            nodes += 1
            if not due:
                return True
            if nodes > limit:
                return False
            k, chosen = 8, 0
            for j in bits(due):
                m = f & win[j]
                a = m.bit_count()
                if a < 2:
                    return False
                if a < k:
                    k, chosen = a, m
                    if k == 2:
                        break
            pairs = list(combinations(bits(chosen), 2))
            if k > 2:
                pairs.sort(key=lambda p: (inc[p[0]] & inc[p[1]] & due).bit_count(),
                           reverse=True)
            if hint is not None:
                pairs = [pairs[hint[depth] if depth < len(hint) else 0]]
            for a, b in pairs:
                touch = inc[a] | inc[b]
                guard = screened | (inc[a] & inc[b])
                if visit(f ^ (1 << a) ^ (1 << b), (due | (two & touch)) & ~guard,
                         one | touch, two | (one & touch), guard, depth+1):
                    path.append((a, b))
                    return True
                if nodes > limit:
                    return False
            return False

        if not visit(free, hot, 0, 0, paid, 0):
            return None
        # Check the physical matching afresh, ignoring all DFS state.
        ends = {i for p in path for i in p}
        assert len(ends) == 2*len(path)
        assert all(self.xy[i] not in black+white and
                   min(distance(self.xy[i], b) for b in black) <= r for i in ends)
        marks = sum(1 << i for i in ends)
        fired = avoid = 0
        for p in white:
            avoid |= inc[idx[p]]
        for p in black:
            fired |= inc[idx[p]]
        for a, b in path:
            avoid |= inc[a] & inc[b]
        assert not fired & ~avoid
        for i in ends:
            fired |= inc[i]
        assert all((marks & win[j]).bit_count() <= 2 for j in bits(fired & ~avoid))
        return path

    def answer(self, q, w, r, hint):
        if hint is not None:
            dx, dy, guide = hint
            p = q[0]+dx, q[1]+dy
            assert self.solve([O, q], [w, p], r, hint=guide) is not None
            return p
        for dist, lim in ((1, 20), (2, 30)):
            choices = sorted((self.xy[i] for i in self.near(q, dist)
                              if self.xy[i] not in (O, q, w)),
                             key=lambda p: (distance(p, q), distance(p, O), p))
            for p in choices:
                if self.solve([O, q], [w, p], r, lim) is not None:
                    return p
        raise AssertionError((q, w, r))


if __name__ == '__main__':
    hints = {}
    for row in Path(__file__).with_name('hints.txt').read_text().splitlines():
        i, x, y, dx, dy, code = row.split()
        key = int(i), (int(x), int(y))
        assert key not in hints
        hints[key] = int(dx), int(dy), [] if code == '-' else [int(c, 16) for c in code]
    print('Branch hints:', len(hints))
    counts, opening = Counter(), Counter()
    for i, (h, w, r) in enumerate(boards()):
        board = Board(h)
        assert board.solve([O], [w], r, 10000) is not None
        size = h[0]+h[1]+1, h[2]+h[3]+1 if h[2] != 21 else 'strip'
        opening[size] += 1
        for q in board.xy:
            if q in (O, w) or distance(O, q) > 12:
                continue
            p = board.answer(q, w, r, hints.pop((i, q), None))
            counts[size, distance(p, q)] += 1
    assert not hints
    for s in opening:
        print(s, 'openings:', opening[s], 'near replies by distance:',
              counts[s, 1], counts[s, 2])
    print('Total:', sum(opening.values()), 'openings,', sum(counts.values()), 'near replies.')

