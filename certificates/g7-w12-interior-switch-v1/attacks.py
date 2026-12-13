"""Check the four alarm components as real-coordinate Maker/Breaker attacks."""
from itertools import product
from model import (NEAR, END_BRIDGE, OTHER, ALPHABET, point, vertical,
                   mate, r, line_windows, alert)

# Each role specifies a line start, the relay, and the two window starts.
# A role is a threat: after its relay, the two actual sevens have different
# last holes. Its support comprises that relay and those two remaining holes.
def F8(i): return i,9,3,4
def F9(i): return i,8,3,4
def F3(i): return i,2,1,2
def F2(i): return i,3,1,2

# (entry, exit, physical-column span, local word with shared right endpoint
# omitted, Black actions and their roles, role completed at the exit).
# 'L' entry: u4 already Black; 'C' entry: u3 already Black.
# Exit L: append a '.' handed off as 0, or a terminal literal '0'.
# Exit C: last move gives u3 of the next line.
def tiles():
    yield 'L','C','0110?', [((0,8),F8(0))],None
    for n in NEAR:
        yield 'C','C',n+'?', [((0,8),(0,4+n.index('.'),2,3))],None
    yield 'C','C',END_BRIDGE+'?', [
        ((4,9),F9(4)), ((7,2),F2(7)),
        ((0,11),(0,8,3,5)), ((11,8),(11,3,0,2))],None
    yield 'C','L','011',[],F3(0)
    yield 'L','L','0110???011', [((0,9),F9(0))],F2(7)
    yield 'L','L','0'+OTHER[0], [
        ((0,9),F9(0)),((7,4),F2(7)),((4,9),F9(4))],F2(11)
    yield 'L','L','0'+OTHER[1], [
        ((0,9),F9(0)),((3,9),F9(3)),((7,7),F2(7))],F2(10)
    yield 'L','L','0'+OTHER[2], [
        ((7,2),F2(7)),((0,7),F9(0)),((3,9),F9(3))],F2(10)

def role_check(i,relay,s,t,B,W):
    e1,e2=(line_windows(i)[k] for k in (s,t))
    m=point(i,relay)
    assert m in (e1&e2)-B-W and not W&(e1|e2)
    v,=e1-B-{m}
    w,=e2-B-{m}
    assert v!=w and not {v,w}&B
    support={m,v,w}
    assert not support&(B|W)
    assert {(x,y) for x,y in support if 4<=x-2*y<=7} <= {point(i,u) for u in range(4,8)}
    # Validate all branches after White misses this support. Upon White's
    # next reply, at least one untouched end wins immediately.
    for q in [None,v,w]:
        assert any(j!=q and e<=B|{m,j} for j,e in ((v,e1),(w,e2)))
    return support,e1|e2

def local(tile,a,terminal,fill):
    entry,exit,text,actions,last=tile
    d=len(text)
    it=iter(fill)
    w=''.join(next(it) if z=='?' else z for z in text)
    if exit=='L':
        w+='0' if terminal else '.'
    assert not (exit=='C' and terminal)
    if entry=='L':
        assert w[0]=='0'  # May instead have been supplied at the prior exit.
    B={vertical(a+j,c) for j,c in enumerate(w) if c!='.'}
    W={mate(p) for p in B}
    # The White mate of a supplied 0 need not actually exist: requiring
    # the attack to avoid it is stronger and harmless.
    if entry=='C':
        B.add(point(a,3))
    assert point(a,4 if entry=='L' else 3) in B
    S=set(); Moves=set(); Used=set()
    def add_role(role):
        i,p,s,t=role
        assert 0<=i<=d-3
        Z,U=role_check(a+i,p,s,t,B,W)
        assert not Z&S
        S.update(Z);Used.update(U)
    def put(q):
        assert q not in B|W|S and a<=q[0]<=a+d
        if 4<=r(q)<=7:
            assert w[q[0]-a]=='.'
        Moves.add(q);B.add(q)
    for (i,u),role in actions:
        put(point(a+i,u));add_role(role)
    if last is not None:
        if not terminal:
            put(point(a+d,4))
        add_role(last)
    if exit=='C':
        assert point(a+d,3) in Moves
    elif not terminal:
        assert point(a+d,4) in Moves
    assert not S&(B|W|Moves)
    assert Moves<=Used
    # The only non-exterior support positions are literal dotted holes.
    for q in S:
        if 4<=r(q)<=7:
            assert w[q[0]-a]=='.' and a<=q[0]<a+d
    assert all(a-4<=q[0]<=a+d+4 for q in Used)
    return S,Moves,Used

T=tuple(tiles())
def check_roles():
    checks=0
    for i,tile in enumerate(T):
        for a in (0,1):
            for end in ([True,False] if tile[1]=='L' else [False]):
                for fill in product(ALPHABET,repeat=tile[2].count('?')):
                    local(tile,a,end,fill);checks+=1
    return checks

def check_joins():
    # A path with >=5 tiles has the first and last line starts at least
    # 3*(5-1)=12 apart. Their x-ranges cannot meet.
    calls=0
    def rec(q,a,path):
        nonlocal calls
        if len(path)==4:return
        for tile in T:
            if tile[0]!=q:continue
            S,M,U=local(tile,a,False,'.'*tile[2].count('?'))
            for Z,N,V in path:
                assert not S&Z and not S&N and not M&Z and not M&N
                # Windows can share Black cells but never a future
                # threat slot. Such sharing does not create White gifts.
                assert not S&V and not U&Z
            calls+=1
            rec(tile[1],a+len(tile[2]),path+[(S,M,U)])
    for q,a in product('LC',(0,1)):
        rec(q,a,[])
    return calls

def direct_checks():
    F='0110'
    tests=['0'+s+'0' for s in OTHER]
    for x in ['?', '???', *('?'+n+'?' for n in (*NEAR,END_BRIDGE))]:
        tests.append((F+x+F).replace('?','.'))
    for word in tests:
        assert alert(word)
    for v,w in product(tests,repeat=2):
        assert alert(v[:-1]+'.'+w[1:])
    return len(tests),len(tests)**2

if __name__=='__main__':
    if not __debug__:raise SystemExit('run without -O')
    print('local=',check_roles(),'joins=',check_joins(),'grammar=',direct_checks())
