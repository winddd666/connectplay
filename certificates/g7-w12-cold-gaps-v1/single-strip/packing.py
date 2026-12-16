"""Static-pairing obstruction on physical targets (not cut fragments)."""
from itertools import combinations
import gzip,json
from pathlib import Path
from verify import lines
if not __debug__:raise SystemExit("must enable assertions")
table,_=json.loads(gzip.decompress(Path(__file__).with_name("periodic2-2-6.json.gz").read_bytes()))
# Four consecutive t rows: last warm row, both cold rows, first next warm row.
def extract(i):
    return {x-12 if x>=12 else x+36 for x in table["S"][i]}
b,w=extract(1),extract(2)
assert b=={5,8,11,36,39,42} and w=={2,3,9,38,44,45}
assert not (w|b)&set(range(12,36))
g={frozenset(12*t+r for r,t in p) for a in range(4) for p in lines(a)
   if all(t<4 for r,t in p)}
assert all(not (p<=b or p<=w) for p in g)
z=[(11,21,22,32),(12,14,16,18),(13,15,17,19),(12,15,30,33),
   (1,16,19,34),(28,30,32,34),(14,17,32,35),(29,31,33,35),
   (20,21,34,35),(13,28,31,46),(1,14,15,28,29,42,43),(4,5,18,19,32,33,46)]
z=list(map(frozenset,z));assert len(z)==12
assert all(p in g and not p&w for p in z)
holes=[p-b for p in z]
assert min(map(len,holes))>=2
assert all(len(u&v)<=1 for u,v in combinations(holes,2))
assert len(set().union(*holes))==23<2*len(holes)
print('four physical rows, preloads, all targets, unhit witness family, free endpoints:',
      len(b),len(w),len(g),len(holes),len(set().union(*holes)))
