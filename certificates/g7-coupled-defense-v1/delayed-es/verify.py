"""Pure-Python replay for G7 delayed static/ES switching barriers."""
from itertools import combinations, product
from math import comb
from collections import Counter
from pathlib import Path
import runpy

def check(condition):
    if not condition:
        raise ValueError('invalid inequality or certificate')


def es_block():
    # Charge 128*Phi. One rank-k duty may pay w distinct length-7 intervals.
    # Each payment consumes k^2 units of the line second moment.
    cap = 63
    largest = (cap - 1) // 3
    line = [{0: 0}] + [{} for _ in range(cap)]
    menus = []
    for r in range(2, largest + 1):
        if r <= 7:
            # Unbounded knapsack over duties of ranks <= r.
            for count in range(1, 9-r):
                price, moment = 2**(7-r), r*r*count
                for c in range(price, cap+1):
                    row = line[c]
                    for old, value in line[c-price].items():
                        key = old + count
                        row[key] = min(row.get(key, 10**9), value + moment)
        bound = 7*r + 2*sum((7-d)*(r-d) for d in range(1, min(r, 7)))
        high = 0
        for c, row in enumerate(line):
            w = max((w for w, v in row.items() if v <= bound), default=0)
            if w > high:
                menus.append((c, w, comb(r, 2)))
                high = w
    # Lines in distinct directions have no common unordered pair of cells.
    block = [{0: 0}] + [{} for _ in range(cap)]
    for cost, count, pairs in menus:
        for c in range(cost, cap+1):
            row = block[c]
            for old, value in block[c-cost].items():
                key = old + count
                row[key] = min(row.get(key, 10**9), value + pairs)
    equality = []
    for n in range(2, largest+1):
        q = min(v for row in block for w, v in row.items() if w > 3*n)
        check(q >= comb(n, 2))
        if q == comb(n, 2):
            equality.append(n)
            # If all active lines have <=3 cells: at most 3 rank-2/3
            # duties each paying at most 6 windows, not >3n for n>=6.
            check(n >= 6 and (cap//16)*6 <= 3*n)
            # Otherwise all n cells are collinear: each external cell
            # could be aligned with at most three on a given line.
            # Only one rank-2 duty is affordable. Sum of incident cells
            # in all paid windows is <=7n and >=3w-6.
            check(3*(3*n+1)-6 > 7*n)
    check(equality == [6, 9, 10, 11])
    print('ES block: W <= 3n; pair-budget equality exceptions', equality, 'excluded')


def strip(w, v, t, q, expected):
    # Translation-invariant incidence and pair weights, normalized in y.
    check(len(v)==len(q)==w and len(t)==w-6)
    single, pairs = Counter(), Counter()
    for dx, dy in [(0,1), (1,0), (1,1), (1,-1)]:
        a = t if dx else v
        for x, price in enumerate(a):
            cells = [(x+j*dx, j*dy) for j in range(7)]
            for u, _ in cells:
                single[u] += price
            for (u,y), (z,b) in combinations(cells,2):
                pairs[u,z,b-y] += price
    check(all(vv <= q[x]+q[z] for (x,z,_),vv in pairs.items()))
    total, loss = sum(v) + 3*sum(t), 6*sum(v) + 12*sum(t)
    gap = total - sum(q)
    gain = max(single[x]-q[x] for x in range(w))
    high = max(q)
    delta = gain-high
    check((gap, loss, delta) == expected)
    check(high <= gain and 2*gap <= delta)
    print(f'W{w} x L:  {delta}t >= {gap}L - {loss}  (switch to pairs)')


def square():
    raw = runpy.run_path(str(Path(__file__).with_name('dual20.py')))
    def rep(E):
        return min(tuple(sorted((19-x if a else x, 19-y if b else y)[::s] for x,y in E))
                   for a,b,s in product([0,1], [0,1], [-1,1]))
    cells = list(product(range(20), repeat=2))
    windows = [tuple((x+i*a,y+i*b) for i in range(7))
               for x,y in cells for a,b in [(0,1),(1,0),(1,1),(1,-1)]
               if 0<=x+6*a<20 and 0<=y+6*b<20]
    check(len(windows)==952)
    p0 = dict(zip(sorted(set(map(rep, windows))), raw['WINDOW'], strict=True))
    q0 = dict(zip(sorted({rep([c]) for c in cells}), raw['CELL'], strict=True))
    check(all(x>=0 for x in (*p0.values(),*q0.values())))
    p = {e:p0[rep(e)] for e in windows}
    q = {c:q0[rep([c])] for c in cells}
    single, pair = Counter(), Counter()
    for e, v in p.items():
        for c in e:
            single[c] += v
        for x,y in combinations(sorted(e), 2):
            pair[x,y] += v
    check(all(pair[x,y] <= q[x]+q[y] for x,y in combinations(cells,2)))
    gap = sum(p.values()) - sum(q.values())
    gain = max(single[c]-q[c] for c in cells)
    order = sorted(q.values(), reverse=True)
    margins = [gap + sum(order[:2*k:2]) - gain*k for k in range(11)]
    check(min(margins[:10]) > 0 and margins[10] <= 0)
    print('20x20: static switch impossible through round 9; margins', margins)


if __name__ == '__main__':
    es_block()
    strip(10, [0,0,1,1,1,1,1,1,0,0], [0,3,3,0], [0,0,3,3,3,3,3,3,0,0], (6,108,19))
    strip(12, [0,7,7,7,7,1,1,7,7,7,7,0], [21,21,0,0,21,21],
          [0,21,21,21,21,42,42,21,21,21,21,0], (58,1356,175))
    square()
