from collections import Counter,defaultdict
from functools import reduce
import sys
from tools.audit_slanted_strip import verify
from pathlib import Path
p=Path('/tmp/connectplay-w12-replay')
E=[sum(1<<int(i) for i in line.split()[1:]) for line in (p/'input').read_text().splitlines()[1:]]
rows=[list(map(int,r.split()[1:])) for r in (p/(sys.argv[1] if len(sys.argv)>1 else 'old.dag')).read_text().splitlines()[1:]]
print(verify(E,rows))
A=[e for j,e in enumerate(E) if j%13 not in (1,4)]
longs={j:[sum(1<<(12*((j//13+(r-4)*(0 if j%13==1 else -1))%3)+r) for r in range(a,a+7)) for a in range(1,5)] for j in range(39) if j%13 in (1,4)}
T=A+sum(longs.values(),[])
F=[]
for x,*kids in rows:
 F.append((1<<x)|reduce(int.__or__,(F[k] for k in kids if k>=0),0))
N=Counter();C=Counter();D=defaultdict(Counter); ex={};R=defaultdict(Counter)
def walk(i,b=0,path=(),wr=()):
 x,*kids=rows[i]
 b|=1<<x; path=path+(x,)
 if kids[0]<0:
  j=-kids[0]-1
  g=j%13;typ=['H','Hc','H','D+','D+c','D+','V','V','V','V','D-','D-','D-'][g]
  d=any(t&b==t for t in T)
  h=any(e&b==e for a,e in enumerate(E) if a%13==1)
  u=any(e&b==e for a,e in enumerate(E) if a%13==4)
  N[typ]+=1;C[typ,d]+=1
  if d: return
  D[typ][len(path)]+=1
  R[wr[0]][('H' if h else '')+('D' if u else '')]+=1
  if typ not in ex or len(path)<len(ex[typ][0]):ex[typ]=(path,wr,j)
 else:
  for k in kids:
   w=(1<<36)-1&~F[k]&~b
   walk(k,b,path,wr+((w&-w).bit_length()-1,))
if __name__=='__main__':
 walk(len(rows)-1)
 print(N,C,D,ex)
 print('R',R)
