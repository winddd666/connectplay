from pathlib import Path
import re,collections
log=Path('/tmp/w12_cyc3/cyc3_mt64.log').read_text()
def pair(x):
 t,r=divmod(x,12)
 if r in (4,5):return 12*((t-1)%3)+r+2
 if r in (6,7):return 12*((t+1)%3)+r-2
def sym(x,s,flip):
 t,r=divmod(x,12)
 return 12*((s-t if flip else s+t)%3)+(11-r if flip else r)
def canon(a,b,w,v):
 return min((tuple(sorted(sym(x,s,f) for x in (a,b))),tuple(sorted(sym(x,s,f) for x in (w,v)))) for s in range(3) for f in (0,1))
solved={};cf=collections.defaultdict(list)
for a,w,b,v in re.findall(r'\[r=(\d+) w0=(\d+)\] b2=(\d+) WHITE\(w2=(\d+)\)',log):
 a,w,b,v=map(int,(a,w,b,v));solved[canon(a,b,w,v)]=[a,w,b,v]
 if a>=4 and pair(b)!=None:
  cf[canon(a,b,w,pair(b))].append((a,b,v,pair(b)))
for k,v in cf.items():print(k,v,solved.get(k))
