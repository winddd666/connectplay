"""Replay arbitrary first, second and third Black moves on the open W11 strip."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import lzma
from pathlib import Path
import struct

if not __debug__:
    raise SystemExit('Enable assertions')
N = 572
inc = [0]*N
ball = [0]*N
edges = []
# Limit, initial priority boost for active windows, prefer last on ties.
MODES = ((35, 0, 0), (60, 1, 1), (120, 2, 0), (300, 0, 0),
         (1000, 1, 1), (5000, 3, 1), (15000, 0, 0),
         (100000, 0, 1), (500000, 0, 0))
LITERAL = 'b4f5cceeac88f6dc4bbdca97df36bb701a2150be48dc984d4ac3e97dfd14100b'


def bits(m):
    while m:
        low = m & -m
        yield low.bit_length()-1
        m ^= low


def index(x, y):
    assert 0 <= x < 11 and -20 <= y <= 31
    return x + 11*(20+y)


def pos(i):
    return i % 11, i//11-20


def dist(i, j):
    return max(abs(i%11-j%11), abs(i//11-j//11))


for i in range(N):
    ball[i] = sum(1 << j for j in range(N) if dist(i, j) <= 3)
    x, y = pos(i)
    for u, v in ((1, 0), (0, 1), (1, 1), (-1, 1)):
        if 0 <= x+6*u < 11 and y+6*v <= 31:
            cells = [index(x+k*u, y+k*v) for k in range(7)]
            for j in cells:
                inc[j] |= 1 << len(edges)
            edges.append(sum(1 << j for j in cells))
assert len(edges) == len(set(edges)) == 1226


def check(black, white, pairs):
    """Accept only a physical matching and, if needed, disjoint marks."""
    assert len(white) == len(black)
    assert len(set(black+white)) == 2*len(black)
    assert all(0 < dist(i, j) <= 3 for i, j in zip(black, white))
    hot = blocked = eligible = seen = 0
    for i in black:
        hot |= inc[i]
        eligible |= ball[i]
        seen |= 1 << i
    for i in white:
        blocked |= inc[i]
        seen |= 1 << i
    one = two = three = 0
    for i, j in pairs:
        mask = (1 << i) | (1 << j)
        assert i != j and not mask & (seen | ~eligible)
        seen |= mask
        blocked |= inc[i] & inc[j]
        touch = inc[i] | inc[j]
        three |= two & touch
        two |= one & touch
        one |= touch
    assert not hot & ~blocked
    # In windows with no whole pair, pair-touch counts are endpoint counts.
    bad = three & ~blocked
    if not bad:
        return 0
    assert len(black) >= 2
    free = eligible & ~seen
    short = [edges[j] & free for j in bits(bad)]
    common = free
    for e in short:
        common &= e
    if common.bit_count() >= 2:
        return 1
    for i, j in combinations(bits(short[0]), 2):
        pair = (1 << i) | (1 << j)
        remaining = free & ~pair
        for e in short:
            if pair & ~e:
                remaining &= e
        if remaining.bit_count() >= 2:
            return 2
    raise AssertionError('no valid deferral')


def recover(black, white, mode):
    """Untrusted witness decoder. Nothing about negative results is inferred."""
    limit, bias, last = MODES[mode]
    allow = len(black) >= 2
    hot = paid = free = 0
    for i in black:
        hot |= inc[i]
        free |= ball[i]
    for i in white:
        paid |= inc[i]
    for i in black+white:
        free &= ~(1 << i)
    nodes = 0
    out = []

    def dfs(f, due, one, two, settled, s, g):
        nonlocal nodes
        nodes += 1
        if nodes > limit:
            return False
        if not due:
            return True

        # Unassigned dormant groups start with the full free domain f.
        best, priority = 99, 0
        for j in bits(due):
            e = edges[j]
            n = (e & f).bit_count()
            active = (hot >> j) & 1
            if n < 2 and (active or not allow or
                          ((e & s).bit_count() < 2 and (e & g).bit_count() < 2)):
                return False
            rank = n-bias*active
            if rank < best or (rank == best and (last or active > priority)):
                k, best, priority = j, rank, active

        e = edges[k]
        if not priority and allow:
            flag = 1 << k
            if (e & s).bit_count() >= 2 and (g == f or ((e & s) | g).bit_count() >= 4):
                if dfs(f, due ^ flag, one, two, settled | flag, e & s, g):
                    return True
            if s != f and (e & g).bit_count() >= 2 and ((e & g) | s).bit_count() >= 4:
                if dfs(f, due ^ flag, one, two, settled | flag, s, e & g):
                    return True

        moves = []
        for i, j in combinations(bits(f & e), 2):
            a, b = inc[i], inc[j]
            shared = a & b
            load = (a | b) & ~(settled | shared)
            score = (5*(load & two).bit_count() + (load & one).bit_count()
                     - 100*(shared & due).bit_count())
            moves.append((score, i, j))
        moves.sort()
        for _, i, j in moves:
            if nodes > limit:
                return False
            pair = (1 << i) | (1 << j)
            u, v = s & ~pair, g & ~pair
            if s != f and u.bit_count() < 2:
                continue
            if g != f and (v.bit_count() < 2 or (u | v).bit_count() < 4):
                continue
            now = settled | (inc[i] & inc[j])
            touch = inc[i] | inc[j]
            if dfs(f ^ pair, (due | (two & touch)) & ~now,
                   one | touch, two | (one & touch), now, u, v):
                out.append((i, j))
                return True
        return False

    assert dfs(free, hot & ~paid, 0, 0, paid, free, free), (black, white, mode)
    return out


def main():
    data = iter(lzma.decompress(Path(__file__).with_name('hints.xz').read_bytes()))
    digest = sha256()
    marks, distances, earlier = Counter(), Counter(), Counter()

    def step(black, old):
        z = next(data)
        if z < 245:
            mode, offset = divmod(z, 49)
        else:
            mode, offset = z-245, next(data)
        assert 0 <= mode <= len(MODES) and 0 <= offset < 49
        x, y = pos(black[-1])
        reply = index(x+offset%7-3, y+offset//7-3)
        white = old+[reply]
        if mode == len(MODES):
            count = next(data)
            raw = bytes(next(data) for _ in range(4*count))
            pairs = list(struct.iter_unpack('<HH', raw))
        else:
            pairs = recover(black, white, mode)
        debt = check(black, white, pairs)
        digest.update(struct.pack('<HB'+'HH'*len(pairs), reply, len(pairs),
                                  *(v for pair in pairs for v in pair)))
        if len(black) == 3:
            marks[debt] += 1
            distances[dist(reply, black[-1])] += 1
        elif len(black) == 2:
            earlier[debt] += 1
        return reply

    for column in range(6):
        origin = index(column, 0)
        assert step([origin], []) == index(column+1, 1)
        before = sum(marks.values())
        for sign in (1, -1):
            w = index(column+1, sign)
            # Orient q to nonnegative height, using + when its height is zero.
            for y in range(int(sign == -1), 23):
                for x in range(11):
                    q = index(x, y)
                    if q in (origin, w):
                        continue
                    v = step([origin, q], [w])
                    if y >= 12:
                        assert v == index(x+1 if x <= 5 else x-1, y+sign)
                    low, high = (-11, y+11) if y <= 11 else (y-11, 11)
                    for t in range(index(0, low), index(10, high)+1):
                        if t not in (origin, w, q, v):
                            step([origin, q, t], [w, v])
        leaves = sum(marks.values())-before
        assert leaves == 94410
        print('Opening column', column, ':', leaves, 'connected cases', flush=True)
    assert next(data, None) is None

    assert digest.hexdigest() == LITERAL
    assert earlier == {0: 2545, 1: 292, 2: 121}
    assert marks == {0: 148945, 1: 163438, 2: 254077}
    assert distances == {1: 555932, 2: 9134, 3: 1394}
    print('Second:', dict(earlier))
    print('Dormant pairs:', dict(sorted(marks.items())))
    print('White 3 distances:', dict(sorted(distances.items())))
    print('PASS', digest.hexdigest())


if __name__ == '__main__':
    main()
