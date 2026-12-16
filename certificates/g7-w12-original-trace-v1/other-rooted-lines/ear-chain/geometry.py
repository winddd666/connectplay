"""Construct explicit reachable positions and replay every window in the base cases."""
from itertools import product
from rules import goals, deadline

# Row order increasing y, columns increasing r=x−2y.
# b,w=occupied; .=live; _=one idle empty site.
SQUARE="""
wwwbwbwwwwbwwwbwwwwbwbwb
_wwbwwbbwwbwwwwbwbwbbwbw
wbwwwwwwbbbwbwwbwbbwbwbw
wwbwwwwwbwbwwbbbbwbwwbwb
bwwwwwwbwbb.wbwbbbwbwbbw
wbwwbb.b.b.wwb.wbwwwwwwb
bbwbw.w.bbbb..wbwbwwwbww
bbbb...bww.b...bbbwwwbbw
bbwwb.wwbwwbw.wbwbwbwbbb
bbbb...wwbbb...bbbwwbwbw
wbbbw.wwbbwbw.wbwbbbbbwb
bbbb...wwwwb...bbbwbbbwb
bbwbw.wbwbbbb.wbwbwwwwbb
bbbb...wwwwb...bbbbwwwbw
bbbbw.wbwwwbb.wbwbwwbwww
bbbb...wwwwb...bbbwbwwwb
bbwbw.bbwwbbw.wbwbwwbbwb
bbbb...bwwwb...bbbbwwbbb
wbbbw.wwbwbbb.wbbwwwbbww
bbbb...wwwbb...bbbbwbwww
wbwbw.wwwwwbb.wbwbwbwbbb
bbbb...wwbww.wbwwwbwbbbw
wbwbbbwwb.wbbwwwwwwbwwbw
bwbb.wbbbbwwbbbwwbbbwwbw
wbw.wwbbbwwbwwwwwwbwwbwb
bbbbwbbwbwbwwbbwbbwbwwbw
wbwwwbwwwbbwwwwwbbwbbbwb
bwwbwwbbbwbwbwwwwwwbbbbw
""".strip().splitlines()
STRIP="""
wwwwwbwbbbbw
wwwwwbbwbbbw
wwwwbbwwbbwb
wwwwbbwb.bw.
wbb.b..b...b
ww.wbwbbwbbb
b...w.ww...b
ww.wbwwbw.bb
b...wwwb...b
bw.bwwwbw.bb
b...bwbb...b
bw.wwwwww.bb
b....bbb.bwb
bwwwbwbbwbb_
""".strip().splitlines()

def bg(r):
    if -3<=r<=20:return 'wbbw'[(r+3)%4]
    i=-4-r if r<-3 else r-21
    return 'wwwbbb'[i] if i<6 else 'wbbw'[(i-6)%4]

def physical(z):
    r,y=z
    return (r+2*y,y)

def core(m,square):
    h=2*m
    if square:
        assert m>=6
        rows=SQUARE[:13]+SQUARE[13:15]*(m-6)+SQUARE[15:]
        assert all(len(line)==24 for line in rows)
        return {(r-3,y-7):c for y,line in enumerate(rows)for r,c in enumerate(line)}
    assert m>=2
    rows=STRIP[:8]+STRIP[8:10]*(m-2)+STRIP[10:]
    assert all(len(line)==12 for line in rows)
    return {(r,y-6):c for y,line in enumerate(rows)for r,c in enumerate(line)}

def board(m,mode):
    D=core(m,mode=='square')
    h=2*m
    if mode=='square':
        return {(x-2*y,y):D.get((x-2*y,y),bg(x-2*y))
                for x,y in product(range(-23,4*m+39),range(-7,4*m+55))}
    if mode=='t':
        masks={y:z for y,z in zip([*range(-11,-6),*range(h+2,h+7)],
                (0,0x400,0x800,0x830,0xd2c,0x37,0x27,0x37,0x7,0x3))}
        for t,r in product(range(-6,h+7),range(12)):
            y=t-r//2
            if (r,y)not in D:D[r,y]='w'if masks[y]>>r&1 else'b'
        assert len(D)==12*(h+13)
    else:assert mode=='y'
    return D

def labels(m,square):
    # x, u, x in directed order. Both stems run upwards, the right one
    # is then read backwards. Two ears use fresh sites at the bottom.
    h=2*m
    left=[((8,-3),(5,-2),(2,-1)),((2,-1),(3,-2),(1,0))]
    if square:
        right=[((4,-1),(9,-1),(10,-1)),((10,-1),(11,-2),(9,0))]
        z=((7,-2),(7,0));s=9
        top=[((1,h),(2,h),(3,h)),((3,h),(1,h+2),(0,h+3)),((0,h+3),(6,h+1),(9,h))]
    else:
        right=[((5,0),(9,-2),(11,-3)),((11,-3),(10,-2),(8,0))]
        z=((6,-2),(8,-2));s=8
        top=[((1,h),(2,h),(3,h)),((3,h),(4,h),(8,h))]
    for y in range(0,h,2):
        for path,r in ((left,1),(right,s)):
            path.extend((((r,y),(r+1,y),(r+2,y)),
                         ((r+2,y),(r+1,y+1),(r,y+2))))
    path=left+top+[p[::-1]for p in reversed(right)]
    n=len(path)
    assert n==4*m+6+int(square)
    assert all(a[2]==b[0]for a,b in zip(path,path[1:]))
    X=[v[0]for v in path]+[path[-1][-1]]
    U=[None]+[v[1]for v in path]
    assert len(set(X+U[1:]+list(z)))==2*n+3
    return X,U,{(1,2):z[0],(n-1,n):z[1]}

def windows(D,square):
    if square:
        # Iterate in ordinary physical coordinates, not projection classes.
        cells={physical(p)for p in D}
        for x,y in cells:
            for a,b in ((1,0),(1,1),(0,1),(1,-1)):
                if (x+6*a,y+6*b)in cells:
                    yield frozenset((x+a*i-2*(y+b*i),y+b*i) for i in range(7))
    else:
        for r,y in D:
            for a,b,start in ((1,0,(0,1,2,3,4,8)),(1,-1,(0,1,2,3,4,8)),
                              (2,-1,(0,1,4,5)),(3,-1,(0,1,2))):
                if r in start:
                    n=7 if a==1 and 1<=r<=4 else 4
                    e=frozenset((r+a*i,y+b*i)for i in range(n))
                    if e<=D.keys():yield e

def verify(m,mode):
    sq=mode=='square'
    D=board(m,mode);data=labels(m,sq);G=goals(data)
    B={p for p in D if D[p]=='b'};W={p for p in D if D[p]=='w'}
    assert set(D.values())==set('bw._')
    assert set().union(*G)=={p for p in D if D[p]=='.'}
    assert sum(c=='_'for c in D.values())==1
    n=len(data[0])-1
    assert len(B)==len(W)==(len(D)-2*n-4)//2
    if sq:
        L=4*m+62
        assert len(D)==L*L
        p=2*m+5
        assert physical(data[0][p])==(4*m+9,2*m)
        assert {physical(data[0][i])for i in (0,n)}=={(2,-3),(2,-1)}
        assert n==L-55
    else:
        p=2
        assert len(B)==8*m+(40 if mode=='y'else 70)
    active=[]
    for e in windows(D,sq):
        assert e<=D.keys()and not(e<=B)
        if len(e)==7:assert not(e<=W)
        if not (e&W):active.append(e-B)
    H=set(active)
    minimal={e for e in H if not any(q<e for q in H)}
    assert minimal==G
    deadline(data,p)
    if sq:
        assert len(active)==7*m+15 and len(H)==4*m+15
    else:
        assert len(G)==4*m+9
    return n,len(B),len(active),len(H),len(G)

def row_symbols(m,mode):
    # Store a residual target at its highest row, with vertical offsets
    # relative to that row. The width-24 square template ignores the exterior
    # because bg(r) is fixed independently of y.
    sq=mode=='square'
    Q=core(m,True)if sq else board(m,mode)
    ids={}
    for edge in goals(labels(m,sq)):
        y=max(p[1]for p in edge)
        ids.setdefault(y,[]).append(tuple(sorted((r,t-y)for r,t in edge)))
    lo=min(y for r,y in Q);hi=max(y for r,y in Q)
    return tuple((tuple(sorted((r,c)for(r,t),c in Q.items()if t==y)),tuple(sorted(ids.get(y,[]))))
                 for y in range(lo,hi+1))

def main():
    # Beyond the central 36 columns the colouring has period four;
    # a seven-cell line has r-span <=18, and step 1, 2, or 3.
    for r in range(-31,31):
        for a in (1,2,3):assert len({bg(r+a*j)for j in range(7)})==2
    band=[bg(r)for r in range(-9,27)]
    assert [sum(1 if c=='w'else -1 for c in band[:k])for k in range(34,0,-2)]==[2,2]+[0]*13+[-2,-2]
    for mode,cut,offset in (('y',2,8),('t',2,13),('square',6,13)):
        seed=row_symbols(cut+1,mode)
        factors=set()
        for m in range(cut,cut+9):
            word=row_symbols(m,mode)
            assert word==seed[:offset]+seed[offset:offset+2]*(m-cut)+seed[offset+2:]
            pad=(None,)*6+word+(None,)*6
            cases={pad[i:i+13]for i in range(len(word))}
            if m==cut+8:assert cases<=factors
            else:factors|=cases
            print(mode,m,verify(m,mode))
        print('radius-six windows:',mode,len(factors))
    print('PASS: all base placements, including remote reply and long forced routes')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    main()
