from random import Random
from functools import cache
from tools.audit_slanted_strip import search,verify
from pathlib import Path
@cache
def exact(edges):
 if any(e.bit_count()<=1 for e in edges):return True
 live=0
 for e in edges:live|=e
 cells=[1<<i for i in range(live.bit_length()) if live>>i&1]
 for x in cells:
  if all(exact(tuple(e&~x for e in edges if not e&y)) for y in cells if y!=x):
   return True
 return False
rng=Random(721)
for _ in range(500):
 n=rng.randint(4,12)
 edges=[]
 for i in range(rng.randint(4,32)):
  e=sum(1<<j for j in rng.sample(range(n),rng.choice([2,3,3,4])))
  if all((e&a).bit_count()<=1 for a in edges):edges.append(e)
 expected=exact(tuple(edges))
 status,rows=search(Path('/tmp/slanted'),edges)
 assert (status=='BLACK')==expected,(edges,status)
 if expected:verify(edges,rows)
 exact.cache_clear()
print('500 passed')
