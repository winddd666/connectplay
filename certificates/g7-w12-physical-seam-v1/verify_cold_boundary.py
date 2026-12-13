"""Verify black countercertificates for the fixed-seam virgin-middle subgame."""
if not __debug__: raise SystemExit("Run without -O")
from collections import Counter
from pathlib import Path
from itertools import combinations
import gzip,json
HERE=Path(__file__).resolve().parent
def bits(m):
 while m:
  t=m&-m;yield t;m^=t
def goal_geometry():
 M=[]; X=[]
 for y in range(3):
  for dr,dy,S in [(1,0,(0,8,1,2,3,4)),(1,-1,(0,8,1,2,3,4)),(2,-1,(0,1,4,5)),(3,-1,(0,1,2))]:
   for r in S:
    z={}
    for j in range(7 if dr==1 and 1<=r<=4 else 4):
      q,h=r+j*dr,y+j*dy
      z.setdefault((h+q//2)//3,0)
      z[(h+q//2)//3]|=1<<(q+12*(h%3))
    assert len(z) in (1,2)
    if len(z)==1:M+=list(z.values())
    else:X.append(tuple(z[k] for k in sorted(z)))
 assert len(M)==23 and len(X)==34
 return tuple(M),tuple(X)
I,C=goal_geometry()
def mini(f):
 out=[]
 for x in sorted(set(f), key=lambda x:(x.bit_count(),x)):
  if not any(e&x==e for e in out):out.append(x)
 return tuple(out)
def guard(W,H,p):return W&p or any(e&p==e for e in H)
def profile(W,H):
 return tuple(sum(1<<j for j,c in enumerate(C) if guard(W,H,c[i])) for i in (1,0))
def need(l,r):
 return mini([*I,*[c[1] for j,c in enumerate(C) if not l>>j&1],*[c[0] for j,c in enumerate(C) if not r>>j&1]])

def verify(E,DAG):
 plans=[]
 for i,(move,*kids) in enumerate(DAG):
  assert 0<=move<36 and kids
  x=1<<move
  if kids[0]<0:
   e=~kids[0]
   assert len(kids)==1 and 0<=e<len(E) and E[e]&x
   plans.append((E[e]^x,x,1));continue
  b,f,z,depth=0,x,-1,0
  for k in kids:
   assert 0<=k<i
   need_b,need_free,d=plans[k]
   assert x&need_free==0
   b|=need_b
   f|=need_free
   z&=need_free
   depth=max(depth,d)
  b&=~x
  assert not z and not b&f
  plans.append((b,f,depth+1))
 assert plans and plans[-1][0]==0
 return plans[-1][2]

def dominates(easy,hard):
 return all(any(e&f==f for f in hard) for e in easy)

def decode(mask):return tuple(x.bit_length()-1 for x in bits(mask))
def main():
 with gzip.open(HERE/'seam.json.gz','rt') as f:records,_=json.load(f)
 with gzip.open(HERE/'cold-frontier.json.gz','rt') as f:proofs=json.load(f)
 assert len(records)==261
 profiles={tuple(key):profile(W,H) for key,_,_,(_,W,H),_ in records}
 assert len(profiles)==261 and len(set(profiles.values()))==58
 R={r for l,r in profiles.values()}
 L={l for l,r in profiles.values()}
 assert (len(R),len(L))==(49,44)
 obligations={need(r,l) for r in R for l in L}
 assert len(obligations)==2107
 minimal=lambda f:{p for p in f if not any(p!=q and p&q==p for q in f)}
 reduced={need(r,l) for r in minimal(R) for l in minimal(L)}
 frontier={a for a in reduced if not any(a!=b and dominates(b,a) for b in reduced)}
 assert len(reduced)==182 and len(frontier)==154
 a,b=profiles[29,8]
 focal=need(b,a);assert len(focal)==39
 solved={}
 for as_list,dag in proofs:
  E=tuple(as_list);assert E not in solved
  assert E in obligations and E==mini(E)
  solved[E]=verify(E,dag)
 assert set(solved)==frontier|{focal}
 # Independently check the monotone reduction against every normalized type.
 assert all(any(dominates(E,F) for E in solved) for F in obligations)
 print(f'{len(profiles)**2:,} ordered neighbors, {len(obligations):,} distinct middle obligation sets')
 print(f'{len(solved)} proof roots, {sum(len(p) for _,p in proofs):,} DAG nodes, deepest bound {max(solved.values())} Black moves')
 assert solved[focal]==2
 P={decode(e) for e in focal}
 assert {(4,5),(5,14),(6,33),(32,33)}<=P
 print('A–cold–A has the immediate 2-fork 4–5–14 (also 6–33–32).')
if __name__=='__main__':main()
