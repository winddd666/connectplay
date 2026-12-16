"""Straight-line obstruction and bounded-recourse positive extension."""
from pathlib import Path
from runpy import run_path
from collections import Counter
from itertools import product
G=run_path(str(Path(__file__).with_name('check.py')))
packets=G['packets']; matrix=G['load_matrix']; turn=G['turn']
bits=G['bits']; join=G['join']; profile=G['profile']; ray=G['ray']

def compose(a,b):
    # q is in row i iff some j in a[i] has q in b[j].
    classes={}
    for j,row in enumerate(b):classes[row]=classes.get(row,0)|(1<<j)
    values={}
    for row in set(a):
        r=0
        for out,members in classes.items():
            if row&members:r |= out
        values[row]=r
    return [values[r] for r in a]

def straight():
    A=packets(False); M=packets(True)
    n=len(A); full=(1<<n)-1
    H=matrix(A,M)
    safe=[full]*n
    for c in range(-2,3):
        left=[full]*n; right=[full]*n
        for y in range(-5,6):
            t=join(H[-9,-y],H[9,c-y],n)
            u=join(H[-9,c-y],H[9,-y],n)
            left=[a&b for a,b in zip(left,t)]
            right=[a&b for a,b in zip(right,u)]
        safe=[a&b for a,b in zip(safe,compose(left,right))]
    index={p:i for i,p in enumerate(A)}
    assert all(not row or not safe[index[turn(A[i],(0,-1,1))]]
               for i,row in enumerate(safe))
    return sum(bool(r) for r in safe),sum(r.bit_count() for r in safe)

# Sorted from top to bottom. dx = lower.x - upper.x.
def ordinary(dx,dy):
    if dy==9:
        if dx==-1:return '*'
        if dx in (-8,-5,-2):return 'c'
        if dx in (0,2,3,5,6,8):return 'a'
    return 'b'

def rules():
    table={
        'a':ray((1,1),'23 12 13 13 23 12 12'),
        'b':ray((1,1),'23 12 13 13 12 23 23'),
        'c':ray((1,1),'23 23 13 13 12 23 23'),
        'e':ray((1,1),'13 12 13 13 23 12 12')}
    for p in table.values():assert max(profile(p)[1].values())<=2
    def valid(t,u,x,y):
        n=profile(table[t])[1];m=profile(table[u])[1]
        return all(k+m.get((d,r-x,s+y),0)<=2 for (d,r,s),k in n.items())
    counts=Counter()
    for x,y in product(range(-12,13),range(9,13)):
        v=ordinary(x,y)
        if v=='*':allowed=('aa','ae','eb','bb','cb')
        else:allowed=[u+v for u in 'abc']
        for t,u in allowed:
            assert valid(t,u,x,y)
            counts[v]+=1
    return dict(counts),[len(set(table['b'][1])-set(table[z][1])) for z in 'abce']

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    assert straight()==(340,10346)
    labels,cost=rules()
    assert labels=={'a':18,'b':270,'c':9,'*':5}
    assert cost==[3,0,1,4]
    print('PASS: 340 one-way rows, 10,346 pairs; no two-way row.')
    print('PASS: 302 local joins; at most 2 old packets, 7 replacements.')
