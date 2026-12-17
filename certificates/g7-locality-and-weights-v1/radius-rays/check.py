"""No layer uniformity: physical perpendicular forks, R3, and the 13-ray count.
Run python3 -B check.py. No dependencies. All complex coordinates are small integers.
"""
from itertools import product
from collections import defaultdict
from functools import lru_cache

if not __debug__:
    raise RuntimeError("Assertions must be enabled")
O,W,N,E,S = 0,-1,1j,1,-1j
cross = frozenset([O,W,N,E,S])
hard = dict(A={W,N}, B={S,E}, C={N,E}, D={W,S})
alphabet = "ABCD"
p,g = 3-1j,5-5j
a,b,c = 2*p-g,3*p-g,5*p-2*g
assert (a,b,c)==(1+3j,4+2j,5+5j)


def line(x,k):
    return {x+W+t*(1+1j) for t in range(k,k+7)}


def cw(window):
    return {-1j*x for x in window}


def partition(window):
    groups = defaultdict(set)
    for q in window:
        u, = [d for d in cross if ((q-d).real-2*(q-d).imag)%5==0]
        groups[q-u].add(u)
    return groups


@lru_cache(None)
def charge(col,goal,hole):
    duties = ({W,O,E},{S,O,N},hard[col])
    def play(black,white):
        if goal-black==hole:
            return True
        for x in cross-black-white-hole:
            t=black|{x}
            for guard in duties:
                q=guard-t
                if len(q)==1 and not guard&white and not q&goal:
                    if play(t,white|q):
                        return True
        return False
    return play(set(),set())


def fork(A,B,exclude=None):
    U,V = partition(A),partition(B)
    I,J = [{k for k,v in d.items() if len(v)==2} for d in (U,V)]
    assert len(I)==len(J)==2 and len(I&J)==1
    for k in set(U)|set(V):
        x,y=U[k],V[k]
        assert max(len(x),len(y))<=2
        cells=frozenset(x|y)
        holes=[frozenset({q}) for q in cells] if k in I|J else [frozenset()]
        colors=[h for h in hard if hard[h] not in (x,y) and exclude!=(k,h)]
        assert colors
        for h in colors:
            assert any(len(v&x)==len(x)//2 and len(v&y)==len(y)//2
                       and charge(h,cells,v) for v in holes)


def geometry():
    # The seven is oriented in the increasing x direction on both diagonals.
    for k,pair in [(-2,(0,a)),(-1,(0,a)),(1,(a,c))]:
        w=line(0,k)
        z=partition(w)
        assert z[pair[0]]==hard['B' if k==1 else 'A']
        assert z[pair[1]]==hard['A' if k==1 else 'B']
        assert cw(w)=={N+i*(1-1j) for i in range(k,k+7)}
    fork(line(0,1),line(0,-2),(0,'D'))
    fork(line(0,1),line(c,-1),(c+a,'C'))
    assert {u:next(v for v in hard if hard[v]==cw(hard[u]))for u in hard}==dict(A='C',B='D',C='B',D='A')
    # All four contacts at both ends of each kind of SE exposure.
    for offset,ends in ((-2,(0,p)),(1,(p,g))):
        w=cw(line(0,offset))
        for x in ends:
            for y,k in ((x,-2),(x-a,-2),(x-a,1),(x-c,1)):
                fork(w,line(y,k))
    w=line(0,1)
    for x,v in partition(w).items():
        choices,hole={a:('AC',{S}),c:('BD',{N})}.get(x,(alphabet,set()))
        for h in choices:
            assert charge(h,frozenset(v),frozenset(hole))
    assert max(abs((c+N-a-S).real),abs((c+N-a-S).imag))==4
    print('18 geometric forks and forbidden R3 long payment verified')


def positions():
    # A point X has coordinates i*p+t*b. Check all index shifts in the proof.
    assert abs(p.real*b.imag-b.real*p.imag)==10
    assert all((v.real-2*v.imag)%5==0 for v in (p,b))
    for z,i,t in [(a,-1,1),(b,0,1),(c,-1,2),(g,3,-1),(p-g,-2,1)]:
        assert z==i*p+t*b
    for h in product('+-',repeat=13):
        word=''.join(h)
        assert '+-' in word[:11] or '++++++' in word[:11] or '------' in word[:11]
    # Same-slope constraints and exposed NE neighbors on an active site.
    for x,y,z in product(alphabet,repeat=3):
        if (x in 'AC') != (y in 'AC'):
            continue
        if x in 'CD' and x in 'AC':
            assert y!='B'
        if x in 'CD' and x in 'BD':
            assert y!='A'
        if x in 'CD':
            assert not ((x=='A' or y=='B') and (x=='B' or z=='A')
                        and (x in 'AC')==(z in 'AC'))
    print('ray offsets and all 8192 sign rows verified')


def attainment():
    # B,D alternation. Reconstruct startup rows, rotated from A templates.
    spare=defaultdict(set)
    for color,turns,menu in [('B',2,'WNOES NWOSE SNOWE EWONS OWSNE'),
                             ('D',3,'WNOES NWOSE SWONE ENOWS OWSNE')]:
        moves=set()
        for row in menu.split():
            x,y,u,v,w=[globals()[t]*(-1j)**turns for t in row]
            moves.add(x)
            assert {x,y,u,v,w}==cross
            for d in ({W,O,E},{S,O,N},hard[color]):
                assert y in d or {u,v}<=d
            for h in ('A','B'):
                if hard[color]!=hard[h] and y not in hard[h]:
                    assert w in hard[h]
                    spare[color,h].add(w)
        assert moves==cross
    assert spare=={('B','A'):{W,N},('D','A'):{N},('D','B'):{E}}
    for u in range(5):
        for d,pattern in ((1,{W,O,E}),(1j,{S,O,N}),(1-1j,{W,S})):
            assert pattern in partition({u+d*j for j in range(7)}).values()
        if u!=1:
            assert any({z+r for z,h in ((o,'A'),(o+a,'B'))for r in hard[h]}<=line(0,u)
                       for o in (0,c))
    assert {N,a+E,c+W,c+N}<=line(0,1)
    for z,t in ((N,a+E),(a+E,c+W),(a+E,c+N)):
        assert max(abs((z-t).real),abs((z-t).imag))<=3
    print('B/D alternation: physical whole-line equality at radius three')


if __name__=='__main__':
    geometry()
    positions()
    attainment()
