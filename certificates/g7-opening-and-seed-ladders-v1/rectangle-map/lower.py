"""Obstructions with no White range restriction. Standard library only."""
from itertools import combinations
from upper import Board, O, bits

assert __debug__


def feasible(board, black, first, radius, extra, adjacent=False, exclude=()):
    """The fixed first White can be off-board. Allow one more iff extra."""
    idx, win, inc = board.id, board.win, board.inc
    blocked = sum(1 << idx[p] for p in black)
    paid = 0
    if first is not None:
        assert first not in black
        blocked |= 1 << idx[first]
        paid |= inc[idx[first]]
    free = need = 0
    for b in black:
        free |= sum(1 << i for i in board.near(b, radius))
        need |= inc[idx[b]]
    # The last bit represents a White outside the box (or no extra White).
    dummy = 1 << len(idx)
    domain = ((dummy-1) & ~blocked) | dummy if extra else dummy
    if adjacent:
        assert extra
        domain &= sum(1 << i for i in board.near(black[-1], 1))
        assert domain
    for p in exclude:
        domain &= ~(1 << idx[p])
    free &= ~blocked
    counts = [sum(1 << j for j, e in enumerate(win) if (e & free).bit_count() & digit)
              for digit in (1, 2, 4)]
    nodes = 0

    def rec(f, due, one, two, paid, choices, u, v, w):
        nonlocal nodes
        nodes += 1
        if not due:
            return True
        # With fewer than two endpoints left, White is mandatory.
        if due & ~(v | w):
            for j in bits(due & ~(v | w)):
                choices &= win[j]
                if not choices:
                    return False
        group = due
        for digit in (w, v, u):
            if group & ~digit:
                group &= ~digit
        obligation = (group & -group).bit_length()-1
        e = win[obligation]
        if choices & e:
            tag = 1 << obligation
            if rec(f, due ^ tag, one, two, paid | tag, choices & e, u, v, w):
                return True
        rest = choices & ~e
        if rest:
            for a, b in combinations(bits(f & e), 2):
                touch = inc[a] | inc[b]
                guard = paid | (inc[a] & inc[b])
                # Subtract one at each affected window, twice if both hit it.
                i, j = inc[a], inc[b]
                x, y, z = u ^ i, v ^ (i & ~u), w ^ (i & ~u & ~v)
                if rec(f ^ (1 << a) ^ (1 << b), (due | (two & touch)) & ~guard,
                       one | touch, two | (one & touch), guard, rest,
                       x ^ j, y ^ (j & ~x), z ^ (j & ~x & ~y)):
                    return True
        return False

    return rec(free, need & ~paid, 0, 0, paid, domain, *counts), nodes


def obstruction(h, radius):
    l, r, b, t = h
    board = Board(h)
    replies = [p for p in board.xy if p != O and (l != r or p[0] >= 0)
               and (b != t or p[1] >= 0)] + [None]
    active = nodes = 0
    for p in replies:
        # First-round screening is needed only for two of the R=2 boxes.
        if radius == 2 and l+r != 6:
            possible, n = feasible(board, [O], p, radius, False)
            nodes += n
            if not possible:
                continue
        active += 1
        if radius == 2:
            q = (-2, 0) if p == (-1, 0) else (-1, 0)
        else:
            q = (-1, 0) if p in ((1, 0), (2, 1)) else (1, 0)
        assert p != q and O != q
        possible, n = feasible(board, [O, q], p, radius, True)
        assert not possible, (h, p, q)
        nodes += n
    print(h, 'R=', radius, 'first replies:', len(replies), 'tested at round 2:', active,
          'nodes:', nodes)


if __name__ == '__main__':
    obstruction((2, 4, 6, 6), 2)
    obstruction((2, 6, 5, 6), 2)
    obstruction((5, 5, 5, 5), 2)
    obstruction((4, 7, 6, 6), 3)
