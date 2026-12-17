"""A period-four two-core obstruction. Never unwrap a window cellwise."""
import json
import lzma
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

SLOPES = (0,1,-1)


def conditions(phase):
    variables = [{}, {}, {}]
    clauses = []

    def var(tile, guard):
        V = variables[tile]
        if guard not in V:
            V[guard] = 1 + sum(map(len,variables))
        return V[guard]

    # A whole 4-cell column must be protected (or no subset of it is).
    for block, col in product((0,1), range(5)):
        clauses.append([var(block, sum(1 << (col+5*j) for j in range(4)))])
    # Only a subset of true seven windows is needed. A: x=0..4.
    # B: x=5..9. The right corridor C is x=10..12.
    for x,y,slope in product((-1,1,2,4,6), range(4), SLOPES):
        pieces = {}
        for j in range(7):
            a,b = x+j,y+slope*j
            if 0 <= a < 10:
                block = a//5
                q,r = divmod(b-phase*block, 4)
                key = (block,q)  # real tile first
                pieces[key] = pieces.get(key,0) | 1 << (a%5+5*r)
        clause = [var(block,m) for (block,q),m in pieces.items()
                  if m.bit_count() >= 2]
        if x == 6:
            # First corridor point is (10,y+4*slope), same residue as y.
            clause.append(var(2,3*y + SLOPES.index(slope)))
        assert clause
        clauses.append(clause)
    for V in variables[:2]:
        for g,h in combinations(V,2):
            if g & h == g:
                clauses.append([-V[g],V[h]])
            elif g & h == h:
                clauses.append([-V[h],V[g]])
    assert sum(map(len,variables)) == 94 and len(clauses) == 122
    return variables,clauses


def refute(clauses):
    # Branch only on positive disjunctions. If none remains, making every
    # unset variable false satisfies the remaining clauses.
    pairs = []
    for clause in clauses:
        a = sum(1 << i for i in set(clause) if i > 0)
        b = sum(1 << -i for i in set(clause) if i < 0)
        if not a & b:
            pairs.append((a,b))
    visited = 0

    def rec(C, yes, no):
        nonlocal visited
        visited += 1
        while True:
            keep = []
            changed = False
            for a,b in C:
                if a & yes or b & no:
                    continue
                a &= ~no
                b &= ~yes
                s = a | b
                if not s:
                    return True
                if s & (s-1):
                    keep.append((a,b))
                else:
                    yes |= a
                    no |= b
                    changed = True
            C = keep
            if not changed:
                break
        positives = [a for a,b in C if not b]
        if not positives:
            return False
        return all(rec(C,x,0) for x in bits(min(positives,key=int.bit_count)))

    assert rec(pairs,0,0)
    return visited


def bits(s):
    while s:
        yield s & -s
        s &= s-1


def minimal(masks):
    out = []
    for m in sorted(set(masks)):
        if not any(g & m == g for g in out):
            out.append(m)
    return tuple(out)


def corridor(groups, n, offset):
    assert 7 <= n <= 9 and 0 <= offset < 4
    # Width 3. Real y runs from offset to offset+n-1. No cyclic wrap.
    targets = []
    for y in range(n):
        for j,s in enumerate(SLOPES):
            if 3*((offset+y)%4)+j in groups and 0 <= y+2*s < n:
                targets.append(sum(1 << (k+3*(y+k*s)) for k in range(3)))
    for x,y in product(range(3),range(n-6)):
        targets.append(sum(1 << (x+3*(y+k)) for k in range(7)))
    return targets


def main():
    if not __debug__:
        raise SystemExit("assertions required")
    raw = lzma.decompress(Path(__file__).with_name('proof15.xz').read_bytes())
    header,moves = raw.split(b'\n',1)
    roots,patches = json.loads(header)
    assert len(roots) == 4
    regions = {tuple(g):(n,a) for g,n,a in patches}
    assert len(regions) == len(patches) == 10
    cursor = 0

    @lru_cache(None)
    def replay(F):
        nonlocal cursor
        assert F and all(m>0 for m in F)
        if any(m.bit_count() == 1 for m in F):
            return 1  # take the last cell
        x = 1 << moves[cursor]
        cursor += 1
        assert any(e & x for e in F)
        G = minimal(e & ~x for e in F)
        threats = [e for e in G if e.bit_count()==1]
        if len(threats) >= 2:
            return 2  # at least two distinct winning moves
        support = 0
        for e in G:
            support |= e
        # With one threat White must occupy that unique point. Otherwise
        # try EVERY point of the residual union. Outside responses, including
        # a pass, are weaker than granting White any of these points.
        return 1 + max(replay(minimal(e for e in G if not e & y))
                       for y in threats or bits(support))

    for phase, cores in enumerate(roots):
        V,clauses = conditions(phase)
        depth = 0
        for tile, masks in cores:
            assert tile in (0,1,2) and masks and len(set(masks)) == len(masks)
            clauses.append([-V[tile][m] for m in masks])
            if tile == 2:
                masks = corridor(masks, *regions[tuple(masks)])
            depth = max(depth, replay(minimal(masks)))
        calls = refute(clauses)
        print('phase',phase,'forbidden families',len(cores),
              'local attack depth <=',depth,'Boolean branches',calls)
    assert cursor == len(moves) == 15512
    print('distinct attack nodes',cursor)


if __name__ == '__main__':
    main()
