from trie import *
def extend(n,b,edges,t):
 x,*kids=rows[n]; b|=1<<x
 v=t.setdefault(x,{})
 assert not b & 0
 if any(b&e==e for e in edges):return
 for e in edges:
  r=e&~b
  if r.bit_count()==1:
   v.setdefault(r.bit_length()-1,{})
 if kids[0]>=0:
  for k in kids:extend(k,b,edges,v)
def clip(t,b,edges):
 for x in list(t):
  a=b|1<<x
  if any(a&e==e for e in edges):continue
  clip(t[x],a,edges)
  if not t[x]:del t[x]
for kind,edges in [('true',T),('onlyH',T+[E[i] for i in longs if i%13==4]),('onlyD',T+[E[i] for i in longs if i%13==1])]:
 print(kind,flush=True);tr={};extend(len(rows)-1,0,edges,tr);clip(tr,0,edges)
 import trie
 trie.tree=lambda *a:tr
 run(edges)
