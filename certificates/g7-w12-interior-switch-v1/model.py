"""Geometry and alert automaton. Symbols are 0, 1 and '.'; '?' is a wildcard."""
from collections import deque
from functools import lru_cache
from itertools import product

ALPHABET = '01.'
LINES = [''.join(s) for s in product(ALPHABET, repeat=4)]
NEAR = tuple('0110'[:i]+'.'+'0110'[i+1:] for i in range(4))
END_BRIDGE = '.1100110110011.'
ATOM = (*NEAR, END_BRIDGE)
OTHER = ('110011.110011', '110110011.11', '11.110011011')

def point(i, u):
    """Line i has its four central cells at x=i,...,i+3. u grows along x."""
    x = i + u - 4
    return (x, (i-4)//2 if not i%2 else x-(i+7)//2)

def r(p):
    return p[0]-2*p[1]

def vertical(x, letter):
    assert letter in '01'
    side = int(letter) ^ (x%2)
    return (x, (x-4-x%2)//2-side)

def mate(p):
    x,y=p
    assert 4 <= r(p) <= 7
    return x,y+(-1 if r(p)<6 else 1)

def line_windows(i):
    return tuple(frozenset(point(i,u) for u in range(k,k+7)) for k in range(6))

# K = 110 X 011 | OTHER; X = ??? | (? ATOM)* ?
# The alert language contains a substring 0 K (. K)* 0.
# State is the last three symbols plus the residual NFA commands.
ARCS = {
    'start': [('0','L')],
    'L': [('110','F'), *((s,'end') for s in OTHER)],
    'F': [('???011','end'), ('?011','end'), *(('?'+s,'M') for s in ATOM)],
    'M': [('?011','end'), *(('?'+s,'M') for s in ATOM)],
    'end': [('.','L'),('0','alarm')],
}

@lru_cache(None)
def advance(S,c):
    out=set()
    for text,q in [*ARCS['start'], *S]:
        if text[0] not in (c,'?'):
            continue
        if len(text)>1:
            out.add((text[1:],q))
        elif q=='alarm':
            return None
        else:
            out.update(ARCS[q])
    return frozenset(out)

def grammar():
    start=('...',frozenset())
    seen={start:0}
    todo=deque([start])
    transitions=[]
    while todo:
        suffix,S=todo.popleft()
        row=[]
        for c in ALPHABET:
            R=advance(S,c)
            if R is None:
                continue
            dest=(suffix[1:]+c,R)
            if dest not in seen:
                seen[dest]=len(seen)
                todo.append(dest)
            row.append((seen[dest],suffix+c))
        transitions.append(row)
    return transitions

def alert(w):
    S=frozenset()
    for c in w:
        S=advance(S,c)
        if S is None:
            return True
    return False

def occupied(word):
    B = {vertical(x,c) for x,c in enumerate(word) if c!='.'}
    return B, {mate(p) for p in B}

def bitpositions(m):
    while m:
        q = m & -m
        yield q.bit_length()-1
        m -= q

@lru_cache(None)
def contact(f):
    """Center-only input at i=0. No periodic identification."""
    B,W = occupied(f)
    b,w=[sum(1<<u for u in range(12) if point(0,u) in P) for P in (B,W)]
    assert b|w == sum(16<<j for j,c in enumerate(f) if c!='.')
    return b,w

@lru_cache(None)
def patterns(f):
    """Generate disjoint pair covers, keeping one witness per minimal support."""
    b,w=contact(f)
    live=tuple(127<<k for k in range(6) if not (127<<k)&w)
    found={}
    def visit(rest,used,pairs):
        if any(q&used==q for q in found):
            return
        if not rest:
            found[used]=pairs
            return
        first=rest[0]&~(b|used)
        for u in bitpositions(first):
            for v in bitpositions(first>>(u+1)):
                j=v+u+1
                pair=(1<<u)|(1<<j)
                visit(tuple(s for s in rest if pair&s!=pair),used|pair,pairs+((u,j),))
    visit(live,0,())
    minimal={}
    for m in sorted(found,key=lambda s:(s.bit_count(),s)):
        if all(q&m!=q for q in minimal):
            minimal[m]=found[m]
    return minimal

def write_input():
    G=grammar()
    print(len(G),len(LINES))
    for row in G:
        print(len(row),*(x for j,f in row for x in (j,LINES.index(f))))
    for f in LINES:
        p=patterns(f)
        print(f,len(p),*p)

if __name__=='__main__':
    write_input()
