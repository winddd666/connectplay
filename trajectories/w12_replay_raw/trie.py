from reduce import *
from functools import lru_cache
def run(edges):
 tr=tree(len(rows)-1,0,edges); rt=next(iter(tr))
 moves=[];un=[];size=[]
 def visit(t):
  u=[(x,visit(c)) for x,c in t.items()]
  u.sort(key=lambda x:0 if not x[1] else -size[x[1]])
  if not u and moves:return 0
  m=0; n=1
  for x,v in u:
   m|=1<<x|un[v];n+=size[v]
  moves.append(u);un.append(m);size.append(n)
  return len(moves)-1
 visit({}); root=visit(tr[rt])
 print('root',rt,[(x,size[v]) for x,v in moves[root]],flush=True)
 @lru_cache(None)
 def cover(i,w,d):
  if not i or not d:return None
  forced=[x for x,v in moves[i] if not v and not (1<<x)&w]
  if len(forced)>1:return None
  if not any(not w>>x&1 for x,v in moves[i]):return (-1,{})
  first=[x for x,v in moves[i] if not w>>x&1]
  if d==1 and len(first)>1:return None
  for y in forced or (first+[x for x in bits(un[i]&~w) if x not in first]):
   a=w|1<<y; replies={}
   for x,v in moves[i]:
    if a>>x&1:continue
    t=cover(v,a&un[v],d-1)
    if t is None:break
    replies[x]=t
   else:return y,replies
  return None
 for d in [18]:
  ans=cover(root,0,d)
  print(d,cover.cache_info(),len(str(ans)),str(ans)[:1000],flush=True)
  if ans:
   for d in range(1,19):
    sol=cover(root,0,d)
    if sol:print('best',d,str(sol)[:800],flush=True);break
   print('winning white',list(y for y in bits(un[root]) if all(x==y or cover(v,1<<y&un[v],17) is not None for x,v in moves[root])),flush=True)
   break
if __name__=='__main__':
 for kind,edges in [('true',T),('onlyH',T+[E[i] for i in longs if i%13==4]),('onlyD',T+[E[i] for i in longs if i%13==1])]:
  print(kind,flush=True);run(edges)
