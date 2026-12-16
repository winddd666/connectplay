"""Three nested, overlapping physical sevens require three complementary bits."""
from functools import lru_cache
from itertools import combinations, permutations, product

if not __debug__:
    raise RuntimeError("Run without -O")

# Real coordinates on the x axis; the three extra
# private vertical pairs can be charged on the three shared spacer cells.
LEFT, RIGHT = (2, 1, 0, -1, -2), (6, 7, 8, 9, 10)
H = (("23", "124", "034"), ("23", "134"))
SPACERS = {3, 4, 5}


def geometry():
    for coords, side in zip((LEFT, RIGHT), H):
        for word in side:
            xs = [coords[int(c)] for c in word]
            assert len(set(xs)) == len(xs) and max(xs) - min(xs) <= 6
    assert len(set(LEFT) | set(RIGHT) | SPACERS) == 13
    for i in range(3):
        win = set(range(2-i, 9-i))
        assert win == set(LEFT[:i+1]) | SPACERS | set(RIGHT[:3-i])


def minimal(words):
    # Keep only the antichain of inclusion-minimal goals.
    return tuple(sorted(e for e in set(words)
                        if not any(u != e and u & e == u for u in words)))


def solve(n):
    # Backward induction over the residual target antichain.
    vertices = range(5+n)
    @lru_cache(None)
    def white(board):
        if not board:
            return True
        if any(e.bit_count() <= 1 for e in board):
            return False
        active = [1 << j for j in vertices if any((1 << j) & e for e in board)]
        for b in active:
            if not any(white(minimal([e & ~b for e in board if not e & w]))
                       for w in active if w != b):
                return False
        return True

    def local(s, gates):
        goals = [sum(1 << int(c) for c in word) for word in H[s]]
        for i, f in enumerate(gates, start=1):
            goals += [(1 << i) - 1 | m << 5 for m in f]
        return white(minimal(goals))
    return local


def gates(n):
    # Each eligible gate is the complete set of winning Black masks.
    universe = tuple(range(1 << n))
    upsets = []
    for k in range(len(universe)+1):
        for c in combinations(universe, k):
            f = frozenset(c)
            if all((a | (1 << i)) in f for a in f for i in range(n)):
                upsets.append(f)
    full = (1 << n)-1
    for f, g, h in product(upsets, repeat=3):
        if f <= g <= h:
            left = (f, g, h)
            right = tuple(frozenset(a for a in universe if full ^ a not in u)
                          for u in reversed(left))
            yield tuple(minimal(u) for u in left), tuple(minimal(u) for u in right)


def canonical(n, chain):
    def rename(x, perm):
        return sum(1 << v for i, v in enumerate(perm) if x & (1 << i))
    return min(tuple(tuple(sorted(rename(x, p) for x in f)) for f in chain)
               for p in permutations(range(n)))


def run():
    geometry()
    for n in range(4):
        local = solve(n)
        seen, good = set(), set()
        total = both = 0
        for L, R in gates(n):
            K = canonical(n, L)
            total += 1
            seen.add(K)
            if local(0, L) and local(1, R):
                both += 1
                good.add(K)
                for i in range(3):
                    assert all(any(u & mask == u for u in L[i]) or
                               any(v & mask == 0 for v in R[2-i])
                               for mask in range(1 << n))
        print("bits", n, "labelled", total, "both", both,
              "orbits", len(seen), "successful", len(good))
        assert (total, both, len(seen), len(good)) == [
            (4, 0, 4, 0), (10, 0, 10, 0), (50, 0, 35, 0), (887, 18, 247, 3)][n]
        if n == 3:
            x, y, z = 1, 2, 4
            left = ((x | y,), (x | y, x | z), (x,))
            right = ((x,), (x, y | z), (x, y))
            assert (left, right) in gates(n)
            assert local(0, left) and local(1, right)
            print("successful left gates up to permutations:", sorted(good))


if __name__ == "__main__":
    run()

