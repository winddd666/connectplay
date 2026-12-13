from probe import *
def bits(m):
 while m:
  yield (m&-m).bit_length()-1
  m&=m-1
full=(1<<36)-1
def mask(k): return 1<<k
def wins(b,edges): return any(e&b==e for e in edges)
def tree(idx,b,edges):
 x,*kids=rows[idx]
 b|=1<<x
 if kids[0]<0 or wins(b,edges):return {x:{}} if wins(b,edges) else {}
 sub={}
 for k in kids:
  merge(sub,tree(k,b,edges))
 return {x:sub} if sub else {}
def merge(a,b):
 for x,v in b.items():
  if x in a:merge(a[x],v)
  else:a[x]=v
def describe(t):
 return sum(describe(u) for u in t.values())+1 if t else 0
def solve(t, played, d):
 # can white finish after d blocking moves on all trie branches? unbounded black uses any outgoing child
 if not t or d==0:return None
 for w in [*t,*[i for i in bits(full&~played) if i not in t]]:
  r={}
  for x,v in t.items():
   if x==w or played>>x&1:continue
   if not v:break
   c=solve(v,played|1<<x|1<<w,d-1)
   if c is None:break
   r[x]=c
  else: return w,r
 return None
def test():
 for kind,edges in [('true',T),('onlyH',T+[E[i] for i in longs if i%13==4]),('onlyD',T+[E[i] for i in longs if i%13==1])]:
  tr=tree(len(rows)-1,0,edges);rt=rows[-1][0]; sub=tr[rt]
  print(kind,describe(tr),[(k,describe(v)) for k,v in sub.items()],flush=True)
  for d in range(1,6):
   r=solve(sub,1<<rt,d)
   print(d,str(r)[:800],flush=True)
   if r:break
if __name__=='__main__':test()
