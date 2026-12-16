"""Exact replay of the adaptive-potential fork (Python standard library)."""
from functools import lru_cache

# x+20*y; alternating Black/White, ending with Black's fork.
PATH = (
    105, 126,  67, 109,  65,  86, 228, 165,  45,  66,
    249, 248, 125, 230, 209, 266, 232, 289, 149, 152,
    169, 189, 211, 253, 207, 212, 168, 187, 148, 106,
    186, 312, 188, 150, 208, 128, 205, 206,  25, 167,
     85,
)
BOARD = set(range(400))
WINDOWS = {
    frozenset(x+i*a+20*(y+i*b) for i in range(7))
    for x in range(20) for y in range(20)
    for a,b in [(0,1),(1,0),(1,1),(1,-1)]
    if 0 <= x+6*a < 20 and 0 <= y+6*b < 20
}


def check(test):
    if not test:
        raise ValueError('invalid certificate')


def scores(legal, live, num, den):
    # alpha = num/den. Every score is multiplied by den^6.
    # live is a LIST: different physical windows can have the same residue.
    powers = [num**i * den**(6-i) for i in range(7)]
    p = {x: 0 for x in legal}
    shared = {x: {} for x in legal}
    for edge in live:
        z = powers[7-len(edge)]
        for x in edge:
            p[x] += z
            for y in edge:
                if x != y:
                    shared[x][y] = shared[x].get(y, 0) + z
    order = sorted(legal, key=p.get, reverse=True)
    risk = {}
    for x in legal:
        high = 0
        for y in order:
            if p[y] <= high:  # upper bound on every remaining candidate
                break
            if y != x:
                high = max(high, p[y] - shared[x].get(y, 0))
        risk[x] = high
    return p, risk


def continuous(legal, live, chosen):
    # For alpha in [lo/D,hi/D], p and risk are nonnegative and monotone.
    # Strict endpoint bounds therefore cover ENTIRE intervals, not samples.
    D = 100000

    @lru_cache(maxsize=128)
    def at(a):
        return scores(legal, live, a, D)

    def replay(lo, hi):
        p, m = at(lo)
        P, M = at(hi)
        if all(p[chosen] > P[x] and
               (p[chosen]-P[x])*D + (lo-D)*m[x] > (hi-D)*M[chosen]
               for x in legal - {chosen}):
            return 1
        mid = (lo+hi)//2
        check(lo < mid < hi)
        return replay(lo, mid) + replay(mid, hi)

    return replay(196000, 202000)


def main():
    check(len(WINDOWS) == 952 and len(PATH) == 41)
    black, white = set(), set()
    intervals = 0
    for turn in range(20):
        b, w = PATH[2*turn:2*turn+2]
        check(b in BOARD-black-white)
        black.add(b)
        live = [e-black for e in WINDOWS if not e & white]
        check(min(map(len, live)) >= 2)  # no earlier six-to-block
        legal = BOARD-black-white
        check(w in legal)
        p, m = scores(legal, live, 2, 1)
        check(all(p[w] > p[v] and m[w] <= m[v] for v in legal - {w}))
        intervals += continuous(legal, live, w)
        if turn == 19:
            check((w, p[w], m[w], p[85], m[85]) == (167,66,64,64,66))
            check(sorted(7-len(e) for e in live if w in e) == [1]*3+[2]*5+[3]*5)
            check(sorted(7-len(e) for e in live if 85 in e) == [5,5])
        white.add(w)
        check(not any(e <= white for e in WINDOWS))

    b = PATH[-1]
    check(b in BOARD-black-white)
    black.add(b)
    live = [e-black for e in WINDOWS if not e & white]
    check(all(live))
    check({next(iter(e)) for e in live if len(e)==1} == {5,145})
    check(all(any(e <= black | {z} and w not in e for e in WINDOWS
                  for z in {5,145}-{w}) for w in BOARD-black-white))
    print('20x20, 952 windows: 20 strict replies at alpha=2 and across [1.96,2.02]')
    print(f'{intervals} certified subintervals across all turns; B21=85 forks 5 and 145.')


if __name__ == '__main__':
    main()
