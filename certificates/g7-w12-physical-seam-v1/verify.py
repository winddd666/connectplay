"""Physical W12_TRUE 3-row modules. Search-free Python verifier, run without -O."""
import gzip,json
from pathlib import Path
from collections import Counter
if not __debug__: raise SystemExit("Run without -O")
def mask(it):
 return sum(1<<x for x in it)
def one(x):
 assert 0<=x<36
 return 1<<x
def simplify(edges):
 # Keep minimal targets. Reserve two private holes, or both holes of a
 # 2-edge with a private hole. Other edges lose every reserved point.
 L=sorted(set(edges),key=lambda e:(e.bit_count(),e))
 while L:
    assert L[0].bit_count()>=2
    live=[]
    for e in L:
       if not any(g&e==g for g in live):live.append(e)
    allbits=shared=0
    for u in live:shared|=allbits&u;allbits|=u
    gone=set();reserve=0
    for e in live:
        if (e&~shared).bit_count()>=2:gone.add(e)
        elif e.bit_count()==2 and e&~shared and not e&reserve:
            gone.add(e);reserve|=e
    if not gone:return tuple(live)
    L=sorted(set(e&~reserve for e in live if e not in gone),key=lambda e:(e.bit_count(),e))
 return ()

with gzip.open(Path(__file__).with_name("seam.json.gz"),"rt") as f: records,dag=json.load(f)
visited={}
def replay(h,j):
 if j==-1:assert not h;return
 assert 0<=j<len(dag) and h
 if j in visited:assert visited[j]==h;return
 visited[j]=h
 union=0
 for e in h:union|=e
 todo=union
 for b,w,k in dag[j]:
    x,y=one(b),one(w)
    assert x&todo and x!=y and y&union and -1<=k<j
    todo^=x
    assert all(e&~x for e in h)
    replay(simplify(e&~x for e in h if not e&y),k)
 assert not todo
# Physical point is (r,y), x=r+2y, t=y+floor(r/2), orbit number r+12(y mod 3).
def goals():
 for y in range(3):
    for dr,dy,starts in ((1,0,(0,8,1,2,3,4)),(1,-1,(0,8,1,2,3,4)),(2,-1,(0,1,4,5)),(3,-1,(0,1,2))):
      for r in starts:
        n=7 if dr==1 and 1<=r<=4 else 4
        yield [(r+i*dr,y+i*dy) for i in range(n)]
G=list(goals()); assert len(G)==57
internal=[];cross=[]
for e in G:
 d={}
 for r,y in e:d.setdefault((y+r//2)//3,[]).append(r+12*(y%3))
 if len(d)==1:internal.append(mask(next(iter(d.values()))))
 else:
    assert max(d)-min(d)==1
    cross.append((mask(d[min(d)]),mask(d[max(d)])))
assert (len(internal),len(cross))==(23,34)
def guards(p,W,h):return bool(W&p or any(e&p==e for e in h))
profiles={}; sixth={};V=set(range(36))
for key,white,o,(B,W,h),j in records:
   last,b5,*later=key
   assert last in (29,5) and len(later)<=1 and len(white)==1+len(later) and o in range(3)
   b={5,6,18,29};w={15,16,28,31} if last==29 else {15,16,19,28}
   for x,y in zip(key[1:],white):
      assert x in V-b-w and y in V-b-w-{x}
      b.add(x);w.add(y)
      assert all(any(r+12*(q%3) not in b for r,q in e) for e in G)
   assert B==mask((i+12*o)%36 for i in b)
   assert W==mask((i+12*o)%36 for i in w)
   assert h and all(0<e<1<<36 and not e&(W|B) for e in h)
   assert all(guards(p,W,h) for p in internal)
   L,R=[mask(i for i,e in enumerate(cross) if guards(e[k],W,h)) for k in (1,0)]
   assert L|R==(1<<34)-1
   assert tuple(key) not in profiles
   profiles[tuple(key)]=L,R
   if later:
      s=sixth.setdefault((last,b5,white[0]),set())
      assert later[0] not in s;s.add(later[0])
   else:
      assert key==[29,8] and white==[9] and o==2
      focal=B,W,h
   replay(simplify(h),j)
assert len(visited)==len(dag) and len(profiles)==261
assert len(sixth)==10 and all(len(s)==26 for s in sixth.values())
assert len({k[:2] for k in sixth})==10
adm={(i,j) for i,(_,rr) in profiles.items() for j,(ll,_) in profiles.items() if rr|ll==(1<<34)-1}
assert len(adm)==27194 and len(set(profiles.values()))==58
assert ((29,8),(29,8,3)) in adm and ((29,8,3),(29,8)) in adm
assert sum(1 for i in profiles if (i,(29,8)) in adm and ((29,8),i) in adm)==14
print('3-row cases / signatures / compatible ordered neighbors:',len(profiles),len(set(profiles.values())),len(adm))
print('DAG nodes / Black branches:',len(visited),sum(map(len,dag)))
print('B4,B5,W5 with all 26 B6s continued:',sorted(sixth))
# Two contiguous focal blocks. Nine target residues in six physical t rows
# need eighteen distinct pair endpoints but have only seventeen.
B,W,H=focal
A=[]
for i,q in [(1,-1),(15,0),(16,0),(18,0),(26,-1),(41,-1),(45,-1),(52,-1),(56,-1)]:
   e={(r,y+3*q) for r,y in G[i]}
   assert all(0<=y+r//2<6 and not W&one(r+12*(y%3)) for r,y in e)
   z={(r,y) for r,y in e if not B&one(r+12*(y%3))}
   assert len(z)>=2 and all(len(z&t)<=1 for t in A);A.append(z)
assert len(set.union(*A))==17
print('Focal B5=8, W5=9. Targets, six-row packing, holes:',len(H),len(A),len(set.union(*A)))
def precol(C):return {(r,t-r//2) for t in range(4) for r in range(12) if C&one(r+12*((t-r//2)%3))}
PB=precol(B)-{(6,-3)}
PW=precol(W)
assert len(PB)==len(PW)==7
for color in PB,PW:
  physical={(r+2*y,y) for r,y in color}
  for x,y in physical:
    for dx,dy in ((1,0),(1,1),(0,1),(1,-1)):
       assert any((x+i*dx,y+i*dy) not in physical for i in range(1,7))
for z,(i,q) in zip(A,[(1,-1),(15,0),(16,0),(18,0),(26,-1),(41,-1),(45,-1),(52,-1),(56,-1)]):
   e={(r,y+3*q) for r,y in G[i]}
   assert not e&PW and e-PB==z and all(0<=y+r//2<4 for r,y in e)
for e in G:
   for q in range(-5,6):
      f={(r,y+3*q) for r,y in e}
      if all(0<=y+r//2<4 for r,y in f):assert not f<=PB
print('Balanced 4-row restriction: 7 Black, 7 White, same 9-for-17 packing.')
